"""Turn an incoming WhatsApp message into an action and a reply."""
import re
from collections.abc import Callable
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Item, Recipe, ScheduleDay
from . import engine, gemini, grocery, messages
from .errors import DomainError
from .planning import allowed_recipes
from .settings import load_settings

INTENTS = ["tomorrow_menu", "today_menu", "grocery_list", "quantity", "inventory",
           "change_dish", "add_item", "purchased", "remove_item", "help"]

HELP = """I can help with:
- tomorrow's menu / today's menu
- grocery list
- how much rice?
- check inventory
- change dish to <name> (or: change dish)
- add 2 kg onion
- bought onion / bought all
- remove onion"""


def parse_rules(text: str) -> dict | None:
    """Common phrasings are handled without AI: free, fast and predictable."""
    t = re.sub(r"\s+", " ", text.lower().replace("’", "'")).strip(" ?.!")
    if t in ("help", "hi", "hello", "menu help"):
        return {"intent": "help"}
    if m := re.fullmatch(r"add (\d+(?:\.\d+)?) ?(kg|g|ml|l|pcs|dozen|tbsp|tsp|cup)? (?:of )?(.+)", t):
        return {"intent": "add_item", "quantity": float(m[1]), "unit": m[2], "item": m[3]}
    if m := re.fullmatch(r"(?:bought|purchased|mark) (.+?)(?: as purchased| purchased)?", t):
        return {"intent": "purchased", "item": "" if m[1] in ("all", "everything") else m[1]}
    if m := re.fullmatch(r"remove (.+?)(?: because .*| from .*)?", t):
        return {"intent": "remove_item", "item": m[1]}
    if re.search(r"\b(cost|price|prices|estimate|estimation)\b", t):
        return {"intent": "grocery_list"}  # the list carries the estimated cost
    if m := re.fullmatch(r"how much (.+?)(?: (?:do|is|will|for) .*)?", t):
        return {"intent": "quantity", "item": m[1]}
    if m := re.fullmatch(r"change (?:tomorrow'?s? )?(?:dish|meal|menu)(?: to (.+))?", t):
        return {"intent": "change_dish", "dish": m[1] or ""}
    if re.search(r"grocery|groceries|shopping|what do we need", t):
        return {"intent": "grocery_list"}
    if re.search(r"inventory|stock", t):
        return {"intent": "inventory"}
    if re.search(r"\btoday", t):
        return {"intent": "today_menu"}
    if re.search(r"\btomorrow", t) and re.search(r"menu|meal|dish|cook", t):
        return {"intent": "tomorrow_menu"}
    return None


def parse_with_ai(text: str) -> dict:
    answer = gemini.ask_json(
        "Classify this WhatsApp message sent to a household meal and grocery assistant. It may be in English, "
        "Urdu or Roman Urdu. Give item and dish names in English. Use 'help' if unsure or unrelated. "
        "unit must be one of kg,g,ml,l,pcs,dozen,tbsp,tsp,cup.\nMessage: " + text[:500],
        {"type": "OBJECT", "required": ["intent"], "properties": {
            "intent": {"type": "STRING", "enum": INTENTS}, "item": {"type": "STRING"},
            "dish": {"type": "STRING"}, "quantity": {"type": "NUMBER"}, "unit": {"type": "STRING"}}})
    return answer if answer and answer.get("intent") in INTENTS else {"intent": "help"}


def execute(db: Session, command: dict, generate: Callable[..., None]) -> str:
    """generate(day, **options) asks the menu service to create or change a menu."""
    intent = command["intent"]
    today, tomorrow = grocery.local_today(db), grocery.tomorrow(db)

    if intent == "help":
        return HELP
    if intent == "inventory":
        items = db.scalars(select(Item).where(Item.quantity > 0).order_by(Item.name)).all()
        return "In stock:\n" + "\n".join(f"- {i.name}: {engine.fmt(i.quantity, i.base_unit)}" for i in items) \
            if items else "The inventory is empty."
    if intent == "today_menu":
        menu = grocery.menu_for(db, today)
        return messages.menu_text(menu) if menu else "No menu was recorded for today."

    if intent == "change_dish":
        wanted = str(command.get("dish") or "").strip().lower()
        if wanted:
            slot = db.scalar(select(ScheduleDay).where(ScheduleDay.weekday == tomorrow.weekday()))
            options: list[Recipe] = allowed_recipes(db, slot.category_id, load_settings(db))
            match = next((r for r in options if r.name.lower() == wanted), None) \
                or next((r for r in options if wanted in r.name.lower()), None)
            if not match:  # the schedule's category is kept
                return f"Tomorrow is {slot.category.name}. Choose one of: " + ", ".join(r.name for r in options)
            generate(tomorrow, recipe_id=match.id)
        else:
            generate(tomorrow, force=True)
        db.expire_all()
        return "Updated. " + messages.menu_text(grocery.menu_for(db, tomorrow))

    menu = grocery.menu_for(db, tomorrow)
    if menu is None:
        generate(tomorrow)
        db.expire_all()
        menu = grocery.menu_for(db, tomorrow)
    if intent == "tomorrow_menu":
        return messages.menu_text(menu)
    if intent == "grocery_list":
        return messages.grocery_text(db, menu)
    if intent == "purchased" and not command.get("item"):
        bought = grocery.mark_purchased(db, menu)
        return "Added to inventory: " + ", ".join(bought) if bought else "Nothing left to buy."

    item = grocery.find_item(db, str(command.get("item") or ""))
    if item is None:
        return "I could not match that to one item. Please use the exact item name."
    if intent == "quantity":
        line = next((l for l in grocery.shopping_list(db, menu)["lines"] if l["item_id"] == item.id), None)
        if not line or not line["required"]:
            return f"{menu.recipe_name} does not use {item.name}."
        f = lambda q: engine.fmt(q, item.base_unit)
        return (f"{item.name} for {menu.recipe_name}: need {f(line['required'])}, "
                f"have {f(line['available'])}, buy {f(line['to_buy'])}.")
    if intent == "remove_item":
        grocery.set_removed(db, menu, item, True)
        return f"Removed {item.name} from tomorrow's list."
    if intent == "purchased":
        bought = grocery.mark_purchased(db, menu, [item.id])
        return "Added to inventory: " + ", ".join(bought) if bought else f"{item.name} is not on the list."
    if intent == "add_item":
        quantity = command.get("quantity")
        if not quantity or quantity <= 0 or quantity > 100_000:
            return "Tell me the amount, for example: add 2 kg onion"
        unit = command.get("unit") or item.base_unit
        try:
            base = engine.to_base(float(quantity), unit, item.base_unit)
        except DomainError as exc:
            return str(exc)
        grocery.add_extra(db, menu, item, base)
        return f"Added {engine.fmt(base, item.base_unit)} {item.name} to tomorrow's list."
    return HELP
