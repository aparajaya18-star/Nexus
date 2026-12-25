from html import escape
from html.parser import HTMLParser

from flask import g
from database import execute, connection
from utils import format_date, format_time


class MessageHTML(HTMLParser):
    """Keep Markdown layout without active HTML, attributes or external content."""
    allowed = {"p", "br", "strong", "em", "ul", "ol", "li", "pre", "code", "blockquote", "h1", "h2", "h3"}

    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.allowed:
            self.parts.append(f"<{tag}>")

    def handle_endtag(self, tag):
        if tag in self.allowed:
            self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        self.parts.append(escape(data))


def safe_html(value):
    parser = MessageHTML()
    parser.feed(value)
    parser.close()
    return "".join(parser.parts)


def load_history(limit=None):
    query = """SELECT id,user_input,response FROM history WHERE owner=?
               ORDER BY timestamp DESC, id DESC"""
    rows = execute(query + (" LIMIT ?" if limit else ""), (g.owner, limit) if limit else (g.owner,))
    history = {i: dict(user_input=message, response=safe_html(reply), tasks=[])
               for i, message, reply in rows.fetchall()}
    if history and limit is None:
        for hid, action, intent, title, due in execute("""
                SELECT history_id, action, intent, title, due_datetime
                FROM task_activity WHERE owner=? ORDER BY id""", (g.owner,)).fetchall():
            if hid in history:
                history[hid]["tasks"].append(dict(
                    action=action, intent=intent, title=title, date=format_date(due), time=format_time(due)
                ))
    return list(history.values())


def save_history(user_input, html_output, classified_tasks):
    history_id = execute(
        "INSERT INTO history (owner, user_input, response) VALUES (?, ?, ?) RETURNING id",
        (g.owner, user_input, html_output)
    ).fetchone()[0]
    for task in classified_tasks["tasks"]:
        action = task.get("action", "create")
        if action == "create":
            if task["intent"] == "Chat":
                continue
            task["id"] = execute("""
                INSERT INTO tasks (owner, history_id, intent, title, due_datetime, priority, category, details)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?) RETURNING id
            """, (g.owner, history_id, task["intent"], task.get("title"),
                  task.get("due_datetime"), task.get("priority"), task.get("category"),
                  task.get("details"))).fetchone()[0]
        if action == "delete":
            snapshot = (task["intent"], task["title"], task["due_datetime"])
        else:
            snapshot = execute("SELECT intent,title,due_datetime FROM tasks WHERE owner=? AND id=?",
                               (g.owner, task["id"])).fetchone()
        execute("""INSERT INTO task_activity (owner,history_id,task_id,action,intent,title,due_datetime)
                   VALUES (?,?,?,?,?,?,?) ON CONFLICT DO NOTHING""",
                (g.owner, history_id, task["id"], action, *snapshot))
    connection().commit()
