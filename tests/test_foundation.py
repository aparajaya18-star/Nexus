import json
import re
import os
import tempfile
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from werkzeug.security import generate_password_hash

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    GEMINI_API_KEY="test", NEXUS_ENV="development", APP_TIMEZONE="UTC",
    DATABASE_URL=os.getenv("NEXUS_TEST_DATABASE_URL", ""),
    DATABASE_PATH=tmp.name + "/data/nexus.db",
    NEXUS_USERS=json.dumps({u: generate_password_hash("test") for u in ("alice", "bob", "chris")}),
)
from app import app
from database import setup_db


def token(client, path="/"):
    response = client.get(path)
    return re.search(rb'name="csrf" value="([^"]+)"', response.data)[1].decode()


def login(name, password="test"):
    client = app.test_client()
    response = client.post("/login", data=dict(username=name, password=password, csrf=token(client, "/login")))
    assert response.status_code == 302
    client.environ_base["HTTP_X_CSRF_TOKEN"] = token(client)
    return client


class Foundation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.testing = True
        with app.app_context():
            setup_db()
            setup_db()
        cls.c = app.test_client()
        cls.a = login("alice")
        cls.b = login("bob")
        cls.chris = login("chris")

    def test_timed_todo_fallback(self):
        from ai import normalize_datetime
        task = normalize_datetime(dict(intent="Todo", due_datetime="2030-06-02T13:30:00+02:00"))
        self.assertEqual(task["intent"], "Event")
        self.assertEqual(task["due_datetime"], "2030-06-02T11:30:00")
        self.assertEqual(normalize_datetime(dict(intent="Todo", due_datetime="2030-06-02"))["intent"], "Event")

    def test_access(self):
        self.assertEqual(self.c.get("/health").status_code, 200)
        self.assertEqual(self.c.get("/task").status_code, 401)
        self.assertEqual(self.c.get("/history").status_code, 302)
        self.assertEqual(self.a.post("/chat", json={}).status_code, 400)

    @patch("task_service.local_now", return_value=datetime(2030, 6, 2, 12))
    @patch("ai.client")
    def test_routing(self, client, clock):
        rows = [
            ("Call", "Todo", "scheduled", "2030-06-02T14:00:00"),
            ("Homework", "Todo", "deadline", "2030-06-02T15:00:00"),
            ("Books", "Todo", "unspecified", None),
            ("Past", "Event", "scheduled", "2030-06-02T11:00:00"),
            ("Holiday", "Event", "unspecified", "2030-06-02"),
            ("Missing", "Event", "scheduled", "not a date"),
        ]
        client.models.generate_content.return_value.text = json.dumps({"tasks": [
            dict(title=t, intent=i, timing=k, due_datetime=d) for t, i, k, d in rows
        ]})
        response = self.a.post("/chat", json={"message": [{"content": "schedule"}]})
        self.assertIn("Date needed", response.json["response"])
        data = self.a.get("/task").json
        self.assertEqual([t["title"] for t in data["events"]], ["Holiday", "Call", "Homework", "Missing"])
        self.assertEqual(data["overdue"][0]["title"], "Past")
        self.assertEqual(data["todos"][0]["title"], "Books")
        calendar = dict(month=6, year=2030)
        day = self.a.post("/calendar", json=calendar).json["2"]
        self.assertIn(("Homework", "03:00 PM"), [(e["title"], e["time"]) for e in day])
        self.assertEqual(self.b.post("/calendar", json=calendar).json, {})
        self.assertEqual(self.b.get("/task").json["events"], [])
        self.assertNotIn(b"schedule", self.b.get("/history").data)
        update = dict(id=data["events"][1]["id"], completed=True)
        self.assertEqual(self.b.post("/update_task", json=update).status_code, 404)
        self.assertEqual(self.a.post("/update_task", json=update).status_code, 200)

    def test_budgets(self):
        for auth, amount in [(self.a, 75), (self.b, 80)]:
            auth.post("/budget", json=dict(amount=amount))
        expense = dict(description="Tea", category="Food", date=datetime.now(timezone.utc).date().isoformat(), amount=5)
        item = self.a.post("/budget/expense", json=expense).json["id"]
        self.b.delete(f"/budget/expense/{item}")
        data = self.a.get("/budget/data").json
        self.assertEqual((data["budget"], data["spent"]), (75, 5))
        self.assertEqual(self.b.get("/budget/data").json["expenses"], [])

    @patch("ai.client")
    def test_task_commands(self, client):
        import types
        def send(message, *items):
            client.models.generate_content.side_effect = [
                types.SimpleNamespace(text=json.dumps({"tasks": items})),
                types.SimpleNamespace(text="OK"),
            ]
            return self.chris.post("/chat", json={"message": [{"content": message}]})

        created = send("Buy paper", dict(intent="Todo", title="Buy paper"))
        task_id = created.json["classification"]["tasks"][0]["id"]
        self.assertEqual(send("Rename Buy paper to Buy pens").status_code, 200)
        moved = send("Move Buy pens to Jan 2 2099 at 5 pm",
                     dict(action="update", intent="Event", target="Buy pens", due_datetime="2099-01-02T17:00"))
        self.assertEqual(moved.status_code, 200)
        calendar = lambda: self.chris.post("/calendar", json=dict(month=1, year=2099)).json
        self.assertEqual(calendar()["2"][0]["title"], "Buy pens")
        self.assertEqual(send("Mark Buy pens as done").status_code, 200)
        self.assertEqual(calendar(), {})
        self.assertEqual(send(f"Reopen #{task_id}").status_code, 200)
        self.assertEqual(len(calendar()["2"]), 1)
        self.assertEqual(send("Move pens", dict(intent="Todo", action="update", target="pens",
                                                due_datetime="not a date")).status_code, 400)
        self.assertEqual(len(calendar()["2"]), 1)
        send("Buy pens", dict(intent="Todo", title="Buy pens"))
        self.assertEqual(send("Complete Buy pens").status_code, 409)
        self.assertEqual(send(f"Complete #{task_id}").status_code, 200)
        self.assertEqual(calendar(), {})

    def test_custom_category(self):
        expense = dict(description="Rice", category=" Groceries ", amount=5, date="2020-01-01")
        item = self.a.post("/budget/expense", json=expense).json["id"]
        self.a.delete(f"/budget/expense/{item}")
        self.assertIn("Groceries", self.a.get("/budget/data").json["saved_categories"])
        self.assertNotIn("Groceries", self.b.get("/budget/data").json["saved_categories"])
        self.assertIn(b"+ Custom category", self.b.get("/budget").data)

    @patch("chat.classify_message", side_effect=RuntimeError("offline"))
    def test_errors(self, classifier):
        for path, body in [("/budget", {}), ("/budget", {"amount":"NaN"}),
                           ("/budget/expense", {"amount":5}), ("/calendar", {"month":13}),
                           ("/update_task", {"completed":True})]:
            response = self.a.post(path, json=body)
            self.assertEqual(response.status_code, 400)
            self.assertIn("error", response.json)
        self.assertEqual(self.a.post("/chat",
                                     json={"message":[{"content":"Test"}]}).status_code, 503)

    @patch("chat.classify_message")
    @patch("chat.generate_response")
    def test_completion_and_edit_fragments(self, reply, classify):
        auth = self.chris
        def send(text):
            return auth.post("/chat", json={"message":[{"content":text}]})

        def todos():
            return {t["id"]: (t["title"], t["completed"])
                    for t in auth.get("/task").json["todos"]}

        classify.return_value = {"tasks":[dict(intent="Todo", title="Wash my hair")]}
        task_id = send("I need to wash my hair").json["classification"]["tasks"][0]["id"]
        classify.reset_mock()
        self.assertEqual(send("I washed my hair").status_code, 200)
        self.assertEqual(todos()[task_id], ("Wash my hair", 1))
        self.assertEqual(send("I washed my hair").status_code, 409)
        classify.assert_not_called()
        reply.assert_not_called()
        self.assertEqual(send("Reopen Wash my hair").status_code, 200)
        before = todos()
        classify.return_value = {"tasks":[
            dict(intent="Todo", action="create", title="Oil hair"),
            dict(intent="Todo", action="update", title="Oil and wash my hair", target="Wash my hair")
        ]}
        result = send("I need to oil and then wash my hair so change wash my hair")
        self.assertEqual(len(result.json["classification"]["tasks"]), 1)
        before[task_id] = ("Oil and wash my hair", 0)
        self.assertEqual(todos(), before)
        self.assertNotIn("Added", result.json["response"])
        classify.return_value = {"tasks":[dict(intent="Chat")]}
        reply.return_value = "I've marked that off your to-do list for you."
        self.assertIn("No tasks changed", send("All finished").json["response"])
        self.assertEqual(todos(), before)
        self.assertEqual(send("I oiled and washed my hair").status_code, 200)
        self.assertEqual(todos()[task_id], ("Oil and wash my hair", 1))

    def test_independent_addition_survives_edit(self):
        from chat import remove_edit_fragments
        items = [dict(intent="Todo", action="update", title="Oil and wash my hair"),
                 dict(intent="Todo", action="create", title="Buy shampoo")]
        self.assertEqual(remove_edit_fragments(items, "Change hair routine and buy shampoo"), items)

    def test_accounts(self):
        client = app.test_client()
        password = "dedicated test password1"
        form = dict(username="Reader_1", password=password, confirm=password)
        self.assertEqual(client.post("/register", data=form).status_code, 403)
        form["csrf"] = token(client, "/register")
        self.assertEqual(client.post("/register", data=form).status_code, 302)
        self.assertEqual(client.get("/task").json["todos"], [])
        self.assertEqual(client.post("/budget", json=dict(amount=20)).status_code, 403)
        other = login("reader_1", password)
        self.assertEqual(client.post("/password", data=dict(current=password, password=password+"!",
            confirm=password+"!", csrf=token(client))).status_code, 302)
        self.assertEqual(other.get("/task").status_code, 401)
        self.assertEqual(client.post("/logout", data=dict(csrf=token(client))).status_code, 302)
        self.assertEqual(client.get("/task").status_code, 401)
        self.assertEqual(client.post("/login", data=dict(username="reader_1", password=password,
            csrf=token(client, "/login"))).status_code, 401)
        self.assertEqual(login("reader_1", password+"!").get("/history").status_code, 200)

    @patch("chat.classify_message")
    def test_delete_and_history(self, classify):
        def chat(message):
            return self.chris.post("/chat", json={"message":[{"content":message}]})
        classify.return_value = {"tasks":[dict(intent="Event", title="Choir practice",
                                               due_datetime="2099-04-05T09:00:00")]}
        task_id = chat("Schedule practice").json["classification"]["tasks"][0]["id"]
        self.assertEqual(self.b.delete(f"/task/{task_id}").status_code, 404)
        self.assertEqual(chat("Rename Choir practice to Rehearsal").status_code, 200)
        self.assertEqual(chat("Complete Rehearsal").status_code, 200)
        self.assertEqual(chat("Reopen Rehearsal").status_code, 200)
        self.assertEqual(chat("Cancel Rehearsal").status_code, 200)
        self.assertEqual(self.chris.post("/calendar", json=dict(month=4,year=2099)).json, {})
        history = self.chris.get("/history").text
        for label in ("Added", "Updated", "Completed", "Reopened", "Deleted"):
            self.assertIn(label + " · Event", history)
        self.assertLess(history.index("Cancel Rehearsal"), history.index("Schedule practice"))
        self.assertIn("Choir practice", history)
        self.assertNotIn("Rehearsal", self.b.get("/history").text)
        classify.return_value = {"tasks":[dict(intent="Todo", title="Spare plan")]}
        tid = chat("Another plan").json["classification"]["tasks"][0]["id"]
        self.assertEqual(self.chris.delete(f"/task/{tid}").status_code, 200)
        self.assertIn("Deleted · Todo", self.chris.get("/history").text)

    def test_legacy_protection(self):
        if app.config["DATABASE_URL"]:
            self.assertNotEqual(app.test_cli_runner().invoke(args=["protect-local"],
                input="temporary-password\ntemporary-password\n").exit_code, 0)
            return
        runner = app.test_cli_runner()
        result = runner.invoke(args=["protect-local"], input="temporary-password\ntemporary-password\n")
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(login("local", "temporary-password").get("/").status_code, 200)

    def test_password_rules(self):
        from auth import valid_password
        for password in ("abcdefghij", "abcdefghi ", "short123!"):
            self.assertFalse(valid_password(password))
        for password in ("abcdefghi1", "abcdefghi!"):
            self.assertTrue(valid_password(password))
        client = app.test_client()
        result = client.post("/register", data=dict(username="invalidpw", password="abcdefghij",
                              confirm="abcdefghij", csrf=token(client, "/register")))
        self.assertEqual(result.status_code, 400)
        self.assertIn("number or symbol", result.text)

    def trial(self):
        client = app.test_client()
        result = client.post("/guest", data=dict(csrf=token(client, "/login")))
        self.assertEqual(result.status_code, 302)
        client.environ_base["HTTP_X_CSRF_TOKEN"] = token(client)
        return client

    @patch("chat.classify_message")
    def test_guest_limit_and_signup(self, classify):
        guest = self.trial()
        self.assertEqual(guest.post("/password").status_code, 403)
        def send():
            return guest.post("/chat", json={"message":[{"content":"Try a task"}]})
        classify.side_effect = RuntimeError("outage")
        self.assertEqual(send().status_code, 503)
        classify.side_effect = None
        for i in range(5):
            classify.return_value = {"tasks":[dict(intent="Todo", title=f"Trial task {i}")]}
            self.assertEqual(send().json["remaining"], 4-i)
        self.assertEqual(guest.post("/guest").status_code, 302)
        self.assertIn('data-count="0"', guest.get("/").text)
        self.assertEqual(send().status_code, 429)
        self.assertEqual(classify.call_count, 6)
        self.assertEqual(len(guest.get("/task").json["todos"]), 5)
        self.assertEqual(self.trial().get("/task").json["todos"], [])
        self.assertNotIn("Trial task", self.a.get("/history").text)
        password = "abcdefghi1"
        self.assertEqual(guest.post("/register", data=dict(username="trial_account",
            password=password, confirm=password)).status_code, 302)
        account = login("trial_account", password)
        self.assertEqual(len(account.get("/task").json["todos"]), 5)
        self.assertNotIn('id="guest-left"', account.get("/").text)

    def test_guest_expiry_and_login(self):
        from database import execute, connection
        guest = self.trial()
        guest.post("/budget", json={"amount":12345})
        self.assertEqual(guest.post("/login", data=dict(username="bob", password="test")).status_code, 302)
        self.assertNotEqual(guest.get("/budget/data").json["budget"], 12345)
        expired = self.trial()
        with expired.session_transaction() as state:
            key = state["guest"]
        with app.app_context():
            execute("UPDATE guest_sessions SET expires=0 WHERE token=?", (key,))
            connection().commit()
        self.assertEqual(expired.get("/task").status_code, 401)

    def test_quota_limits(self):
        from flask import g
        from quotas import reserve_call
        from werkzeug.exceptions import TooManyRequests
        with app.test_request_context("/chat"), patch("quotas.time", return_value=2000000100), \
                patch.dict(app.config, GEMINI_USER_DAILY=1, GEMINI_RPM=2, GEMINI_DAILY=3,
                           GEMINI_NETWORK_DAILY=3, GEMINI_GUEST_DAILY=1):
            g.owner, g.is_guest = "first", False
            reserve_call()
            with self.assertRaisesRegex(TooManyRequests, "account"):
                reserve_call()
            g.owner = "second"
            reserve_call()
            g.owner = "third"
            with self.assertRaisesRegex(TooManyRequests, "App AI"):
                reserve_call()
            with patch("quotas.time", return_value=2000000160):
                reserve_call()
                with self.assertRaisesRegex(TooManyRequests, "Daily app"):
                    reserve_call()
            with patch("quotas.time", return_value=2000086500):
                g.is_guest = True
                reserve_call()
                g.owner = "new-trial"
                with self.assertRaisesRegex(TooManyRequests, "Guest AI"):
                    reserve_call()

    @patch("ai.client")
    def test_quota_error_is_visible(self, client):
        from types import SimpleNamespace
        with patch("quotas.time", return_value=1900000000), patch.dict(app.config, GEMINI_USER_DAILY=1):
            client.models.generate_content.return_value = SimpleNamespace(text='{"tasks":[]}')
            response = self.a.post("/chat", json={"message":[{"content":"Hello there"}]})
            self.assertEqual(response.status_code, 429)
            self.assertGreater(int(response.headers["Retry-After"]), 0)
            self.assertEqual(client.models.generate_content.call_count, 1)

    @patch("ai.client")
    def test_guest_failures_and_cookie_reset(self, client):
        from types import SimpleNamespace
        guest = self.trial()
        body = {"message":[{"content":"Make a note"}]}
        with patch("quotas.time", return_value=1800000000), patch.dict(app.config, GEMINI_GUEST_DAILY=2):
            client.models.generate_content.side_effect = RuntimeError("offline")
            self.assertEqual(guest.post("/chat", json=body).status_code, 503)
            client.models.generate_content.side_effect = None
            client.models.generate_content.return_value = SimpleNamespace(
                text='{"tasks":[{"intent":"Todo","title":"Test"}]}')
            self.assertEqual(guest.post("/chat", json=body).json["remaining"], 4)
            other = self.trial()
            self.assertIn('data-count="4"', other.get("/").text)
            self.assertEqual(other.post("/chat", json=body).status_code, 429)
            self.assertEqual(client.models.generate_content.call_count, 2)

    def test_quota_race(self):
        from concurrent.futures import ThreadPoolExecutor
        from flask import g
        from quotas import reserve_call
        from werkzeug.exceptions import TooManyRequests

        def call(_):
            with app.test_request_context("/chat"):
                g.owner, g.is_guest = "concurrent", False
                try:
                    reserve_call()
                    return True
                except TooManyRequests:
                    return False

        with patch("quotas.time", return_value=2100000000), patch.dict(app.config, GEMINI_USER_DAILY=2), \
                ThreadPoolExecutor(max_workers=5) as pool:
            self.assertEqual(sum(pool.map(call, range(8))), 2)
