"""Account registration and revocable, cookie-backed sessions."""
import click
import re
import secrets
import time
from datetime import timedelta

from flask import Blueprint, abort, current_app, g, jsonify, redirect, render_template, request, session
from flask.cli import with_appcontext
from werkzeug.security import check_password_hash, generate_password_hash

from database import connection, execute
from quotas import guest_remaining, count_guest_reply, network_key

auth = Blueprint("auth", __name__)
LIFETIME = timedelta(days=7)
PUBLIC = {"auth.guest", "auth.login", "auth.register", "static", "health"}
PAGES = {"home", "history_page", "analytics_page", "settings_page", "budget_page"}
DUMMY_HASH = generate_password_hash(secrets.token_hex())


GUEST_LIMIT = 5
GUEST_SECONDS = 24 * 60 * 60
PASSWORD_HINT = "Use 10–256 characters including a number or symbol."


def valid_password(value):
    return 10 <= len(value) <= 256 and any(
        c.isdigit() or (not c.isalnum() and not c.isspace()) for c in value
    )


def purge_guests(now):
    for table in ("task_activity", "tasks", "history", "budgets", "expenses", "expense_categories"):
        execute(f"DELETE FROM {table} WHERE owner IN (SELECT owner FROM guest_sessions WHERE expires<=?)", (now,))
    execute("DELETE FROM guest_sessions WHERE expires<=?", (now,))


def active_guest():
    if session.get("guest"):
        return execute("SELECT owner,remaining FROM guest_sessions WHERE token=? AND expires>?",
                       (session["guest"], int(time.time()))).fetchone()


@auth.post("/guest")
def guest():
    if session.get("sid") or active_guest():
        return redirect("/")
    now = int(time.time())
    purge_guests(now)
    token = secrets.token_urlsafe(32)
    execute("INSERT INTO guest_sessions (token,owner,expires,remaining) VALUES (?,?,?,?)",
            (token, "guest_" + secrets.token_hex(16), now + GUEST_SECONDS, GUEST_LIMIT))
    connection().commit()
    session.clear()
    session.permanent = True
    session["guest"] = token
    return redirect("/")


def consume_guest_chat():
    if not g.is_guest:
        return None
    row = execute("""UPDATE guest_sessions SET remaining=remaining-1
                     WHERE owner=? AND remaining>0 AND expires>? RETURNING remaining""",
                  (g.owner, int(time.time()))).fetchone()
    if not row:
        abort(429, description="Guest limit reached. Sign in to continue.")
    return min(row[0], count_guest_reply(GUEST_LIMIT))


def csrf_token():
    return session.setdefault("csrf", secrets.token_urlsafe(32))


@auth.app_context_processor
def template_vars():
    return {"csrf_token": csrf_token, "password_hint": PASSWORD_HINT, "guest_limit": GUEST_LIMIT}


@auth.before_app_request
def check_access():
    g.is_guest = False
    trial = active_guest() if request.endpoint not in ("static", "health") else None
    if trial:
        g.is_guest = True
        g.owner, g.remaining = trial
        g.remaining = min(g.remaining, guest_remaining(GUEST_LIMIT))
        g.username = "Guest"
        if request.endpoint == "auth.change_password":
            abort(403, description="Sign in to change a password.")
        if request.endpoint == "settings_page":
            return redirect("/login")
    elif request.endpoint not in PUBLIC:
        account = execute("""SELECT a.owner, a.username FROM accounts a
            JOIN login_sessions s ON a.owner=s.owner WHERE s.token=? AND s.expires>?""",
            (session.get("sid", ""), int(time.time()))).fetchone() if session.get("sid") else None
        if not account:
            session.pop("sid", None)
            if request.endpoint in PAGES:
                return redirect("/login")
            return jsonify(error="Sign in to continue."), 401
        g.owner, g.username = account
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        token = request.headers.get("X-CSRF-Token") or request.form.get("csrf", "")
        if not token or not secrets.compare_digest(token.encode(), session.get("csrf", "").encode()):
            abort(403, description="Your session changed. Reload the page and try again.")


@auth.after_app_request
def headers(response):
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


def start_session(owner):
    now = int(time.time())
    execute("DELETE FROM login_sessions WHERE expires<=? OR token=?", (now, session.get("sid", "")))
    sid = secrets.token_urlsafe(32)
    execute("INSERT INTO login_sessions (token,owner,expires) VALUES (?,?,?)",
            (sid, owner, now + int(LIFETIME.total_seconds())))
    connection().commit()
    session.clear()
    session.permanent = True
    session["sid"] = sid
    return redirect("/")


def credentials(registering):
    def form(error=None, code=200):
        return render_template("auth.html", register=registering, error=error), code

    if request.method == "GET":
        return form()
    name = request.form.get("username", "").strip().lower()
    password = request.form.get("password", "")
    now = int(time.time())
    execute("DELETE FROM auth_attempts WHERE attempted<=?", (now - 300,))
    address = network_key()
    count = execute("SELECT COUNT(*) FROM auth_attempts WHERE address=?", (address,)).fetchone()[0]
    if count >= 20:
        return form("Too many attempts. Please wait five minutes.", 429)
    execute("INSERT INTO auth_attempts (address,attempted) VALUES (?,?)", (address, now))
    connection().commit()
    if registering:
        if not re.fullmatch(r"[a-z0-9_]{3,32}", name) or name == "local":
            return form("Use 3–32 letters, numbers or underscores. The name local is reserved.", 400)
        if not valid_password(password):
            return form(PASSWORD_HINT, 400)
        if password != request.form.get("confirm"):
            return form("Passwords don’t match.", 400)
        owner = secrets.token_hex(16)
        if g.is_guest:
            # Claim only this live trial. A failed registration rolls back this deletion.
            claimed = execute("DELETE FROM guest_sessions WHERE token=? AND expires>? RETURNING owner",
                              (session["guest"], now)).fetchone()
            if not claimed:
                return form("Guest session expired. Reload and try again.", 409)
            owner = claimed[0]
        result = execute("""INSERT INTO accounts (owner,username,password_hash) VALUES (?,?,?)
                            ON CONFLICT DO NOTHING""", (owner, name, generate_password_hash(password)))
        if not result.rowcount:
            return form("That username is unavailable.", 409)
    else:
        row = execute("SELECT owner,password_hash FROM accounts WHERE username=?", (name,)).fetchone()
        if not check_password_hash(row[1] if row else DUMMY_HASH, password) or not row:
            return form("Incorrect username or password.", 401)
        owner = row[0]
        if g.is_guest:
            execute("UPDATE guest_sessions SET expires=0 WHERE token=?", (session["guest"],))
            purge_guests(now)
    return start_session(owner)


@auth.route("/register", methods=["GET", "POST"])
def register():
    return credentials(True)


@auth.route("/login", methods=["GET", "POST"])
def login():
    return credentials(False)


@auth.post("/logout")
def logout():
    if g.is_guest:
        return redirect("/login")
    execute("DELETE FROM login_sessions WHERE token=?", (session["sid"],))
    connection().commit()
    session.clear()
    return redirect("/login")


@auth.post("/password")
def change_password():
    password = request.form.get("password", "")
    old = execute("SELECT password_hash FROM accounts WHERE owner=?", (g.owner,)).fetchone()[0]
    if not check_password_hash(old, request.form.get("current", "")):
        return render_template("settings.html", error="Incorrect current password."), 400
    if not valid_password(password) or password != request.form.get("confirm"):
        return render_template("settings.html", error="Passwords must match. " + PASSWORD_HINT), 400
    execute("UPDATE accounts SET password_hash=? WHERE owner=?", (generate_password_hash(password), g.owner))
    execute("DELETE FROM login_sessions WHERE owner=?", (g.owner,))
    return start_session(g.owner)

@click.command("protect-local")
@click.password_option(confirmation_prompt=True)
@with_appcontext
def protect_local(password):
    """Give the legacy single-user SQLite workspace its own login."""
    if current_app.config["DATABASE_URL"] or current_app.config["MODE"] != "development":
        raise click.ClickException("Only available for local SQLite development.")
    if not valid_password(password):
        raise click.ClickException(PASSWORD_HINT)
    row = execute("""INSERT INTO accounts (owner,username,password_hash)
                     VALUES ('local','local',?) ON CONFLICT DO NOTHING""",
                  (generate_password_hash(password),))
    if not row.rowcount:
        raise click.ClickException("The local account already exists.")
    connection().commit()
    click.echo("Sign in as local to access the previous workspace.")
