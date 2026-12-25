import math
from datetime import date
import markdown
from werkzeug.exceptions import HTTPException, BadRequest
from werkzeug.middleware.proxy_fix import ProxyFix
from auth import auth, LIFETIME, protect_local, consume_guest_chat
from flask import g
from flask import Flask, request, render_template, jsonify

# Import functions from different files
import config
from database import setup_db, execute, close_db
from task_service import delete_task, get_todos, get_events, get_goals, get_overdue, get_dashboard_summary
from history_service import load_history, save_history, safe_html
from calendar_service import get_calendar_events
from chat import get_chat_response
from budget_service import (
    DEFAULT_CATEGORIES, get_budget_summary,
    set_monthly_budget,
    add_expense,
    delete_expense
)


app = Flask(__name__)
app.config.from_object(config)
if config.TRUSTED_PROXY_HOPS:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=config.TRUSTED_PROXY_HOPS, x_proto=0)
app.permanent_session_lifetime = LIFETIME
app.register_blueprint(auth)
app.teardown_appcontext(close_db)
app.cli.command("init-db")(setup_db)
app.cli.add_command(protect_local)

if not config.DATABASE_URL:
    with app.app_context():
        setup_db()


@app.get("/health")
def health():
    try:
        execute("SELECT owner FROM tasks LIMIT 0")
        execute("SELECT username FROM accounts LIMIT 0")
        execute("SELECT action FROM task_activity LIMIT 0")
        execute("SELECT used FROM usage_windows LIMIT 0")
    except Exception:
        return jsonify(status="unavailable"), 503
    return jsonify(status="ok")


@app.errorhandler(HTTPException)
def http_error(error):
    response = jsonify(error=error.description)
    if error.code == 429 and getattr(error, "retry_after", None):
        response.headers["Retry-After"] = str(error.retry_after)
    return response, error.code


@app.errorhandler(500)
def server_error(error):
    return jsonify(error="Something went wrong. Refresh to check your changes."), 500


def payload():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise BadRequest("Expected a JSON object.")
    return data


def amount_from(data):
    value = data.get("amount")
    try:
        amount = float(value)
    except (TypeError, ValueError, OverflowError):
        raise BadRequest("Enter a numeric amount.")
    if isinstance(value, bool) or not math.isfinite(amount) or not 0 < amount <= 1e12:
        raise BadRequest("Enter a positive amount up to 1 trillion.")
    return amount


# Home route to render the main page with tasks
@app.route('/')
def home():
    return render_template('index.html')  

# Chat route to handle user input and generate responses
@app.route("/chat", methods=["POST"])
def chat():
    data = payload()
    try:
        user_input = data["message"][0]["content"]
    except (KeyError, IndexError, TypeError):
        user_input = None
    if not isinstance(user_input, str) or not user_input.strip():
        return jsonify(response="Please enter a message."), 400

    if len(user_input) > 4000:
        raise BadRequest("Please shorten your message to 4,000 characters.")
    if g.is_guest and not g.remaining:
        return jsonify(error="Guest limit reached. Sign in to continue.", remaining=0), 429
    response_text, classified_tasks = get_chat_response(user_input)
    remaining = consume_guest_chat()
    html_output = safe_html(markdown.markdown(response_text))
    save_history(user_input, html_output, classified_tasks)
    return jsonify(response=html_output, classification=classified_tasks, remaining=remaining)


# Route to handle tasks
@app.route("/task", methods=["GET"])
def handle_task():
    return jsonify({
        "todos": get_todos(),
        "events": get_events(),
        "goals": get_goals(),
        "overdue": get_overdue(),
        "summary": get_dashboard_summary()
    }
    )
    
@app.route("/update_task", methods=["POST"])
def update_task():
    data = payload()
    if type(data.get("id")) is not int or not 0 < data["id"] <= 2147483647:
        raise BadRequest("Invalid task ID.")
    completed = data.get("completed")
    if type(completed) is not bool:
        return jsonify(error="Expected a boolean"), 400
    result = execute("""
        UPDATE tasks SET completed = ?,
        completed_at = CASE WHEN ? = 1 THEN CURRENT_TIMESTAMP ELSE NULL END
        WHERE id = ? AND owner = ? RETURNING title
    """, (int(completed), int(completed), data["id"], g.owner))
    row = result.fetchone()
    if not row:
        return jsonify(error="Task not found"), 404
    action = "complete" if completed else "reopen"
    save_history("Dashboard · " + (row[0] or "Task"), "Completed." if completed else "Reopened.",
                 {"tasks": [dict(action=action, id=data["id"])]})
    return jsonify(success=True)


@app.delete("/task/<int:task_id>")
def remove_task(task_id):
    task = delete_task(task_id)
    save_history("Dashboard · Delete " + (task["title"] or "task"), "Deleted.", {"tasks":[task]})
    return jsonify(success=True)


# Route to send events to Calendar
@app.route("/calendar", methods=["POST"])
def calendar():

    data = payload()
    if (type(data.get("month")) is not int or not 1 <= data["month"] <= 12
            or type(data.get("year")) is not int or not 1 <= data["year"] <= 9999):
        raise BadRequest("Invalid calendar month or year.")

    return jsonify(
        get_calendar_events(
            data["month"],
            data["year"]
        )
    )

# Route to render the history page with statistics
@app.route('/history')
def history_page():

    stats = {"conversations": execute(
        "SELECT COUNT(*) FROM history WHERE owner=?", (g.owner,)
    ).fetchone()[0]}
    for intent in ("Todo", "Event", "Goal"):
        stats[intent.lower() + "s"] = execute(
            "SELECT COUNT(*) FROM tasks WHERE owner=? AND intent=?", (g.owner, intent)
        ).fetchone()[0]

    history = load_history()

    return render_template('history.html', history=history, stats=stats)

@app.route('/analytics')
def analytics_page():
    return render_template('analytics.html')

@app.route('/settings')
def settings_page():
    return render_template('settings.html')

# -------- Budget API --------

@app.route("/budget/data", methods=["GET"])
def budget_data():
    return jsonify(get_budget_summary())


@app.route("/budget", methods=["POST"])
def update_budget():
    data = payload()

    amount = amount_from(data)
    set_monthly_budget(amount)

    return jsonify(success=True)


@app.route("/budget/expense", methods=["POST"])
def create_expense():
    data = payload()

    amount = amount_from(data)
    if not all(isinstance(data.get(k), str) for k in ("description", "category", "date")):
        raise BadRequest("Enter a description, category and date.")
    description = data["description"].strip()
    category = " ".join(data["category"].split())
    if not 1 <= len(description) <= 250 or not 1 <= len(category) <= 40:
        raise BadRequest("Use 1–250 characters for the description and 1–40 for the category.")
    try:
        expense_date = date.fromisoformat(data["date"]).isoformat()
    except ValueError:
        raise BadRequest("Choose a valid expense date.")

    expense_id = add_expense(
        description,
        amount,
        category,
        expense_date
    )

    return jsonify({
        "success": True,
        "id": expense_id
    })


@app.route("/budget/expense/<int:expense_id>", methods=["DELETE"])
def remove_expense(expense_id):
    delete_expense(expense_id)

    return jsonify(success=True)

@app.route('/budget')
def budget_page():
    return render_template('budget.html', categories=DEFAULT_CATEGORIES)

if __name__ == '__main__':
    app.run()
#----APP----