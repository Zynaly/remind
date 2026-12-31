"""Daily menu generation. The administrator's schedule always wins."""
import json
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import DailyMenu, Recipe, ScheduleDay
from . import engine, gemini
from .errors import DomainError
from .grocery import log, menu_for
from .settings import AppSettings, load_settings


def food_key(name: str) -> str:
    """'Tomatoes', 'tomato' and ' Tomato ' are the same food."""
    key = name.strip().lower()
    for suffix in ("oes", "s"):
        if key.endswith(suffix):
            return key[:-len(suffix)] + ("o" if suffix == "oes" else "")
    return key


def disliked_in(recipe: Recipe, settings: AppSettings) -> list[str]:
    disliked = {food_key(x) for x in settings.excluded_ingredients if x.strip()}
    return [i.item.name for i in recipe.ingredients if food_key(i.item.name) in disliked]


def allowed_recipes(db: Session, category_id: int, settings: AppSettings) -> list[Recipe]:
    recipes = db.scalars(
        select(Recipe).where(Recipe.category_id == category_id, Recipe.active).order_by(Recipe.id)).all()
    return [r for r in recipes if not disliked_in(r, settings)]


def estimate(recipe: Recipe, household: int) -> float:
    total = 0.0
    for ing in recipe.ingredients:
        qty = engine.scale(engine.to_base(ing.quantity, ing.unit, ing.item.base_unit), recipe.servings, household)
        total += engine.cost(qty, ing.item.price_pkr, ing.item.price_quantity) or 0
    return round(total)


def _choose(db: Session, day: date, category: str, candidates: list[Recipe],
            settings: AppSettings) -> tuple[Recipe, str, str]:
    history = db.scalars(
        select(DailyMenu).where(DailyMenu.menu_date < day, DailyMenu.menu_date >= day - timedelta(days=60))
        .order_by(DailyMenu.menu_date.desc())).all()
    last_used: dict[int, date] = {}
    for menu in history:
        last_used.setdefault(menu.recipe_id, menu.menu_date)
    rotation = min(candidates, key=lambda r: (last_used.get(r.id, date.min), r.id))

    if not settings.gemini_enabled or len(candidates) == 1:
        return rotation, "rotation", "Least recently cooked dish in this category"

    context = {
        "date": day.isoformat(), "weekday": day.strftime("%A"), "category": category,
        "instructions": settings.instructions, "preferred_dishes": settings.preferred_dishes,
        "disliked_foods": settings.excluded_ingredients,
        "daily_budget_pkr": settings.daily_budget_pkr or None,
        "recent_meals": [m.recipe_name for m in history[:14]],
        "candidates": [{"id": r.id, "name": r.name, "estimated_cost_pkr": estimate(r, settings.household_size)}
                       for r in candidates],
    }
    answer = gemini.ask_json(
        "You plan meals for a household mess in Lahore, Pakistan. Choose exactly one candidate by id. "
        "Favour variety and respect the instructions and budget. Give a one-sentence reason.\n"
        + json.dumps(context),
        {"type": "OBJECT", "required": ["recipe_id", "reason"],
         "properties": {"recipe_id": {"type": "INTEGER"}, "reason": {"type": "STRING"}}})
    chosen = next((r for r in candidates if answer and r.id == answer.get("recipe_id")), None)
    if chosen is None:
        return rotation, "rotation", "AI suggestion unavailable; least recently cooked dish"
    return chosen, "gemini", str(answer.get("reason", ""))[:300]


def generate(db: Session, day: date, *, force: bool = False, recipe_id: int | None = None,
             chosen_by: tuple[str, str] = ("manual", "Chosen by administrator")) -> DailyMenu:
    """Create the menu for `day`. Without force/recipe_id, an existing menu is returned unchanged."""
    existing = menu_for(db, day)
    if existing and not force and recipe_id is None:
        return existing
    if existing and existing.cooked:
        raise DomainError("A cooked menu cannot be changed", 409)

    settings = load_settings(db)
    slot = db.scalar(select(ScheduleDay).where(ScheduleDay.weekday == day.weekday()))
    if slot is None:
        raise DomainError("No schedule configured for this weekday")

    if recipe_id is not None:  # explicit administrator choice
        recipe = db.get(Recipe, recipe_id)
        if recipe is None:
            raise DomainError("Recipe not found", 404)
        source, reason = chosen_by
    elif not slot.auto_generate and not force:
        raise DomainError(f"Automatic menu generation is disabled for {day.strftime('%A')}", 409)
    elif slot.recipe and slot.recipe.active and not force and not disliked_in(slot.recipe, settings):
        recipe, source, reason = slot.recipe, "fixed", "Fixed dish in the weekly schedule"
    else:
        candidates = allowed_recipes(db, slot.category_id, settings)
        if existing and len(candidates) > 1:  # regenerate means "something different"
            candidates = [r for r in candidates if r.id != existing.recipe_id]
        if not candidates:
            raise DomainError(f"No usable recipe in category '{slot.category.name}'. Add one without the foods you dislike.")
        recipe, source, reason = _choose(db, day, slot.category.name, candidates, settings)

    menu = existing or DailyMenu(menu_date=day)
    if existing and existing.recipe_id != recipe.id:
        menu.adjustments.clear()
    menu.recipe, menu.recipe_name, menu.category_name = recipe, recipe.name, recipe.category.name
    menu.source, menu.reason = source, reason
    db.add(menu)
    log(db, "menu", f"{day}: {recipe.name} ({source})")
    try:
        db.flush()
    except IntegrityError:  # another request generated it first
        db.rollback()
        winner = menu_for(db, day)
        if winner is None:
            raise
        return winner
    return menu


def menu_view(menu: DailyMenu) -> dict:
    return {
        "id": menu.id, "date": menu.menu_date.isoformat(), "weekday": menu.menu_date.strftime("%A"),
        "recipe_id": menu.recipe_id, "dish": menu.recipe_name, "category": menu.category_name,
        "source": menu.source, "reason": menu.reason, "cooked": menu.cooked,
    }
