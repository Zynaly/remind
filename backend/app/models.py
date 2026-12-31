from datetime import date, datetime, timezone

from sqlalchemy import JSON, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class Setting(Base):
    __tablename__ = "settings"
    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)


class Item(Base):
    """Ingredient catalogue. Stock, prices and recipes all use base_unit."""
    __tablename__ = "items"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    base_unit: Mapped[str] = mapped_column(String(8))  # g | ml | pcs
    quantity: Mapped[float] = mapped_column(default=0)
    low_stock_threshold: Mapped[float] = mapped_column(default=0)
    purchased_on: Mapped[date | None]
    price_pkr: Mapped[float | None]          # estimated price ...
    price_quantity: Mapped[float | None]     # ... for this many base units
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class Recipe(Base):
    __tablename__ = "recipes"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    servings: Mapped[int] = mapped_column(default=4)
    instructions: Mapped[str] = mapped_column(Text, default="")
    active: Mapped[bool] = mapped_column(default=True)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
    category: Mapped[Category] = relationship(lazy="joined")
    ingredients: Mapped[list["RecipeIngredient"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin")


class RecipeIngredient(Base):
    __tablename__ = "recipe_ingredients"
    __table_args__ = (UniqueConstraint("recipe_id", "item_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id", ondelete="CASCADE"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    quantity: Mapped[float]
    unit: Mapped[str] = mapped_column(String(8))
    item: Mapped[Item] = relationship(lazy="joined")


class ScheduleDay(Base):
    __tablename__ = "weekly_schedule"
    id: Mapped[int] = mapped_column(primary_key=True)
    weekday: Mapped[int] = mapped_column(unique=True)  # 0 = Monday
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    recipe_id: Mapped[int | None] = mapped_column(ForeignKey("recipes.id", ondelete="SET NULL"))
    meal_time: Mapped[str] = mapped_column(String(5), default="13:00")
    auto_generate: Mapped[bool] = mapped_column(default=True)
    category: Mapped[Category] = relationship(lazy="joined")
    recipe: Mapped[Recipe | None] = relationship(lazy="joined")


class DailyMenu(Base):
    __tablename__ = "daily_menus"
    id: Mapped[int] = mapped_column(primary_key=True)
    menu_date: Mapped[date] = mapped_column(unique=True)
    recipe_id: Mapped[int | None] = mapped_column(ForeignKey("recipes.id", ondelete="SET NULL"))
    recipe_name: Mapped[str] = mapped_column(String(120))
    category_name: Mapped[str] = mapped_column(String(80))
    source: Mapped[str] = mapped_column(String(20))  # gemini | fixed | rotation | manual
    reason: Mapped[str] = mapped_column(Text, default="")
    cooked: Mapped[bool] = mapped_column(default=False)
    # Snapshot taken when cooked, so later recipe edits do not rewrite history.
    cooked_lines: Mapped[list | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    recipe: Mapped[Recipe | None] = relationship(lazy="joined")
    adjustments: Mapped[list["ShoppingAdjustment"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin")


class ShoppingAdjustment(Base):
    """Manual changes layered on top of the calculated shopping list."""
    __tablename__ = "shopping_lists"
    __table_args__ = (UniqueConstraint("menu_id", "item_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    menu_id: Mapped[int] = mapped_column(ForeignKey("daily_menus.id", ondelete="CASCADE"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"))
    extra: Mapped[float] = mapped_column(default=0)
    removed: Mapped[bool] = mapped_column(default=False)
    purchased: Mapped[float] = mapped_column(default=0)
    item: Mapped[Item] = relationship(lazy="joined")


class MessageLog(Base):
    __tablename__ = "message_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    wa_message_id: Mapped[str | None] = mapped_column(String(200), unique=True)
    direction: Mapped[str] = mapped_column(String(3))  # in | out
    phone: Mapped[str] = mapped_column(String(20))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20))
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class Notification(Base):
    """One row per (menu date, phone): makes scheduled sends idempotent."""
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("menu_date", "phone"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    menu_date: Mapped[date]
    phone: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    attempts: Mapped[int] = mapped_column(default=0)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class Activity(Base):
    __tablename__ = "activity_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class DailyEssential(Base):
    """Bought every day whatever the dish is. Quantity is in the item's base unit, for the household."""
    __tablename__ = "daily_essentials"
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), primary_key=True)
    quantity: Mapped[float]
    item: Mapped[Item] = relationship(lazy="joined")


class Secret(Base):
    """API keys managed from the dashboard, encrypted with ENCRYPTION_KEY."""
    __tablename__ = "secrets"
    name: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class PackItem(Base):
    """Long-lasting items (oil, salt, flour...): bought as whole packs, and only when marked finished."""
    __tablename__ = "pack_items"
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), primary_key=True)
    pack_size: Mapped[float]                            # one pack, in the item's base unit
    packs: Mapped[int] = mapped_column(default=1)       # how many to buy next time
    lasts_days: Mapped[int] = mapped_column(default=0)  # how long one pack lasts; 0 = not set
    short: Mapped[bool] = mapped_column(default=False)
    sent_for: Mapped[date | None]                       # menu date of the message that listed it
    refilled_on: Mapped[date | None]
    item: Mapped[Item] = relationship(lazy="joined")


class Member(Base):
    """A roommate: may sign in only to vote. Managed by the admin."""
    __tablename__ = "members"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    email: Mapped[str] = mapped_column(String(200), unique=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class Vote(Base):
    """One dish per person per day. voter is "admin" or a member id."""
    __tablename__ = "votes"
    __table_args__ = (UniqueConstraint("voter", "menu_date"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    voter: Mapped[str] = mapped_column(String(20))
    menu_date: Mapped[date]
    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id", ondelete="CASCADE"))
    voted_at: Mapped[datetime] = mapped_column(default=utcnow)
    recipe: Mapped[Recipe] = relationship(lazy="joined")


class MenuPlan(Base):
    """The dish that was set for a day before votes, so votes can be compared with it and undone."""
    __tablename__ = "menu_plans"
    menu_date: Mapped[date] = mapped_column(primary_key=True)
    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(Text, default="")


class Proposal(Base):
    """A dish a voter typed in. Its recipe stays out of the catalogue unless it wins."""
    __tablename__ = "proposals"
    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id", ondelete="CASCADE"), primary_key=True)
    suggested_by: Mapped[str] = mapped_column(String(60))
    ingredients: Mapped[list] = mapped_column(JSON)  # for 4 people; becomes recipe rows when it wins


class PasswordReset(Base):
    """A pending "forgot password" link."""
    __tablename__ = "password_resets"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(200))
    expires_at: Mapped[datetime]
