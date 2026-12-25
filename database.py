"""One connection per request. SQL uses positional ? parameters."""
import sqlite3
from pathlib import Path

from flask import current_app, g


def connection():
    if "db" not in g:
        url = current_app.config["DATABASE_URL"]
        if url:
            import psycopg
            g.db = psycopg.connect(url, connect_timeout=5, options="-c timezone=UTC")
        else:
            path = Path(current_app.config["DATABASE_PATH"])
            path.parent.mkdir(parents=True, exist_ok=True)
            g.db = sqlite3.connect(path, timeout=10)
            g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def execute(sql, args=()):
    if current_app.config["DATABASE_URL"]:
        sql = sql.replace("?", "%s")
    return connection().execute(sql, args)


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()  # Rolls back any unfinished transaction.


def setup_db():
    postgres = bool(current_app.config["DATABASE_URL"])
    pk = "SERIAL PRIMARY KEY" if postgres else "INTEGER PRIMARY KEY AUTOINCREMENT"
    migrate_budget = False
    if not postgres:
        execute("BEGIN IMMEDIATE")
        # Upgrade existing single-user files atomically, keeping legacy rows local.
        for table in ("history", "tasks", "expenses", "budgets"):
            columns = [row[1] for row in execute(f"PRAGMA table_info({table})")]
            if columns and "owner" not in columns:
                if table == "budgets":
                    migrate_budget = True
                    execute("ALTER TABLE budgets RENAME TO legacy_budgets")
                else:
                    execute(f"ALTER TABLE {table} ADD COLUMN owner TEXT NOT NULL DEFAULT 'local'")

    execute(f"""CREATE TABLE IF NOT EXISTS history (
        id {pk}, owner TEXT NOT NULL, user_input TEXT NOT NULL, response TEXT NOT NULL,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    execute(f"""CREATE TABLE IF NOT EXISTS tasks (
        id {pk}, owner TEXT NOT NULL, history_id INTEGER NOT NULL REFERENCES history(id),
        intent TEXT NOT NULL, title TEXT, details TEXT, due_datetime TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, updated_at TIMESTAMP,
        completed_at TIMESTAMP, completed INTEGER DEFAULT 0,
        priority TEXT, category TEXT, status TEXT)""")
    execute(f"""CREATE TABLE IF NOT EXISTS budgets (
        id {pk}, owner TEXT NOT NULL, month INTEGER NOT NULL, year INTEGER NOT NULL,
        amount DOUBLE PRECISION NOT NULL, UNIQUE(owner, month, year))""")
    execute(f"""CREATE TABLE IF NOT EXISTS expenses (
        id {pk}, owner TEXT NOT NULL, description TEXT NOT NULL,
        amount DOUBLE PRECISION NOT NULL, category TEXT NOT NULL,
        expense_date TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    execute("""CREATE TABLE IF NOT EXISTS expense_categories (
        owner TEXT NOT NULL, name TEXT NOT NULL, PRIMARY KEY(owner, name))""")
    execute("""CREATE TABLE IF NOT EXISTS accounts (
        owner TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL)""")
    for username, password_hash in current_app.config["USERS"].items():
        execute("""INSERT INTO accounts (owner,username,password_hash) VALUES (?,?,?)
                   ON CONFLICT(owner) DO NOTHING""", (username, username.lower(), password_hash))
    execute("""CREATE TABLE IF NOT EXISTS usage_windows (
        scope TEXT NOT NULL, expires BIGINT NOT NULL, used INTEGER NOT NULL,
        PRIMARY KEY(scope,expires))""")
    execute("CREATE INDEX IF NOT EXISTS usage_expiry ON usage_windows(expires)")
    execute("""CREATE TABLE IF NOT EXISTS guest_sessions (
        token TEXT PRIMARY KEY, owner TEXT UNIQUE NOT NULL, expires BIGINT NOT NULL,
        remaining INTEGER NOT NULL CHECK(remaining >= 0))""")
    execute("""CREATE TABLE IF NOT EXISTS login_sessions (
        token TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(owner), expires BIGINT NOT NULL)""")
    execute("""CREATE TABLE IF NOT EXISTS auth_attempts (
        address TEXT NOT NULL, attempted BIGINT NOT NULL)""")
    execute(f"""CREATE TABLE IF NOT EXISTS task_activity (
        id {pk}, owner TEXT NOT NULL, history_id INTEGER NOT NULL REFERENCES history(id),
        task_id INTEGER NOT NULL, action TEXT NOT NULL, intent TEXT NOT NULL, title TEXT,
        due_datetime TEXT, UNIQUE(history_id,task_id,action))""")
    execute("""INSERT INTO task_activity (owner,history_id,task_id,action,intent,title,due_datetime)
               SELECT owner,history_id,id,'create',intent,title,due_datetime FROM tasks
               WHERE intent IN ('Todo','Event','Goal') ON CONFLICT DO NOTHING""")
    if migrate_budget:
        execute("""INSERT INTO budgets (id, owner, month, year, amount)
                   SELECT id, 'local', month, year, amount FROM legacy_budgets""")
        execute("DROP TABLE legacy_budgets")
    connection().commit()
