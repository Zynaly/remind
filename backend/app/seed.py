"""Create tables, secure them and load starter data. Safe to re-run.

    python -m app.seed
"""
from sqlalchemy import inspect, select, text

from .core.settings import AppSettings, save_settings
from .db import get_engine, new_session
from .models import Base, Category, Item, PackItem, Recipe, RecipeIngredient, ScheduleDay, Setting, User

# name: (base unit, rough PKR estimate, per this many base units). Edit in the CMS.
ITEMS = {
    "Onion": ("g", 120, 1000), "Tomato": ("g", 150, 1000), "Potato": ("g", 100, 1000),
    "Cauliflower": ("g", 150, 1000), "Okra": ("g", 250, 1000), "Peas": ("g", 250, 1000),
    "Carrot": ("g", 100, 1000), "Green beans": ("g", 250, 1000), "Green chilli": ("g", 200, 1000),
    "Ginger": ("g", 600, 1000), "Garlic": ("g", 500, 1000), "Coriander leaves": ("g", 200, 1000),
    "Yogurt": ("g", 250, 1000), "Cooking oil": ("ml", 580, 1000), "Salt": ("g", 60, 1000),
    "Red chilli powder": ("g", 800, 1000), "Turmeric": ("g", 700, 1000), "Cumin": ("g", 2000, 1000),
    "Garam masala": ("g", 2000, 1000), "Black pepper": ("g", 2500, 1000), "Chana daal": ("g", 350, 1000),
    "Moong daal": ("g", 400, 1000), "Lobia": ("g", 450, 1000), "Kala chana": ("g", 380, 1000),
    "Chicken": ("g", 650, 1000), "Basmati rice": ("g", 380, 1000), "Wheat flour": ("g", 130, 1000),
}
CATEGORIES = ["Vegetables", "Daal chana or moong", "Simple chicken", "Rice + vegetables", "Beans", "Chicken karahi"]
WEEK = ["Vegetables", "Daal chana or moong", "Vegetables", "Simple chicken", "Rice + vegetables",
        "Beans", "Chicken karahi"]
# Long-lasting items: name: (one pack in base units, days a pack lasts). Edit on the Stock-up page.
PACKS = {
    "Cooking oil": (1000, 10), "Salt": (800, 45), "Red chilli powder": (200, 25), "Turmeric": (100, 25),
    "Cumin": (100, 30), "Garam masala": (100, 45), "Black pepper": (100, 60), "Wheat flour": (10000, 16),
    "Basmati rice": (5000, 30), "Chana daal": (1000, 30), "Moong daal": (1000, 30), "Lobia": (1000, 30),
    "Kala chana": (1000, 30), "Onion": (2000, 8),
}
# Quantities are for 4 people.
BASE = {"Onion": 250, "Tomato": 250, "Cooking oil": 90, "Salt": 15, "Red chilli powder": 8,
        "Turmeric": 4, "Ginger": 15, "Garlic": 15}
ROTI = {"Wheat flour": 600}
RECIPES = {
    "Vegetables": {
        "Aloo Gobi": {"Potato": 500, "Cauliflower": 750, "Green chilli": 20, **ROTI},
        "Bhindi Masala": {"Okra": 750, "Green chilli": 20, **ROTI},
        "Aloo Matar": {"Potato": 600, "Peas": 400, **ROTI},
    },
    "Daal chana or moong": {
        "Chana Daal": {"Chana daal": 300, "Cumin": 5, **ROTI},
        "Moong Daal": {"Moong daal": 300, "Cumin": 5, **ROTI},
    },
    "Simple chicken": {
        "Chicken Salan": {"Chicken": 1000, "Yogurt": 150, "Garam masala": 5, **ROTI},
        "Aloo Chicken": {"Chicken": 750, "Potato": 500, "Garam masala": 5, **ROTI},
    },
    "Rice + vegetables": {
        "Vegetable Pulao": {"Basmati rice": 700, "Potato": 250, "Peas": 200, "Carrot": 200, "Cumin": 5},
        "Matar Pulao": {"Basmati rice": 700, "Peas": 400, "Cumin": 5},
    },
    "Beans": {
        "Lobia Masala": {"Lobia": 350, "Cumin": 5, **ROTI},
        "Kala Chana Curry": {"Kala chana": 350, "Cumin": 5, **ROTI},
        "Aloo Phaliyan": {"Green beans": 600, "Potato": 400, **ROTI},
    },
    "Chicken karahi": {
        "Chicken Karahi": {"Chicken": 1200, "Tomato": 600, "Green chilli": 40, "Black pepper": 5,
                           "Coriander leaves": 25, "Cooking oil": 150, **ROTI},
    },
}


def seed() -> None:
    engine = get_engine()
    new_pack_table = not inspect(engine).has_table(PackItem.__tablename__)
    Base.metadata.create_all(engine)
    if engine.dialect.name == "postgresql":
        # Supabase exposes the public schema over its REST API; RLS with no policies
        # blocks that, while the backend (table owner) is unaffected.
        with engine.begin() as conn:
            for table in Base.metadata.tables:
                conn.execute(text(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY'))

    with new_session() as db:
        if not db.get(Setting, 1):
            save_settings(db, AppSettings())
        # Starter content only goes into an empty database, so CMS deletions stick.
        if not db.scalar(select(Category.id).limit(1)):
            items = {n: Item(name=n, base_unit=u, price_pkr=p, price_quantity=q, quantity=0,
                             low_stock_threshold=0) for n, (u, p, q) in ITEMS.items()}
            cats = {n: Category(name=n) for n in CATEGORIES}
            db.add_all([*items.values(), *cats.values()])
            db.flush()
            for category, recipes in RECIPES.items():
                for name, own in recipes.items():
                    db.add(Recipe(name=name, category_id=cats[category].id, servings=4, ingredients=[
                        RecipeIngredient(item_id=items[i].id, quantity=q, unit=items[i].base_unit)
                        for i, q in {**BASE, **own}.items()]))
            db.add_all(ScheduleDay(weekday=d, category_id=cats[c].id) for d, c in enumerate(WEEK))
        db.commit()
    if new_pack_table:  # defaults once only, so removing one on the Stock-up page sticks
        with new_session() as db:
            for item in db.scalars(select(Item).where(Item.name.in_(PACKS))):
                size, days = PACKS[item.name]
                db.add(PackItem(item_id=item.id, pack_size=size, lasts_days=days))
            db.commit()
    with new_session() as db:
        if not db.scalar(select(User.id).limit(1)):
            print("No admin account yet. Run: python -m app.create_admin")
    print("Database ready.")


if __name__ == "__main__":
    seed()
