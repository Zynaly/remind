"""Roommates vote for tomorrow's dish. The dish already set stays unless another one gets MORE votes."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import MenuPlan, Member, Recipe, Vote
from . import grocery, planning
from .settings import AppSettings, load_settings, local_now


def is_closed(settings: AppSettings) -> bool:
    """Voting for tomorrow stops when the daily message is due."""
    return local_now(settings).strftime("%H:%M") >= settings.notification_time


def names(db: Session) -> dict[str, str]:
    return {"admin": "Zain"} | {str(m.id): m.name for m in db.scalars(select(Member))}


def tally(db: Session, day: date) -> list[dict]:
    """Dishes with votes, best first: most votes; on a tie, dishes without disliked foods, then earliest vote."""
    settings = load_settings(db)
    who = names(db)
    results: dict[int, dict] = {}
    for vote in db.scalars(select(Vote).where(Vote.menu_date == day).order_by(Vote.voted_at, Vote.id)):
        if vote.voter not in who or not vote.recipe.active:
            continue
        row = results.setdefault(vote.recipe_id, {
            "recipe_id": vote.recipe_id, "name": vote.recipe.name, "voters": [], "first": (vote.voted_at, vote.id),
            "disliked": planning.disliked_in(vote.recipe, settings)})
        row["voters"].append(who[vote.voter])
    ranked = sorted(results.values(), key=lambda r: (-len(r["voters"]), bool(r["disliked"]), r["first"]))
    return [{k: v for k, v in r.items() if k != "first"} | {"votes": len(r["voters"])} for r in ranked]


def set_dish(db: Session, day: date) -> int | None:
    """The dish votes are compared with: what was set before any vote changed it."""
    menu = grocery.menu_for(db, day)
    if menu is None:
        return None
    if menu.source != "vote":
        return menu.recipe_id
    plan = db.get(MenuPlan, day)
    return plan.recipe_id if plan else menu.recipe_id


def apply(db: Session, day: date) -> None:
    """Re-decide the day's dish from the votes. Call after a vote, or after the set dish changes."""
    menu = grocery.menu_for(db, day)
    if menu is None or menu.cooked or menu.recipe_id is None:
        return
    plan = db.get(MenuPlan, day)
    if menu.source != "vote":  # this is the set dish: remember it
        if plan is None:
            plan = MenuPlan(menu_date=day)
            db.add(plan)
        plan.recipe_id, plan.source, plan.reason = menu.recipe_id, menu.source, menu.reason
        db.flush()
    elif plan is None:
        return
    ranked = tally(db, day)
    for_set = next((r["votes"] for r in ranked if r["recipe_id"] == plan.recipe_id), 0)
    top = ranked[0] if ranked else None
    if top and top["votes"] > for_set:
        total = sum(r["votes"] for r in ranked)
        planning.generate(db, day, recipe_id=top["recipe_id"],
                          chosen_by=("vote", f"Chosen by vote: {top['votes']} of {total}"))
    elif menu.source == "vote":
        planning.generate(db, day, recipe_id=plan.recipe_id, chosen_by=(plan.source, plan.reason))
