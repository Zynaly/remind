"""Menu service: Gemini-assisted generation, manual changes and history."""
from datetime import date as Date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core import assistant, grocery, planning, voting
from ..db import get_db
from ..models import DailyMenu
from ..security import require_admin, require_internal
from ..web import create_app

app = create_app("menu")
api = APIRouter(prefix="/api/menu", dependencies=[Depends(require_admin)])
internal = APIRouter(prefix="/internal", dependencies=[Depends(require_internal)])


class Generate(BaseModel):
    date: Date | None = None  # defaults to tomorrow
    force: bool = False       # replace an existing menu with a new suggestion
    recipe_id: int | None = None  # administrator's explicit choice


def _generate(body: Generate, db: Session) -> dict:
    day = body.date or grocery.tomorrow(db)
    menu = planning.generate(db, day, force=body.force, recipe_id=body.recipe_id)
    if day == grocery.tomorrow(db):
        voting.apply(db, day)  # the newly set dish still has to beat the votes
        menu = grocery.menu_for(db, day)
    db.commit()
    return planning.menu_view(menu)


@api.post("/generate")
def generate(body: Generate, db: Session = Depends(get_db)):
    return _generate(body, db)


@internal.post("/generate")
def generate_internal(body: Generate, db: Session = Depends(get_db)):
    return _generate(body, db)


class ChatMessage(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    text: str = Field(min_length=1, max_length=4000)


class Chat(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=20)


@api.post("/chat")
def chat(body: Chat):
    if body.messages[-1].role != "user":
        raise HTTPException(422, "The last message must be from you")
    return assistant.chat([m.model_dump() for m in body.messages])


@api.get("/history")
def history(limit: int = 60, db: Session = Depends(get_db)):
    menus = db.scalars(select(DailyMenu).order_by(DailyMenu.menu_date.desc()).limit(max(1, min(limit, 366))))
    return [planning.menu_view(m) for m in menus]


@api.post("/{menu_id}/cooked")
def cooked(menu_id: int, db: Session = Depends(get_db)):
    menu = db.get(DailyMenu, menu_id)
    if not menu:
        raise HTTPException(404, "Menu not found")
    grocery.mark_cooked(db, menu)
    db.commit()
    return planning.menu_view(menu)


app.include_router(api)
app.include_router(internal)
