"""CMS service: auth, settings, categories, schedule, recipes, dashboard."""
from datetime import timedelta

import httpx

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_config
from ..core import engine, grocery, secret_store
from ..core.errors import DomainError
from ..core.planning import menu_view
from ..core.settings import AppSettings, apply_settings, load_settings, local_today
from ..db import get_db
from ..models import (Activity, Category, DailyEssential, DailyMenu, Item, Recipe, RecipeIngredient,
                      ScheduleDay, Secret, User, utcnow)
from ..security import create_token, hash_password, require_admin, verify_password
from ..web import create_app

app = create_app("cms")
public = APIRouter(prefix="/api")
api = APIRouter(prefix="/api", dependencies=[Depends(require_admin)])


class Login(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


@public.post("/auth/login")
def login(body: Login, db: Session = Depends(get_db)):
    recent = db.scalars(select(Activity.id).where(
        Activity.kind == "login_failed", Activity.created_at > utcnow() - timedelta(minutes=15))).all()
    if len(recent) >= 10:
        raise HTTPException(429, "Too many failed sign-ins. Try again in 15 minutes.")
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if not user or not verify_password(body.password, user.password_hash):
        grocery.log(db, "login_failed", "Failed sign-in attempt")
        db.commit()
        raise HTTPException(401, "Wrong email or password")
    return {"token": create_token(user.email)}


@api.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    c = get_config()
    stored = secret_store.read(db, "gemini_api_key")
    key = stored or c.gemini_api_key
    return {
        "settings": load_settings(db),
        # Only presence is reported; secret values never leave the server.
        "integrations": {
            "gemini": bool(key), "gemini_model": load_settings(db).gemini_model or c.gemini_model,
            "gemini_source": "dashboard" if stored else "server", "gemini_key_hint": key[-4:] if key else "",
            "whatsapp_send": bool(c.wa_token and c.wa_phone_id),
            "whatsapp_webhook": bool(c.wa_verify_token and c.wa_app_secret),
        },
    }


@api.put("/settings")
def put_settings(body: AppSettings, db: Session = Depends(get_db)):
    apply_settings(db, body)
    db.commit()
    return body


class GeminiKey(BaseModel):
    api_key: str = Field(min_length=20, max_length=200, pattern=r"^[A-Za-z0-9._\-]+$")


@api.put("/integrations/gemini")
def save_gemini_key(body: GeminiKey, db: Session = Depends(get_db)):
    try:  # reject a wrong key before it replaces a working one
        check = httpx.get("https://generativelanguage.googleapis.com/v1beta/models",
                          headers={"x-goog-api-key": body.api_key}, timeout=15)
    except httpx.HTTPError:
        raise DomainError("Could not reach Google to check the key. Try again.", 503)
    if check.status_code != 200:
        raise DomainError("Google rejected this API key")
    secret_store.put(db, "gemini_api_key", body.api_key)
    grocery.log(db, "settings", "Gemini API key updated")
    db.commit()
    return {"ok": True}


@api.delete("/integrations/gemini", status_code=204)
def remove_gemini_key(db: Session = Depends(get_db)):
    if row := db.get(Secret, "gemini_api_key"):
        db.delete(row)
        db.commit()


class AccountIn(BaseModel):
    current_password: str = Field(max_length=200)
    email: str = Field(max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    new_password: str = Field("", max_length=200)

    @field_validator("new_password")
    @classmethod
    def long_enough(cls, v):
        if v and len(v) < 8:
            raise ValueError("Use at least 8 characters")
        return v


@api.get("/account")
def account(email: str = Depends(require_admin)):
    return {"email": email}


@api.put("/account")
def update_account(body: AccountIn, email: str = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(body.current_password, user.password_hash):
        raise DomainError("Current password is wrong", 403)
    user.email = body.email.lower()
    if body.new_password:
        user.password_hash = hash_password(body.new_password)
    grocery.log(db, "settings", "Admin account updated")
    db.commit()
    return {"token": create_token(user.email)}


class EssentialIn(BaseModel):
    item_id: int
    quantity: float = Field(gt=0, le=1_000_000)


@api.get("/essentials")
def essentials(db: Session = Depends(get_db)):
    return [{"item_id": e.item_id, "quantity": e.quantity} for e in db.scalars(select(DailyEssential))]


@api.put("/essentials")
def save_essentials(body: list[EssentialIn], db: Session = Depends(get_db)):
    if len({e.item_id for e in body}) != len(body):
        raise DomainError("Each item may appear only once")
    if any(not db.get(Item, e.item_id) for e in body):
        raise HTTPException(404, "Item not found")
    for row in db.scalars(select(DailyEssential)):
        db.delete(row)
    db.flush()
    db.add_all(DailyEssential(**e.model_dump()) for e in body)
    grocery.log(db, "settings", "Daily essentials updated")
    db.commit()
    return essentials(db)


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)


@api.get("/categories")
def categories(db: Session = Depends(get_db)):
    return [{"id": c.id, "name": c.name} for c in db.scalars(select(Category).order_by(Category.name))]


@api.post("/categories", status_code=201)
def add_category(body: CategoryIn, db: Session = Depends(get_db)):
    category = Category(name=body.name.strip())
    db.add(category)
    db.commit()
    return {"id": category.id, "name": category.name}


@api.delete("/categories/{category_id}", status_code=204)
def delete_category(category_id: int, db: Session = Depends(get_db)):
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(404, "Category not found")
    db.delete(category)
    db.commit()


def day_view(d: ScheduleDay) -> dict:
    return {"id": d.id, "weekday": d.weekday, "category_id": d.category_id, "category": d.category.name,
            "recipe_id": d.recipe_id, "recipe": d.recipe.name if d.recipe else None,
            "meal_time": d.meal_time, "auto_generate": d.auto_generate}


class DayIn(BaseModel):
    category_id: int
    recipe_id: int | None = None
    meal_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    auto_generate: bool = True


@api.get("/schedule")
def schedule(db: Session = Depends(get_db)):
    return [day_view(d) for d in db.scalars(select(ScheduleDay).order_by(ScheduleDay.weekday))]


@api.put("/schedule/{day_id}")
def update_day(day_id: int, body: DayIn, db: Session = Depends(get_db)):
    day = db.get(ScheduleDay, day_id)
    if not day:
        raise HTTPException(404, "Schedule day not found")
    if not db.get(Category, body.category_id):
        raise HTTPException(404, "Category not found")
    if body.recipe_id is not None:
        recipe = db.get(Recipe, body.recipe_id)
        if not recipe or recipe.category_id != body.category_id:
            raise DomainError("The fixed dish must belong to the selected category")
    for key, value in body.model_dump().items():
        setattr(day, key, value)
    db.commit()
    db.refresh(day)
    return day_view(day)


class IngredientIn(BaseModel):
    item_id: int
    quantity: float = Field(gt=0, le=1_000_000)
    unit: str


class RecipeIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category_id: int
    servings: int = Field(4, ge=1, le=100)
    instructions: str = Field("", max_length=4000)
    active: bool = True
    ingredients: list[IngredientIn] = Field(min_length=1, max_length=60)

    @field_validator("ingredients")
    @classmethod
    def no_duplicates(cls, v):
        if len({i.item_id for i in v}) != len(v):
            raise ValueError("Each ingredient may appear only once")
        return v


def recipe_view(r: Recipe, household: int) -> dict:
    ingredients = []
    for i in r.ingredients:
        base = engine.to_base(i.quantity, i.unit, i.item.base_unit)
        ingredients.append({
            "item_id": i.item_id, "name": i.item.name, "quantity": i.quantity, "unit": i.unit,
            "scaled": engine.fmt(engine.scale(base, r.servings, household), i.item.base_unit)})
    return {"id": r.id, "name": r.name, "category_id": r.category_id, "category": r.category.name,
            "servings": r.servings, "instructions": r.instructions, "active": r.active,
            "household_size": household, "ingredients": ingredients}


def _save_recipe(db: Session, recipe: Recipe, body: RecipeIn) -> dict:
    if not db.get(Category, body.category_id):
        raise HTTPException(404, "Category not found")
    for ing in body.ingredients:
        item = db.get(Item, ing.item_id)
        if not item:
            raise HTTPException(404, "Ingredient item not found")
        engine.to_base(ing.quantity, ing.unit, item.base_unit)  # validates the unit
    for key, value in body.model_dump(exclude={"ingredients"}).items():
        setattr(recipe, key, value)
    recipe.ingredients.clear()
    db.add(recipe)
    db.flush()  # delete old rows before inserting, for the unique constraint
    recipe.ingredients.extend(RecipeIngredient(**i.model_dump()) for i in body.ingredients)
    # A fixed schedule dish must stay inside the day's category.
    for day in db.scalars(select(ScheduleDay).where(ScheduleDay.recipe_id == recipe.id)):
        if day.category_id != recipe.category_id:
            day.recipe_id = None
    db.commit()
    db.expire_all()
    return recipe_view(db.get(Recipe, recipe.id), load_settings(db).household_size)


@api.get("/recipes")
def recipes(db: Session = Depends(get_db)):
    household = load_settings(db).household_size
    return [recipe_view(r, household) for r in db.scalars(select(Recipe).order_by(Recipe.name))]


@api.post("/recipes", status_code=201)
def create_recipe(body: RecipeIn, db: Session = Depends(get_db)):
    return _save_recipe(db, Recipe(), body)


@api.put("/recipes/{recipe_id}")
def update_recipe(recipe_id: int, body: RecipeIn, db: Session = Depends(get_db)):
    recipe = db.get(Recipe, recipe_id)
    if not recipe:
        raise HTTPException(404, "Recipe not found")
    return _save_recipe(db, recipe, body)


@api.delete("/recipes/{recipe_id}", status_code=204)
def delete_recipe(recipe_id: int, db: Session = Depends(get_db)):
    recipe = db.get(Recipe, recipe_id)
    if not recipe:
        raise HTTPException(404, "Recipe not found")
    pending = db.scalar(select(DailyMenu.id).where(
        DailyMenu.recipe_id == recipe_id, ~DailyMenu.cooked, DailyMenu.menu_date >= local_today(db)).limit(1))
    if pending:
        raise DomainError("This recipe is on an upcoming menu. Change that menu first.", 409)
    db.delete(recipe)
    db.commit()


def week_days(db: Session, today) -> list[dict]:
    """Monday to Sunday of the week containing tomorrow (so on Sunday it is already next week).
    A menu planned for a date wins over the weekly schedule."""
    slots = {s.weekday: s for s in db.scalars(select(ScheduleDay))}
    days = []
    tomorrow = today + timedelta(days=1)
    monday = tomorrow - timedelta(days=tomorrow.weekday())
    for day in (monday + timedelta(days=n) for n in range(7)):
        menu, slot = grocery.menu_for(db, day), slots.get(day.weekday())
        fixed = slot.recipe.name if slot and slot.recipe and day >= today else None
        days.append({
            "date": day.isoformat(),
            "dish": menu.recipe_name if menu else fixed,
            "category": menu.category_name if menu else slot.category.name if slot else "",
        })
    return days


@api.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    settings = load_settings(db)
    today = local_today(db)
    upcoming = grocery.menu_for(db, today + timedelta(days=1))
    shopping = grocery.shopping_list(db, upcoming) if upcoming else None
    items = db.scalars(select(Item).order_by(Item.name)).all()
    return {
        "today": today.isoformat(), "household_size": settings.household_size,
        "tomorrow_menu": menu_view(upcoming) if upcoming else None,
        "week": week_days(db, today),
        "inventory": {
            "total": len(items), "in_stock": sum(i.quantity > 0 for i in items),
            "low": [f"{i.name} ({engine.fmt(i.quantity, i.base_unit)})" for i in items
                    if i.low_stock_threshold > 0 and i.quantity <= i.low_stock_threshold],
        },
        "pending": [l for l in shopping["lines"] if l["to_buy"] > 0] if shopping else [],
        "estimated_cost": shopping["estimated_total"] if shopping else 0,
        "activity": [{"id": a.id, "kind": a.kind, "message": a.message, "at": a.created_at.isoformat() + "Z"}
                     for a in db.scalars(select(Activity).order_by(Activity.id.desc()).limit(10))],
    }


app.include_router(public)
app.include_router(api)
