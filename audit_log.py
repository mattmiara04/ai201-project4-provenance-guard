import json
import os
from datetime import datetime, timezone

AUDIT_LOG_FILE = "audit_log.json"


def current_timestamp():
    return datetime.now(timezone.utc).isoformat()


def load_log_entries():
    """
    Load all audit log entries from the JSON file.
    If the file does not exist yet, return an empty list.
    """
    if not os.path.exists(AUDIT_LOG_FILE):
        return []

    try:
        with open(AUDIT_LOG_FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, FileNotFoundError):
        return []


def save_log_entries(entries):
    """
    Save all audit log entries back to the JSON file.
    """
    with open(AUDIT_LOG_FILE, "w", encoding="utf-8") as file:
        json.dump(entries, file, indent=2)


def add_log_entry(entry):
    """
    Add one structured entry to the audit log.
    """
    entries = load_log_entries()
    entries.append(entry)
    save_log_entries(entries)
    return entry


def get_recent_entries(limit=20):
    """
    Return recent log entries.
    """
    entries = load_log_entries()
    return entries[-limit:]


def find_content_by_id(content_id):
    """
    Find the most recent classification entry for a content_id.
    """
    entries = load_log_entries()

    for entry in reversed(entries):
        if entry.get("content_id") == content_id and entry.get("status") == "classified":
            return entry

    return None