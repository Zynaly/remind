import hashlib
import hmac
import json
import os
import tempfile
from datetime import date, timedelta

os.environ.update(
    DATABASE_URL="sqlite:///" + tempfile.mktemp(suffix=".db").replace("\\", "/"),
    JWT_SECRET="x" * 40, ENCRYPTION_KEY="e" * 40,
    CRON_SECRET="cron-secret-value", INTERNAL_API_KEY="internal", GEMINI_API_KEY="",
    WHATSAPP_APP_SECRET="appsecret", WHATSAPP_VERIFY_TOKEN="verify", WHATSAPP_ACCESS_TOKEN="",
)

import pytest
from fastapi.testclient import TestClient

from app.core import commands, engine, grocery, planning, secret_store
from app.core.errors import DomainError
from app.db import new_session
from app.models import Secret, User
from app.security import hash_password
from app.seed import seed
from app.services import cms, inventory, menu, whatsapp


@pytest.fixture(scope="module", autouse=True)
def database():
    seed()
    with new_session() as db:
        db.add(User(email="admin@test.local", password_hash=hash_password("password-123456")))
        db.commit()


@pytest.fixture(scope="module")
def auth():
    r = TestClient(cms.app).post("/api/auth/login",
                                 json={"email": "admin@test.local", "password": "password-123456"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_scaling_and_units():
    assert engine.scale(1000, 4, 6) == 1500
    assert engine.to_base(1.5, "kg", "g") == 1500
    with pytest.raises(DomainError):
        engine.to_base(1, "l", "g")


def test_shortage_and_cost():
    assert engine.shortage(1000, 500) == 500
    assert engine.shortage(100, 500) == 0
    assert engine.cost(500, 100, 1000) == 50


def test_endpoints_need_login():
    for app, path in [(cms.app, "/api/recipes"), (inventory.app, "/api/inventory"), (menu.app, "/api/menu/history")]:
        assert TestClient(app).get(path).status_code == 401
    assert TestClient(menu.app).post("/internal/generate", json={}).status_code == 401
    assert TestClient(whatsapp.app).get("/api/cron/daily").status_code == 401


def test_menu_to_purchase_to_cooked(auth):
    stock = TestClient(inventory.app)
    potato = next(i for i in stock.get("/api/inventory", headers=auth).json() if i["name"] == "Potato")
    stock.put(f"/api/inventory/{potato['id']}", headers=auth, json={**potato, "quantity": 100})

    with new_session() as db:
        today = grocery.local_today(db)
        monday = today + timedelta(days=(7 - today.weekday()) % 7 or 7)
        m = planning.generate(db, monday)
        assert m.category_name == "Vegetables"
        assert planning.generate(db, monday).id == m.id  # idempotent
        db.commit()

        lines = grocery.shopping_list(db, m)["lines"]
        for line in lines:
            assert line["to_buy"] == (0 if line["pack"] else engine.shortage(line["required"], line["available"]))
        assert grocery.mark_purchased(db, m)
        assert grocery.mark_purchased(db, m) == []  # repeating adds nothing
        db.commit()
        with pytest.raises(DomainError):
            grocery.mark_cooked(db, m)  # future menu

        current = planning.generate(db, today, force=True)
        db.commit()
        grocery.mark_cooked(db, current)
        db.commit()
        with pytest.raises(DomainError):
            grocery.mark_cooked(db, current)


def test_message_rules():
    assert commands.parse_rules("Tomorrow's menu")["intent"] == "tomorrow_menu"
    assert commands.parse_rules("What do we need for tomorrow?")["intent"] == "grocery_list"
    assert commands.parse_rules("Remove onions because we already have them.")["item"] == "onions"
    assert commands.parse_rules("How much chicken do we need")["item"] == "chicken"
    assert commands.parse_rules("add 2 kg onion") == {"intent": "add_item", "quantity": 2.0, "unit": "kg", "item": "onion"}


def test_webhook_signature_and_dedup(auth):
    client = TestClient(whatsapp.app)
    settings = TestClient(cms.app).get("/api/settings", headers=auth).json()["settings"]
    TestClient(cms.app).put("/api/settings", headers=auth, json={**settings, "recipients": ["+92 300 1234567"]})
    body = json.dumps({"entry": [{"changes": [{"value": {"messages": [
        {"id": "wamid.1", "from": "923001234567", "text": {"body": "help"}}]}}]}]}).encode()
    assert client.post("/api/whatsapp/webhook", content=body).status_code == 401
    signature = "sha256=" + hmac.new(b"appsecret", body, hashlib.sha256).hexdigest()
    for _ in range(2):
        assert client.post("/api/whatsapp/webhook", content=body,
                           headers={"x-hub-signature-256": signature}).status_code == 200
    log = client.get("/api/whatsapp/messages", headers=auth).json()
    assert [m["direction"] for m in log].count("in") == 1


def test_essentials_are_added_to_the_list(auth):
    client = TestClient(cms.app)
    item = next(i for i in TestClient(inventory.app).get("/api/inventory", headers=auth).json() if i["name"] == "Yogurt")
    assert client.put("/api/essentials", headers=auth, json=[{"item_id": item["id"], "quantity": 500}]).status_code == 200
    with new_session() as db:
        m = planning.generate(db, grocery.tomorrow(db), force=True)
        db.commit()
        assert grocery.requirements(db, m)[item["id"]] >= 500


def test_secrets_are_encrypted():
    with new_session() as db:
        secret_store.put(db, "gemini_api_key", "plain-key-value")
        db.commit()
        assert "plain-key-value" not in db.get(Secret, "gemini_api_key").value
        assert secret_store.read(db, "gemini_api_key") == "plain-key-value"


def test_account_change_needs_current_password(auth):
    client = TestClient(cms.app)
    body = {"current_password": "wrong", "email": "admin@test.local", "new_password": "another-password"}
    assert client.put("/api/account", headers=auth, json=body).status_code == 403


def test_assistant_actions_validate_and_apply(monkeypatch):
    from app.core import assistant, gemini
    assert "error" in assistant.run_tool("set_stock", {"item": "Onion", "quantity": -1, "unit": "g"})
    assert "error" in assistant.run_tool("delete_everything", {})
    assert "done" in assistant.run_tool("save_recipe", {
        "name": "Test Daal", "category": "Daal", "ingredients": [{"item": "Masoor daal", "quantity": 0.3, "unit": "kg"}]})

    replies = iter([
        {"parts": [{"functionCall": {"name": "set_stock", "args": {"item": "onion", "quantity": 2, "unit": "kg"}}}]},
        {"parts": [{"text": "Noted."}]},
    ])
    monkeypatch.setattr(gemini, "generate", lambda body, candidates=None: (next(replies), "test-model"))
    result = assistant.chat([{"role": "user", "text": "I have 2 kg onion"}])
    assert result["reply"] == "Noted." and result["actions"] == ["Stock: Onion is now 2 kg"]


def test_chat_needs_login():
    assert TestClient(menu.app).post("/api/menu/chat", json={"messages": []}).status_code == 401


def test_manual_send_has_no_daily_limit(monkeypatch):
    from app.core import notify, whatsapp as wa
    from app.core.settings import load_settings, save_settings
    sent = []
    monkeypatch.setattr(wa, "send_text", lambda db, phone, text: sent.append(phone) or True)
    with new_session() as db:
        settings = load_settings(db)
        settings.recipients, settings.notifications_enabled, settings.notification_time = ["923001234567"], True, "00:00"
        save_settings(db, settings)
        planning.generate(db, grocery.tomorrow(db))
        db.commit()
        for _ in range(3):
            assert notify.send_now(db, None)["sent"] == 1
        assert notify.run_daily(db, None)["sent"] == 1
        assert notify.run_daily(db, None)["sent"] == 0  # scheduled: once only
    assert len(sent) == 4


def test_disliked_foods_match_plurals():
    from types import SimpleNamespace as NS

    from app.core.planning import disliked_in
    from app.core.settings import AppSettings

    recipe = NS(ingredients=[NS(item=NS(name=n)) for n in ("Tomato", "Okra", "Salt")])
    assert disliked_in(recipe, AppSettings(excluded_ingredients=["tomatoes", "okra "])) == ["Tomato", "Okra"]
    assert disliked_in(recipe, AppSettings()) == []


def test_long_lasting_items_are_bought_only_when_finished_and_reset_after_sending():
    from app.models import Item, PackItem

    with new_session() as db:
        day = date.today() + timedelta(days=40)
        menu_row = planning.generate(db, day)
        oil = db.query(Item).filter_by(name="Cooking oil").one()

        def oil_to_buy(m):
            return sum(l["to_buy"] for l in grocery.shopping_list(db, m)["lines"] if l["item_id"] == oil.id)

        assert oil_to_buy(menu_row) == 0  # recipes never buy it by the millilitre
        pack = db.get(PackItem, oil.id)
        pack.short, pack.packs = True, 2
        db.flush()
        assert oil_to_buy(menu_row) == 2000
        grocery.packs_sent(db, menu_row)
        db.flush()
        assert pack.short is False
        assert oil_to_buy(menu_row) == 2000  # resending the same day shows the same list
        assert oil_to_buy(planning.generate(db, day + timedelta(days=1))) == 0
        for wanted in (500, 0, 3000):  # the list can be edited down, off and up
            grocery.set_quantity(db, menu_row, oil, wanted)
            assert oil_to_buy(menu_row) == wanted
        db.rollback()


def test_dashboard_week_runs_monday_to_sunday_and_shows_the_planned_dish(auth):
    with new_session() as db:
        tomorrow = grocery.tomorrow(db)
        planned = planning.generate(db, tomorrow)
        db.commit()
        dish = planned.recipe_name
    data = TestClient(cms.app).get("/api/dashboard", headers=auth).json()
    week = data["week"]
    assert len(week) == 7 and date.fromisoformat(week[0]["date"]).weekday() == 0
    assert next(d["dish"] for d in week if d["date"] == tomorrow.isoformat()) == dish
    assert data["tomorrow_menu"]["dish"] == dish


def test_only_three_follow_ups_are_answered_after_each_menu(monkeypatch):
    from app.core import messages
    from app.core.settings import load_settings, save_settings
    from app.models import MessageLog

    phone, replies = "923009990001", []
    monkeypatch.setattr(whatsapp.assistant, "chat",
                        lambda history, whatsapp: {"reply": "smart answer", "actions": []})
    monkeypatch.setattr(whatsapp.whatsapp, "send_text", lambda db, to, text: replies.append(text))
    with new_session() as db:
        settings = load_settings(db)
        before = list(settings.recipients)
        settings.recipients = before + [phone]
        save_settings(db, settings)
        db.commit()

        def menu_sent():
            db.add(MessageLog(direction="out", phone=phone, body=messages.GREETING + " menu", status="sent"))
            db.commit()

        def ask(n):
            whatsapp.handle_message(db, {"from": phone, "id": f"limit-{n}", "text": {"body": "what else?"}})

        menu_sent()
        for n in range(5):
            ask(n)
        assert replies == ["smart answer"] * 3
        menu_sent()  # a new menu starts a new allowance
        ask(5)
        assert len(replies) == 4
        settings.recipients = before
        save_settings(db, settings)
        db.commit()


def test_whatsapp_cannot_change_anything():
    from app.core import assistant
    from app.core.settings import load_settings, save_settings

    assert assistant.WHATSAPP_TOOLS == {"get_overview", "get_recipe", "get_grocery_list"}
    with new_session() as db:
        settings = load_settings(db)
        settings.gemini_enabled = False
        save_settings(db, settings)
        db.commit()
        for text in ("add 2 kg onion", "remove onion", "bought all", "change dish"):
            assert whatsapp.answer(db, text, []) == whatsapp.FINAL
        settings.gemini_enabled = True
        save_settings(db, settings)
        db.commit()

def test_voting_rules_and_roommate_access(auth):
    from sqlalchemy import delete, inspect

    from app.core import voting
    from app.core.settings import load_settings, save_settings
    from app.db import ensure_tables, get_engine
    from app.models import MenuPlan, Recipe, Vote

    client = TestClient(cms.app)
    member = {"name": "Ali", "email": "ali@test.local", "password": "roommate-pass"}
    assert client.post("/api/members", json=member, headers=auth).status_code == 201
    login = client.post("/api/auth/login", json={"email": member["email"], "password": member["password"]}).json()
    ali = {"Authorization": f"Bearer {login['token']}"}
    assert login["role"] == "member"
    for app, path in [(cms.app, "/api/members"), (cms.app, "/api/settings"), (inventory.app, "/api/inventory"),
                      (menu.app, "/api/menu/history"), (whatsapp.app, "/api/whatsapp/messages")]:
        assert TestClient(app).get(path, headers=ali).status_code == 401

    with new_session() as db:
        settings = load_settings(db)
        saved = settings.model_copy(deep=True)
        settings.notification_time, settings.excluded_ingredients = "23:59", ["Okra"]
        save_settings(db, settings)
        day = grocery.tomorrow(db)
        ids = {r.name: r.id for r in db.query(Recipe)}
        db.execute(delete(Vote))
        db.execute(delete(MenuPlan))
        planning.generate(db, day, recipe_id=ids["Aloo Gobi"])  # the dish already set
        db.commit()

    def vote(who, dish):
        return client.put("/api/vote", json={"recipe_id": ids[dish]}, headers=who).json()

    client.post("/api/members", json=member | {"name": "Sara", "email": "sara@test.local"}, headers=auth)
    token = client.post("/api/auth/login", json={"email": "sara@test.local", "password": member["password"]}).json()
    sara = {"Authorization": f"Bearer {token['token']}"}

    # One vote each for the set dish and another: equal, so the set dish stays.
    assert vote(auth, "Aloo Gobi")["menu"]["dish"] == "Aloo Gobi"
    assert vote(ali, "Chana Daal")["menu"]["dish"] == "Aloo Gobi"
    # More votes than the set dish wins, even with a disliked food.
    vote(auth, "Bhindi Masala")
    page = vote(sara, "Bhindi Masala")
    assert page["menu"]["dish"] == "Bhindi Masala" and page["menu"]["source"] == "vote"
    assert page["set_dish"] == ids["Aloo Gobi"]
    # Tie between two others that both beat the set dish: the one without a disliked food wins.
    assert vote(sara, "Chana Daal")["menu"]["dish"] == "Chana Daal"
    vote(sara, "Matar Pulao")
    assert vote(auth, "Bhindi Masala")["menu"]["dish"] == "Chana Daal"  # all 1: Ali voted first of the liked
    # Withdrawing votes brings the set dish back.
    client.delete("/api/vote", headers=sara)
    client.delete("/api/vote", headers=auth)
    page = client.delete("/api/vote", headers=ali).json()
    assert page["menu"]["dish"] == "Aloo Gobi" and page["menu"]["source"] == "manual"
    vote(ali, "Chana Daal")

    member_id = client.get("/api/members", headers=auth).json()[0]["id"]
    client.delete(f"/api/members/{member_id}", headers=auth)
    assert client.get("/api/vote", headers=ali).status_code == 401
    with new_session() as db:
        save_settings(db, saved)
        db.commit()

    Vote.__table__.drop(get_engine())  # as after deploying a version with a new table
    ensure_tables()
    assert inspect(get_engine()).has_table("votes")
