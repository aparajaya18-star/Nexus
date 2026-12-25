from datetime import datetime, timedelta, timezone
from flask import g
from config import TIMEZONE
from database import execute
from utils import format_date, format_time

def serialize_task(row):
    return {
        "id": row[0],
        "intent": row[1],
        "title": row[2],
        "due_datetime": row[3] or "",
        "date": format_date(row[3]) or "",
        "time": format_time(row[3]) or "",
        "details": row[4] or "",
        "category": row[5] or "",
        "priority": row[6] or "",
        "completed": row[7]
    }


def tasks(intent, condition="1=1", args=(), order="completed, created_at DESC"):
    rows = execute(f"""
        SELECT id, intent, title, due_datetime, details, category, priority, completed
        FROM tasks WHERE owner=? AND intent=? AND {condition}
        ORDER BY {order}
    """, (g.owner, intent, *args))
    return [serialize_task(row) for row in rows.fetchall()]


def utc_stamp(dt):
    return dt.astimezone(timezone.utc).replace(tzinfo=None).isoformat(" ", timespec="seconds")


def get_todos():
    cutoff = utc_stamp(datetime.now(timezone.utc) - timedelta(days=7))
    return tasks("Todo", "created_at >= ?", (cutoff,))


def local_now():
    return datetime.now(TIMEZONE).replace(tzinfo=None, microsecond=0)


def event_cutoff():
    now = local_now()
    return now.isoformat(), now.date().isoformat()


def get_events():
    # Keep undated events visible so a parsing failure never hides a request.
    return tasks("Event", "(due_datetime IS NULL OR due_datetime >= ? OR due_datetime = ?)",
                 event_cutoff(), "completed, due_datetime IS NULL, due_datetime")


def get_goals():
    return tasks("Goal")


def get_overdue():
    cutoff = utc_stamp(datetime.now(timezone.utc) - timedelta(days=7))
    return tasks("Event", "completed=0 AND due_datetime < ? AND due_datetime <> ?", event_cutoff()) + tasks(
        "Todo", "completed=0 AND created_at < ?", (cutoff,)
    )


def get_dashboard_summary():
    today = local_now().date()
    start = datetime.combine(today, datetime.min.time(), tzinfo=TIMEZONE)
    events = [e for e in get_events() if not e["completed"] and e["due_datetime"]
              and datetime.fromisoformat(e["due_datetime"]).date() <= today + timedelta(days=1)]
    return {
        "today_tasks": execute(
            "SELECT COUNT(*) FROM tasks WHERE owner=? AND intent='Todo' AND completed=0",
            (g.owner,)
        ).fetchone()[0],
        "overdue_tasks": len(get_overdue()),
        "completed_tasks": execute("""
            SELECT COUNT(*) FROM tasks WHERE owner=? AND completed=1
            AND completed_at >= ? AND completed_at < ?
        """, (g.owner, utc_stamp(start), utc_stamp(start + timedelta(days=1)))).fetchone()[0],
        "events": events
    }

def delete_task(task_id):
    from werkzeug.exceptions import NotFound
    row = execute("""DELETE FROM tasks WHERE owner=? AND id=?
                     RETURNING intent,title,due_datetime""", (g.owner, task_id)).fetchone()
    if not row:
        raise NotFound("Task not found.")
    return dict(id=task_id, action="delete", intent=row[0], title=row[1], due_datetime=row[2])
