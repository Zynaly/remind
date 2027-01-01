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


def test_dry_foods_are_weighed_and_liquids_are_not():
    assert engine.as_weight("Black-eyed peas", 2, "cup") == (384.0, "g")
    assert engine.as_weight("Turmeric powder", 0.5, "tsp") == (1.2, "g")
    assert engine.as_weight("Cooking oil", 90, "ml") == (90, "ml")
    assert engine.as_weight("Egg", 4, "pcs") == (4, "pcs")


def test_stored_dry_foods_in_ml_are_repaired_once():
    from app.fix_units import fix
    from app.models import Item

    with new_session() as db:
        db.add(Item(name="Test lentil", base_unit="ml", quantity=100, price_pkr=40, price_quantity=1000))
        db.flush()
        assert fix(db) == ["Test lentil"]
        item = db.query(Item).filter_by(name="Test lentil").one()
        assert (item.base_unit, item.quantity, item.price_quantity) == ("g", 80, 800)
        assert fix(db) == []
        db.rollback()


def test_app_start_converts_old_quantities():
    from app.models import Item

    with new_session() as db:
        db.add(Item(name="Old turmeric", base_unit="ml", quantity=10))
        db.commit()
    with TestClient(cms.app):
        pass
    with new_session() as db:
        item = db.query(Item).filter_by(name="Old turmeric").one()
        assert (item.base_unit, item.quantity) == ("g", 5)
        db.delete(item)
        db.commit()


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


def test_cost_questions_show_the_list():
    for text in ("Cost estimation", "how much will it cost?", "price?"):
        assert commands.parse_rules(text) == {"intent": "grocery_list"}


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

def test_voting_rules_and_roommate_access(auth, monkeypatch):
    from sqlalchemy import delete, inspect

    from app.core import voting
    from app.core.settings import load_settings, save_settings
    from app.db import ensure_tables, get_engine
    from app.models import MenuPlan, Recipe, Vote

    monkeypatch.setattr(voting, "VOTE_CLOSES", "24:00")  # open, whatever time the tests run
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

def test_a_typed_dish_joins_the_catalogue_only_if_it_wins(auth, monkeypatch):
    from sqlalchemy import delete

    from app.core import gemini, voting
    from app.core.settings import load_settings, save_settings
    from app.models import Item, MenuPlan, Recipe, Vote

    monkeypatch.setattr(gemini, "ask_json", lambda *a, **k: {
        "is_dish": True, "name": "Egg Fried Rice", "category": "Rice + vegetables",
        "ingredients": [{"item": "Basmati rice", "quantity": 600, "unit": "g"},
                        {"item": "Egg", "quantity": 4, "unit": "pcs"}]})
    monkeypatch.setattr(voting, "VOTE_CLOSES", "24:00")
    client = TestClient(cms.app)
    with new_session() as db:
        saved = load_settings(db)
        save_settings(db, saved.model_copy(update={"notification_time": "23:59", "excluded_ingredients": []}))
        db.execute(delete(Vote))
        db.execute(delete(MenuPlan))
        day = grocery.tomorrow(db)
        set_id = db.query(Recipe).filter_by(name="Aloo Gobi").one().id
        planning.generate(db, day, recipe_id=set_id)
        db.commit()

    def exists(model, name):
        with new_session() as db:
            return db.query(model).filter_by(name=name).first()

    member = {"name": "Bilal", "email": "bilal@test.local", "password": "roommate-pass"}
    client.post("/api/members", json=member, headers=auth)
    login = client.post("/api/auth/login", json={"email": member["email"], "password": member["password"]}).json()
    bilal = {"Authorization": f"Bearer {login['token']}"}

    client.put("/api/vote", json={"recipe_id": set_id}, headers=auth)
    page = client.put("/api/vote/custom", json={"name": "egg fried rice"}, headers=bilal).json()
    assert page["menu"]["dish"] == "Aloo Gobi"  # a tie: the set dish stays
    assert not exists(Recipe, "Egg Fried Rice").active and not exists(Item, "Egg")
    assert "Egg Fried Rice" not in [r["name"] for r in client.get("/api/recipes", headers=auth).json()]

    page = client.delete("/api/vote", headers=auth).json()  # one vote is not enough for a new dish
    assert page["menu"]["dish"] == "Aloo Gobi"
    page = client.put("/api/vote/custom", json={"name": "Egg  fried RICE"}, headers=auth).json()  # same words
    assert page["menu"]["dish"] == "Egg Fried Rice"
    assert exists(Recipe, "Egg Fried Rice").active and exists(Item, "Egg")

    client.delete("/api/vote", headers=bilal)  # and nobody wants it after all
    client.delete("/api/vote", headers=auth)
    assert exists(Recipe, "Egg Fried Rice") is None
    with new_session() as db:
        save_settings(db, saved)
        db.commit()

def test_any_typed_name_is_accepted_without_gemini(monkeypatch):
    from app.core import gemini, proposals
    from app.models import Proposal

    monkeypatch.setattr(gemini, "ask_json", lambda *a, **k: None)
    with new_session() as db:
        recipe = proposals.propose(db, "nani wala salan", "Bilal", grocery.tomorrow(db))
        assert recipe.name == "Nani Wala Salan" and db.get(Proposal, recipe.id).ingredients == []
        assert proposals.propose(db, "NANI WALA SALAN", "Ali", grocery.tomorrow(db)).id == recipe.id
        db.rollback()


def test_voting_is_open_from_midnight_to_four_pm(monkeypatch):
    from datetime import datetime

    from app.core import voting
    from app.core.settings import AppSettings

    for clock, closed in [("00:00", False), ("15:59", False), ("16:00", True), ("23:59", True)]:
        monkeypatch.setattr(voting, "local_now", lambda _, c=clock: datetime.fromisoformat(f"2027-01-01T{c}"))
        assert voting.is_closed(AppSettings()) is closed


def test_login_email_and_password_reset(auth, monkeypatch):
    from app.core import mailer
    sent = []
    monkeypatch.setattr(mailer, "_deliver", lambda sender, password, message: sent.append(message))
    web = TestClient(cms.app)
    assert web.post("/api/auth/forgot", json={"email": "x@test.local"}).status_code == 503  # not set up
    setup = {"sender": "mess@test.local", "app_password": "abcd efgh ijkl mnop", "app_url": "https://mess.test"}
    assert web.put("/api/integrations/email", json=setup).status_code == 401
    assert web.put("/api/integrations/email", headers=auth, json=setup).status_code == 200

    added = web.post("/api/members", headers=auth, json={"name": "Ali", "email": "ali@test.local"}).json()
    assert added["emailed"] and sent[-1]["To"] == "ali@test.local"
    assert "Sign in and vote" in sent[-1].get_body(("html",)).get_content()
    first = sent[-1].get_body(("plain",)).get_content().split("Password: ")[1].split()[0]
    login = lambda password: web.post("/api/auth/login", json={"email": "ali@test.local", "password": password})
    member = {"Authorization": f"Bearer {login(first).json()['token']}"}

    change = {"current_password": "wrong-password", "new_password": "chosen-by-ali"}
    assert web.put("/api/auth/password", headers=member, json=change).status_code == 403
    assert web.put("/api/auth/password", headers=member, json={**change, "current_password": first}).status_code == 200
    assert login("chosen-by-ali").status_code == 200

    count = len(sent)
    assert web.post("/api/auth/forgot", json={"email": "nobody@test.local"}).status_code == 200
    assert len(sent) == count
    assert web.post("/api/auth/forgot", json={"email": "ali@test.local"}).status_code == 200
    web.post("/api/auth/forgot", json={"email": "ali@test.local"})  # too soon: no second email
    assert len(sent) == count + 1
    token = sent[-1].get_body(("plain",)).get_content().split("https://mess.test/reset#")[1].split()[0]
    new = {"token": token, "password": "after-forgetting"}
    assert web.post("/api/auth/reset", json=new).status_code == 200
    assert web.post("/api/auth/reset", json=new).status_code == 400  # single use
    assert login("after-forgetting").status_code == 200 and login("chosen-by-ali").status_code == 401
    web.delete(f"/api/members/{added['id']}", headers=auth)
    web.delete("/api/integrations/email", headers=auth)
