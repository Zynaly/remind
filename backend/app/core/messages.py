"""WhatsApp message text, built only from database facts."""
from datetime import date

from sqlalchemy.orm import Session

from ..models import DailyMenu
from .engine import fmt
from .grocery import shopping_list


def to_buy_parts(data: dict) -> list[str]:
    return [f"{l['name']} {fmt(l['to_buy'], l['unit'])}" for l in data["lines"] if l["to_buy"] > 0]


def cost_line(data: dict) -> str:
    if not data["estimated_total"]:
        return ""
    note = " (some items have no price)" if data["unpriced"] else ""
    return f"Estimated cost: PKR {data['estimated_total']:,.0f}{note}"


def menu_text(menu: DailyMenu) -> str:
    return f"🍲 *{menu.recipe_name}*\n📅 {menu.menu_date.strftime('%A %d %b')} · {menu.category_name}"


def grocery_text(db: Session, menu: DailyMenu) -> str:
    data = shopping_list(db, menu)
    parts = to_buy_parts(data)
    if not parts:
        return f"✅ Nothing to buy for {menu.recipe_name}, you have everything!"
    lines = [f"🛒 *Grocery list for {menu.recipe_name}*"] + [f"▫️ {p}" for p in parts]
    if cost_line(data):
        lines.append(f"\n💰 {cost_line(data)}")
    return "\n".join(lines)


GREETING = "Assalam o Alaikum! 🍽️"


def daily_text(db: Session, menu: DailyMenu) -> str:
    """Daily message when no approved template is configured."""
    return (f"{GREETING}\n\n{menu_text(menu)}\n\n{grocery_text(db, menu)}\n\n"
            "Reply *help* if you have a question. Happy cooking! 👩‍🍳")


def template_params(db: Session, menu: DailyMenu) -> list[str]:
    """Template variables may not contain newlines."""
    data = shopping_list(db, menu)
    items = " • ".join(to_buy_parts(data)) or "nothing, everything is in stock ✅"
    return [date.strftime(menu.menu_date, "%A %d %b"), menu.recipe_name, items[:900]]
