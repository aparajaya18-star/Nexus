from datetime import datetime
from flask import g
from config import TIMEZONE
from database import execute, connection

DEFAULT_BUDGET = 10000
DEFAULT_CATEGORIES = ("Food", "Transport", "Education", "Bills", "Other")


def saved_categories():
    return [row[0] for row in execute("""
        SELECT name FROM expense_categories WHERE owner=?
        UNION SELECT category FROM expenses WHERE owner=? ORDER BY 1
    """, (g.owner, g.owner)).fetchall()]


def get_monthly_budget():
    now = datetime.now(TIMEZONE)
    result = execute(
        "SELECT amount FROM budgets WHERE owner=? AND month=? AND year=?",
        (g.owner, now.month, now.year)
    ).fetchone()
    return result[0] if result else DEFAULT_BUDGET


def set_monthly_budget(amount):
    now = datetime.now(TIMEZONE)

    execute(
        """
        INSERT INTO BUDGETS (owner, month, year, amount)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(owner, month, year)
        DO UPDATE SET amount=excluded.amount
        """,
        (g.owner, now.month, now.year, amount)
    )

    connection().commit()


def add_expense(description, amount, category, expense_date):
    known = (*DEFAULT_CATEGORIES, *saved_categories())
    category = next((name for name in known if name.casefold() == category.casefold()), category)
    execute("""INSERT INTO expense_categories (owner, name) VALUES (?, ?)
               ON CONFLICT(owner, name) DO NOTHING""", (g.owner, category))
    expense_id = execute(
        """
        INSERT INTO EXPENSES
        (owner, description, amount, category, expense_date)
        VALUES (?, ?, ?, ?, ?) RETURNING id
        """,
        (g.owner, description, amount, category, expense_date)
    ).fetchone()[0]

    connection().commit()

    return expense_id


def delete_expense(expense_id):
    execute(
        "DELETE FROM EXPENSES WHERE id=? AND owner=?",
        (expense_id, g.owner)
    )

    connection().commit()


def get_budget_summary():
    now = datetime.now(TIMEZONE)

    budget = get_monthly_budget()

    rows = execute(
        """
        SELECT id, description, amount, category, expense_date
        FROM EXPENSES
        WHERE owner=? AND expense_date LIKE ?
        ORDER BY expense_date DESC, id DESC
        """,
        (g.owner, now.strftime("%Y-%m-") + "%")
    ).fetchall()

    expenses = [
        {
            "id": row[0],
            "description": row[1],
            "amount": row[2],
            "category": row[3],
            "date": row[4]
        }
        for row in rows
    ]

    spent = sum(expense["amount"] for expense in expenses)
    remaining = budget - spent

    percentage = (
        round((spent / budget) * 100)
        if budget > 0
        else 0
    )

    # Category totals
    category_totals = {}

    for expense in expenses:
        category = expense["category"]

        category_totals[category] = (
            category_totals.get(category, 0)
            + expense["amount"]
        )

    categories = [
        {
            "category": category,
            "amount": amount
        }
        for category, amount
        in sorted(
            category_totals.items(),
            key=lambda item: item[1],
            reverse=True
        )
    ]

    if categories:
        top_category = categories[0]["category"]
        top_category_amount = categories[0]["amount"]
    else:
        top_category = None
        top_category_amount = 0

    current_day = now.day

    days_in_month = (
        datetime(
            now.year + (now.month == 12),
            1 if now.month == 12 else now.month + 1,
            1
        ) - datetime(
            now.year,
            now.month,
            1
        )
    ).days

    daily_average = (
        spent / current_day
        if current_day > 0
        else 0
    )

    projected_spending = daily_average * days_in_month

    remaining_days = max(
        days_in_month - current_day,
        1
    )

    daily_budget_left = (
        remaining / remaining_days
        if remaining > 0
        else 0
    )

    return {
        "budget": budget,
        "spent": spent,
        "remaining": remaining,
        "percentage": percentage,
        "month": now.month,
        "year": now.year,
        "month_name": now.strftime("%B %Y"),
        "top_category": top_category,
        "top_category_amount": top_category_amount,
        "daily_average": daily_average,
        "projected_spending": projected_spending,
        "daily_budget_left": daily_budget_left,
        "categories": categories,
        "saved_categories": saved_categories(),
        "expenses": expenses
    }