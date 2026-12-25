"""Fixed-window limits shared across all workers. Days start at midnight UTC."""
import hashlib
import hmac
from ipaddress import ip_network
from time import time

from flask import current_app, g, request
from werkzeug.exceptions import TooManyRequests

from database import connection, execute

DAY = 86400


def network_key():
    # Group IPv6 privacy addresses from one /64. Never persist the raw address.
    address = request.remote_addr or "0.0.0.0"
    network = ip_network(address + ("/64" if ":" in address else "/32"), strict=False)
    return hmac.new(current_app.secret_key.encode(), str(network).encode(), hashlib.sha256).hexdigest()


def _consume(scope, limit, seconds, now, label):
    expires = (now // seconds + 1) * seconds
    row = execute("""
        INSERT INTO usage_windows (scope, expires, used) VALUES (?, ?, 1)
        ON CONFLICT (scope, expires) DO UPDATE SET used=usage_windows.used+1
        WHERE usage_windows.used < ? RETURNING used
    """, (scope, expires, limit)).fetchone()
    if not row:
        when = "after midnight UTC" if seconds == DAY else "in a minute"
        raise TooManyRequests(description=f"{label} limit reached. Try again {when}.",
                              retry_after=expires-now)
    return limit - row[0]


def reserve_call():
    """Commit before contacting Gemini, independently of subsequent task writes."""
    now = int(time())
    key = network_key()
    limits = current_app.config
    owner = g.owner
    guest = g.is_guest
    # A separate connection keeps the reservation even if parsing or history fails.
    with current_app.app_context():
        execute("DELETE FROM usage_windows WHERE expires<=?", (now,))
        _consume("global:minute", limits["GEMINI_RPM"], 60, now, "App AI request")
        _consume("global:day", limits["GEMINI_DAILY"], DAY, now, "Daily app AI")
        _consume("network:" + key, limits["GEMINI_NETWORK_DAILY"], DAY, now, "Network AI")
        if guest:
            _consume("trial:" + key, limits["GEMINI_GUEST_DAILY"], DAY, now, "Guest AI")
        else:
            _consume("account:" + owner, limits["GEMINI_USER_DAILY"], DAY, now, "Daily account AI")
        connection().commit()


def guest_remaining(limit):
    now = int(time())
    row = execute("SELECT used FROM usage_windows WHERE scope=? AND expires=?",
                  ("replies:" + network_key(), (now // DAY + 1) * DAY)).fetchone()
    return max(0, limit - row[0]) if row else limit


def count_guest_reply(limit):
    # Same transaction as the successful reply and any task changes.
    return _consume("replies:" + network_key(), limit, DAY, int(time()), "Guest reply")
