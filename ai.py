# Manage all connections with the ai api
from config import CLASSIFIER_SYSTEM_PROMPT, RESPONSE_SCHEMA, CHATBOT_SYSTEM_PROMPT, client, model
from datetime import datetime
from config import TIMEZONE
import re
import dateparser
import json
from google.genai.errors import APIError
from werkzeug.exceptions import TooManyRequests
from quotas import reserve_call


def gemini_call(**kwargs):
    reserve_call()
    try:
        return client.models.generate_content(**kwargs)
    except APIError as exc:
        if exc.code == 429:
            raise TooManyRequests("Gemini is at its limit. Please retry later.", retry_after=60) from exc
        raise


# Function to classify tasks
def classify_message(user_input, current_tasks=()):
    now = datetime.now(TIMEZONE)
    current_tasks = [dict(t, title=t["title"][:120]) for t in current_tasks]
    response = gemini_call(
        model=model,
        contents=json.dumps({"current_tasks": current_tasks, "user_message": user_input}),
        config={
            "system_instruction": CLASSIFIER_SYSTEM_PROMPT + f"\nLocal time: {now.isoformat()} ({TIMEZONE})",
            "response_mime_type": "application/json",
            "max_output_tokens": 2048,
            "response_json_schema": RESPONSE_SCHEMA
        }
    )

    classification = json.loads(response.text)

    if not isinstance(classification.get("tasks"), list):
        raise ValueError("Missing task list")
    for task in classification["tasks"]:
        if task.get("intent") not in ("Todo", "Event", "Goal", "Chat") or task.get("action", "create") not in ("create", "update", "complete", "reopen"):
            raise ValueError("Invalid classification")
        if any(v is not None and not isinstance(v, str) for v in task.values()):
            raise ValueError("Invalid task field")
        normalize_datetime(task, now)

    return classification


def normalize_datetime(task, now=None):
    now = now or datetime.now(TIMEZONE)
    raw = task.get("due_datetime")
    timing = task.pop("timing", "unspecified")
    if task["intent"] in ("Todo", "Event"):
        if raw or timing in ("scheduled", "deadline"):
            task["intent"] = "Event"
    if not raw:
        task["due_datetime"] = None
        return task

    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        parsed = dateparser.parse(raw, settings={
            "RELATIVE_BASE": now.replace(tzinfo=None),
            "PREFER_DATES_FROM": "future",
        })
    if parsed and parsed.tzinfo:
        parsed = parsed.astimezone(TIMEZONE).replace(tzinfo=None)
    if parsed and re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        # An all-day event stays upcoming through its calendar day.
        task["due_datetime"] = raw
    else:
        task["due_datetime"] = parsed.isoformat(timespec="seconds") if parsed else None
    if not parsed and task.get("action") == "update":
        task["invalid_date"] = True
    return task


# Function to generate response
def generate_response(prompt, temp=0.5):
    response = gemini_call(
        model=model,
        contents=prompt[:16000],
        config={
        "system_instruction": CHATBOT_SYSTEM_PROMPT,
        "max_output_tokens": 1024,
        "temperature":temp
        }
    )
    # Add streaming convos later
    return response.text