"""Shopping list and inventory operations built on the deterministic engine."""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Activity, DailyEssential, DailyMenu, Item, PackItem, ShoppingAdjustment
from . import engine
from .errors import DomainError
from .settings import load_settings, local_today


def log(db: Session, kind: str, message: str) -> None:
    db.add(Activity(kind=kind, message=message))


def menu_for(db: Session, day: date) -> DailyMenu | None:
    return db.scalar(select(DailyMenu).where(DailyMenu.menu_date == day))


def find_item(db: Session, name: str) -> Item | None:
    wanted = name.strip().lower().rstrip("s")
    if not wanted:
        return None
    items = db.scalars(select(Item)).all()
    for match in (lambda n: n.rstrip("s") == wanted, lambda n: wanted in n):
        found = [i for i in items if match(i.name.lower())]
        if len(found) == 1:
            return found[0]
    return None


def requirements(db: Session, menu: DailyMenu) -> dict[int, float]:
    """item_id -> quantity (base unit) needed to cook this menu."""
    if menu.cooked_lines is not None:
        return {line["item_id"]: line["required"] for line in menu.cooked_lines}
    need = {e.item_id: e.quantity for e in db.scalars(select(DailyEssential))}
    if menu.recipe is None:
        return need
    household = load_settings(db).household_size
    for ing in menu.recipe.ingredients:
        scaled = engine.scale(
            engine.to_base(ing.quantity, ing.unit, ing.item.base_unit), menu.recipe.servings, household)
        need[ing.item_id] = round(need.get(ing.item_id, 0) + scaled, 2)
    return need


def shopping_list(db: Session, menu: DailyMenu) -> dict:
    required = requirements(db, menu)
    adjustments = {a.item_id: a for a in menu.adjustments}
    # Stock needed for today's not-yet-cooked meal is reserved for later days.
    reserved: dict[int, float] = {}
    today = local_today(db)
    if menu.menu_date > today:
        earlier = menu_for(db, today)
        if earlier and not earlier.cooked:
            reserved = requirements(db, earlier)

    packs = {p.item_id: p for p in db.scalars(select(PackItem))}
    # Marked finished now, or already listed in the message for this same day.
    due = {i for i, p in packs.items() if p.short or p.sent_for == menu.menu_date}

    lines = []
    for item_id in sorted(set(required) | set(adjustments) | due):
        item = db.get(Item, item_id)
        adj = adjustments.get(item_id)
        need = required.get(item_id, 0)
        available = round(max(0, item.quantity - reserved.get(item_id, 0)), 2)
        extra = adj.extra if adj else 0
        removed = bool(adj and adj.removed)
        pack = packs.get(item_id)
        if pack:  # never bought by the gram: whole packs, and only when finished
            wanted = pack.pack_size * pack.packs if item_id in due else 0
        else:
            wanted = engine.shortage(need, available)
        to_buy = 0 if removed or menu.cooked else round(max(0, wanted + extra), 2)  # extra < 0 after an edit
        lines.append({
            "item_id": item_id, "name": item.name, "unit": item.base_unit,
            "required": need, "available": available, "extra": extra, "to_buy": to_buy,
            "removed": removed, "pack": pack is not None, "purchased": adj.purchased if adj else 0,
            "estimated_cost": engine.cost(to_buy, item.price_pkr, item.price_quantity),
        })
    lines.sort(key=lambda line: line["name"])
    return {
        "menu_id": menu.id, "menu_date": menu.menu_date.isoformat(), "dish": menu.recipe_name,
        "cooked": menu.cooked, "lines": lines,
        "estimated_total": round(sum(l["estimated_cost"] or 0 for l in lines), 2),
        "unpriced": [l["name"] for l in lines if l["to_buy"] > 0 and l["estimated_cost"] is None],
    }


def _adjustment(db: Session, menu: DailyMenu, item_id: int) -> ShoppingAdjustment:
    for adj in menu.adjustments:
        if adj.item_id == item_id:
            return adj
    adj = ShoppingAdjustment(item_id=item_id, extra=0, removed=False, purchased=0)
    menu.adjustments.append(adj)
    db.flush()
    return adj


def add_extra(db: Session, menu: DailyMenu, item: Item, quantity: float) -> None:
    adj = _adjustment(db, menu, item.id)
    adj.extra += quantity
    adj.removed = False
    log(db, "shopping", f"Added {engine.fmt(quantity, item.base_unit)} {item.name} for {menu.menu_date}")


def set_quantity(db: Session, menu: DailyMenu, item: Item, quantity: float) -> None:
    """Make the list ask for exactly this much (base unit). Stored as a difference from the calculation."""
    if menu.cooked:
        raise DomainError("This menu is cooked, so its list is closed", 409)
    adj = _adjustment(db, menu, item.id)
    adj.extra, adj.removed = 0, False
    db.flush()
    calculated = next((l["to_buy"] for l in shopping_list(db, menu)["lines"] if l["item_id"] == item.id), 0)
    adj.extra = round(quantity - calculated, 2)
    log(db, "shopping", f"{item.name} set to {engine.fmt(quantity, item.base_unit)} for {menu.menu_date}")


def set_removed(db: Session, menu: DailyMenu, item: Item, removed: bool) -> None:
    adj = _adjustment(db, menu, item.id)
    adj.removed = removed
    if removed:
        adj.extra = 0
    log(db, "shopping", f"{'Removed' if removed else 'Restored'} {item.name} for {menu.menu_date}")


def mark_purchased(db: Session, menu: DailyMenu, item_ids: list[int] | None = None) -> list[str]:
    """Move to-buy quantities into inventory. Repeating it is a no-op."""
    # Row locks stop two concurrent requests from adding the same purchase twice.
    db.execute(select(DailyMenu.id).where(DailyMenu.id == menu.id).with_for_update())
    db.refresh(menu)
    bought = []
    for line in shopping_list(db, menu)["lines"]:
        if line["to_buy"] <= 0 or (item_ids is not None and line["item_id"] not in item_ids):
            continue
        item = db.get(Item, line["item_id"], with_for_update=True, populate_existing=True)
        item.quantity = round(item.quantity + line["to_buy"], 2)
        item.purchased_on = local_today(db)
        adj = _adjustment(db, menu, item.id)
        adj.purchased += line["to_buy"]
        adj.extra = 0
        pack = db.get(PackItem, item.id)
        if pack:
            pack.short, pack.sent_for, pack.refilled_on = False, None, local_today(db)
        bought.append(f"{item.name} {engine.fmt(line['to_buy'], item.base_unit)}")
    if bought:
        log(db, "purchase", "Purchased: " + ", ".join(bought))
    return bought


def packs_sent(db: Session, menu: DailyMenu) -> None:
    """The message has gone out: finished items go back to available, so later days skip them.
    They stay listed for this menu date, so sending it again shows the same list."""
    removed = {a.item_id for a in menu.adjustments if a.removed}
    for pack in db.scalars(select(PackItem).where(PackItem.short)):
        if pack.item_id not in removed:
            pack.short, pack.sent_for, pack.refilled_on = False, menu.menu_date, local_today(db)


def mark_cooked(db: Session, menu: DailyMenu) -> None:
    """Deduct the meal's ingredients from inventory, once."""
    db.execute(select(DailyMenu.id).where(DailyMenu.id == menu.id).with_for_update())
    db.refresh(menu)
    if menu.cooked:
        raise DomainError("This menu is already marked as cooked", 409)
    if menu.menu_date > local_today(db):
        raise DomainError("A future menu cannot be marked as cooked")
    lines = []
    for item_id, need in requirements(db, menu).items():
        item = db.get(Item, item_id, with_for_update=True, populate_existing=True)
        item.quantity = round(max(0, item.quantity - need), 2)
        lines.append({"item_id": item_id, "required": need})
    menu.cooked, menu.cooked_lines = True, lines
    log(db, "cooked", f"{menu.recipe_name} cooked; inventory updated")


def tomorrow(db: Session) -> date:
    return local_today(db) + timedelta(days=1)
