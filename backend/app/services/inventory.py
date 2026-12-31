"""Inventory service: items, stock, prices and shopping lists."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core import engine, grocery
from ..db import get_db
from ..models import DailyMenu, Item, RecipeIngredient
from ..security import require_admin
from ..web import create_app

app = create_app("inventory")
api = APIRouter(prefix="/api", dependencies=[Depends(require_admin)])


class ItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    base_unit: str = Field(pattern="^(g|ml|pcs)$")
    quantity: float = Field(0, ge=0)
    low_stock_threshold: float = Field(0, ge=0)
    purchased_on: date | None = None
    price_pkr: float | None = Field(None, ge=0)
    price_quantity: float | None = Field(None, gt=0)


def item_view(i: Item) -> dict:
    return {k: getattr(i, k) for k in ItemIn.model_fields} | {
        "id": i.id, "low": i.low_stock_threshold > 0 and i.quantity <= i.low_stock_threshold}


def _item(db: Session, item_id: int) -> Item:
    item = db.get(Item, item_id)
    if not item:
        raise HTTPException(404, "Item not found")
    return item


@api.get("/inventory")
def inventory(db: Session = Depends(get_db)):
    return [item_view(i) for i in db.scalars(select(Item).order_by(Item.name))]


@api.post("/inventory", status_code=201)
def create_item(body: ItemIn, db: Session = Depends(get_db)):
    item = Item(**body.model_dump())
    db.add(item)
    db.commit()
    return item_view(item)


@api.put("/inventory/{item_id}")
def update_item(item_id: int, body: ItemIn, db: Session = Depends(get_db)):
    item = _item(db, item_id)
    in_recipe = db.scalar(select(RecipeIngredient.id).where(RecipeIngredient.item_id == item_id).limit(1))
    if body.base_unit != item.base_unit and in_recipe:
        raise HTTPException(409, "The unit cannot change while recipes use this item")
    for key, value in body.model_dump().items():
        setattr(item, key, value)
    grocery.log(db, "inventory", f"{item.name} set to {engine.fmt(item.quantity, item.base_unit)}")
    db.commit()
    return item_view(item)


@api.delete("/inventory/{item_id}", status_code=204)
def delete_item(item_id: int, db: Session = Depends(get_db)):
    db.delete(_item(db, item_id))  # fails with 409 if a recipe uses it
    db.commit()


def _menu(db: Session, menu_id: int) -> DailyMenu:
    menu = db.get(DailyMenu, menu_id)
    if not menu:
        raise HTTPException(404, "Menu not found")
    return menu


@api.get("/grocery-list")
def grocery_list(day: date | None = None, db: Session = Depends(get_db)):
    menu = grocery.menu_for(db, day or grocery.tomorrow(db))
    return grocery.shopping_list(db, menu) if menu else None


class Purchase(BaseModel):
    item_ids: list[int] | None = None


@api.post("/grocery-list/{menu_id}/purchase")
def purchase(menu_id: int, body: Purchase, db: Session = Depends(get_db)):
    menu = _menu(db, menu_id)
    grocery.mark_purchased(db, menu, body.item_ids)
    db.commit()
    return grocery.shopping_list(db, menu)


class Extra(BaseModel):
    item_id: int
    quantity: float = Field(gt=0, le=1_000_000)


@api.post("/grocery-list/{menu_id}/add")
def add(menu_id: int, body: Extra, db: Session = Depends(get_db)):
    menu = _menu(db, menu_id)
    grocery.add_extra(db, menu, _item(db, body.item_id), body.quantity)
    db.commit()
    return grocery.shopping_list(db, menu)


class Removal(BaseModel):
    item_id: int
    removed: bool = True


@api.post("/grocery-list/{menu_id}/remove")
def remove(menu_id: int, body: Removal, db: Session = Depends(get_db)):
    menu = _menu(db, menu_id)
    grocery.set_removed(db, menu, _item(db, body.item_id), body.removed)
    db.commit()
    return grocery.shopping_list(db, menu)


app.include_router(api)
