"""Repair: dry ingredients stored in ml become grams. Runs at app start, and is safe to re-run.

    python -m app.fix_units
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .core import engine
from .db import new_session
from .models import DailyEssential, DailyMenu, Item, PackItem, RecipeIngredient, ShoppingAdjustment


def fix(db: Session) -> list[str]:
    """Convert every amount stored for those items. Returns their names; the caller commits."""
    in_ml = select(Item).where(Item.base_unit == "ml").with_for_update()
    density = {i.id: engine.grams_per_ml(i.name) for i in db.scalars(in_ml)
               if not engine.LIQUID.search(i.name)}

    def scaled(value, item_id):
        return round(value * density[item_id], 2)

    names = []
    for item_id in density:
        item = db.get(Item, item_id)
        item.base_unit = "g"
        item.quantity = scaled(item.quantity, item_id)
        item.low_stock_threshold = scaled(item.low_stock_threshold, item_id)
        if item.price_quantity:  # the price stays for the same physical amount
            item.price_quantity = scaled(item.price_quantity, item_id)
        names.append(item.name)
    for row in db.scalars(select(RecipeIngredient).where(RecipeIngredient.item_id.in_(density))):
        row.quantity, row.unit = scaled(engine.to_base(row.quantity, row.unit, "ml"), row.item_id), "g"
    for row in db.scalars(select(ShoppingAdjustment).where(ShoppingAdjustment.item_id.in_(density))):
        row.extra, row.purchased = scaled(row.extra, row.item_id), scaled(row.purchased, row.item_id)
    for row in db.scalars(select(DailyEssential).where(DailyEssential.item_id.in_(density))):
        row.quantity = scaled(row.quantity, row.item_id)
    for row in db.scalars(select(PackItem).where(PackItem.item_id.in_(density))):
        row.pack_size = scaled(row.pack_size, row.item_id)
    for menu in db.scalars(select(DailyMenu)):
        if menu.cooked_lines:
            menu.cooked_lines = [
                {**line, "required": scaled(line["required"], line["item_id"])}
                if line["item_id"] in density else line for line in menu.cooked_lines]
    db.flush()
    return names


if __name__ == "__main__":
    with new_session() as session:
        changed = fix(session)
        session.commit()
    print("Converted to grams: " + ", ".join(changed) if changed else "Nothing to convert.")
