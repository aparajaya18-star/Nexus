import re

from flask import g
from werkzeug.exceptions import BadRequest, Conflict, ServiceUnavailable, TooManyRequests

from ai import classify_message, generate_response
from context import build_context
from database import execute
from task_service import delete_task


def task_context():
    rows = execute("""SELECT title, completed, due_datetime FROM tasks
                      WHERE owner=? AND intent IN ('Todo','Event','Goal') AND title IS NOT NULL
                      ORDER BY completed, id DESC LIMIT 100""", (g.owner,)).fetchall()
    return [dict(title=title, completed=bool(done), due=due) for title, done, due in rows]


def reported_completion(message, tasks):
    """Match a past-tense report only when the entire task title matches."""
    text = re.sub(r"^complete ", "", message.strip().rstrip(".!"), flags=re.I)
    if text != message.strip().rstrip(".!") and any(t["title"].casefold() == text.casefold() for t in tasks):
        return dict(intent="Todo", action="complete", target=text)
    report = re.fullmatch(r"i(?: have|['’]ve)? (?:just |already )?(.+)",
                          message.casefold().strip().rstrip(".!"))
    if not report:
        return None
    parts = re.split(r" and (?:then )?", report[1])
    candidates = [past_forms(part) for part in parts]
    matches = set()
    for task in tasks:
        title = task["title"].casefold()
        phrases = re.split(r" and (?:then )?", title)
        if len(phrases) == len(parts) and all(p in forms for p, forms in zip(phrases, candidates)):
            matches.add(title)
    if len(matches) == 1:
        return dict(intent="Todo", action="complete", target=matches.pop())
    return None


def past_forms(phrase):
    verb, _, rest = phrase.partition(" ")
    irregular = {"did":"do", "bought":"buy", "sent":"send", "took":"take",
                 "wrote":"write", "went":"go", "got":"get", "paid":"pay", "made":"make"}
    bases = set()
    if verb in irregular:
        bases.add(irregular[verb])
    if verb.endswith("ed"):
        bases.update((verb[:-2], verb[:-1]))
        if verb.endswith("ied"):
            bases.add(verb[:-3] + "y")
        if len(verb) > 4 and verb[-3] == verb[-4]:
            bases.add(verb[:-3])
    return {(base + " " + rest).strip() for base in bases}


def remove_edit_fragments(items, message):
    """Discard proposed additions already contained in the revised title."""
    def words(title):
        return set(re.findall(r"\w+", (title or "").casefold())) - {
            "a", "an", "the", "my", "and", "then", "to", "me", "i"
        }

    edits = [words(t.get("title")) for t in items if t.get("action") == "update"]
    if not edits or re.search(r"\b(separate(?:ly)?|also add|another task)\b", message, re.I):
        return items
    result = []
    for item in items:
        title = words(item.get("title"))
        if (item.get("action", "create") == "create" and item["intent"] == "Todo"
                and title and any(title <= edited for edited in edits)):
            continue
        result.append(item)
    return result


def direct_command(message):
    """Handle simple commands even when the model is unavailable."""
    text = message.strip().rstrip(".!")
    deletion = re.fullmatch(
        r"(?:please )?(?:delete|remove|cancel)\s+(.+)|(.+?) (?:is|was|got|has been) cancel(?:l)?ed", text, re.I)
    if deletion:
        return dict(intent="Todo", action="delete", target=deletion[1] or deletion[2])
    if re.search(r"\b(?:and|by|before|due)\b|[,;\n]", text, re.I):
        return None
    match = re.fullmatch(r"(complete|reopen)\s+(.+)|mark\s+(.+?)\s+(?:as\s+)?(?:done|complete|completed)", text, re.I)
    if match:
        action = (match[1] or "complete").lower()
        return dict(intent="Todo", action=action, target=match[2] or match[3])
    match = re.fullmatch(r"rename\s+(.+?)\s+to\s+(.+)", text, re.I)
    if match:
        return dict(intent="Todo", action="update", target=match[1], title=match[2].strip('"'))
    return None


def change_task(item, message):
    target = (item.get("target") or "").strip().strip('"').casefold()
    if not target:
        raise BadRequest("Which task should I change? Include its title or #ID.")
    rows = execute("""SELECT id, title, due_datetime, completed FROM tasks
                      WHERE owner=? AND intent IN ('Todo','Event','Goal') ORDER BY id""",
                   (g.owner,)).fetchall()
    if re.fullmatch(r"#\d+", target):
        matches = [r for r in rows if target == f"#{r[0]}" and re.search(re.escape(target) + r"\b", message)]
    else:
        matches = [r for r in rows if (r[1] or "").casefold() == target]
        if not matches and item["action"] == "delete":
            short = re.sub(r"^(?:my |the )?(?:task |event |todo )?", "", target)
            matches = [r for r in rows if (r[1] or "").casefold() == short]
            if not matches:
                raise BadRequest("No exact match. Use “Delete” with the full title or #ID. Nothing changed.")
        if not matches:
            matches = [r for r in rows if target in (r[1] or "").casefold()]
    action = item["action"]
    if action in ("complete", "reopen"):
        eligible = [r for r in matches if bool(r[3]) == (action == "reopen")]
        if matches and not eligible:
            state = "complete" if action == "complete" else "open"
            raise Conflict(f"That task is already {state}. Nothing changed.")
        matches = eligible
    if not matches:
        raise BadRequest("I couldn’t find that task. Try its exact title. Nothing changed.")
    if len(matches) > 1:
        options = ", ".join(f"#{i} {title} {due or ''}".strip() for i, title, due, _ in matches[:6])
        raise Conflict(f"Which one? {options}. Repeat the request with its #ID. Nothing changed.")

    task_id, title, due, _ = matches[0]
    if action == "delete":
        item.update(delete_task(task_id))
        return f"Deleted {title or target}."
    if action in ("complete", "reopen"):
        done = int(action == "complete")
        result = execute("""UPDATE tasks SET completed=?, updated_at=CURRENT_TIMESTAMP,
                            completed_at=CASE WHEN ?=1 THEN CURRENT_TIMESTAMP ELSE NULL END
                            WHERE id=? AND owner=? AND completed<>?""", (done, done, task_id, g.owner, done))
        reply = ("Completed " if done else "Reopened ") + (title or target)
    else:
        if item.get("invalid_date"):
            raise BadRequest("I couldn’t read the new date. Nothing changed. Try a date and time.")
        changes = {key: item[key].strip() for key in ("title", "details", "priority", "category", "due_datetime")
                   if item.get(key) and item[key].strip()}
        if not changes:
            raise BadRequest("Include a new title, deadline, priority or description. Nothing changed.")
        if "due_datetime" in changes:
            changes["intent"] = "Event"
        fields = ", ".join(f"{key}=?" for key in changes)
        result = execute(f"UPDATE tasks SET {fields}, updated_at=CURRENT_TIMESTAMP WHERE id=? AND owner=?",
                         (*changes.values(), task_id, g.owner))
        reply = "Updated " + changes.get("title", title or target)
        if "due_datetime" in changes:
            reply += " — " + changes["due_datetime"].replace("T", " ")
    if result.rowcount != 1:
        raise Conflict("The task changed. Refresh and try again.")
    item["id"] = task_id
    return reply + "."


def get_chat_response(user_input):
    current = task_context()
    direct = reported_completion(user_input, current) or direct_command(user_input)
    try:
        classified = {"tasks": [direct]} if direct else classify_message(user_input, current)
    except TooManyRequests:
        raise
    except Exception as exc:
        raise ServiceUnavailable("I couldn’t process that message. Nothing changed. Please retry.") from exc

    tasks = classified["tasks"] = remove_edit_fragments(classified["tasks"], user_input)
    replies = []
    created = []
    for item in tasks:
        if item.get("action", "create") != "create":
            replies.append(change_task(item, user_input))
        elif item["intent"] != "Chat":
            if not (item.get("title") or "").strip():
                raise BadRequest("Please include a task title. Nothing changed.")
            created.append(item)

    missing = [t["title"] for t in created if t["intent"] == "Event" and not t.get("due_datetime")]
    if replies or created:
        replies.extend("Added " + t["title"] + "." for t in created)
        if missing:
            replies.append("Date needed for " + ", ".join(missing) + ". Send “Move [title] to [date and time]” to add it to the calendar.")
        return " ".join(replies), classified

    prompt = f"Current User Message: {user_input}\nDetected Tasks: {tasks}\n{build_context()}"
    try:
        response = generate_response(prompt)
    except TooManyRequests:
        raise
    except Exception:
        response = None
    if response and re.search(
        r"\b(?:marked|checked|ticked|crossed|completed|updated|renamed|rescheduled|reopened|added|saved|removed)\b",
        response, re.I
    ) and re.search(r"\b(?:I|I['’]ve|now|off|done|as complete)\b", response, re.I):
        return "No tasks changed. To finish one, say “Complete” followed by its exact title.", classified
    if not response:
        raise ServiceUnavailable("I couldn’t generate a reply. Please try again.")
    return response, classified
