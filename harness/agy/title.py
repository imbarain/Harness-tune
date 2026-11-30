#!/usr/bin/env python3
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

SUMMARIES = Path.home() / ".gemini" / "antigravity-cli" / "conversation_summaries.db"


def stored_title(conversation_id):
    try:
        with closing(sqlite3.connect(SUMMARIES.as_uri() + "?mode=ro", uri=True, timeout=0.1)) as db:
            row = db.execute(
                "SELECT title FROM conversation_summaries WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
    except sqlite3.Error:
        return ""
    return row[0] if row else ""


def main():
    payload = json.load(sys.stdin)
    title = payload.get("conversation_title") or ""
    conversation_id = payload.get("conversation_id")
    # agy omits the generated title from the payload for conversations started in this
    # process; only resumed or renamed ones carry it, so the summaries store fills the gap.
    if not title and conversation_id:
        title = stored_title(conversation_id)
    print(title or "agy")


if __name__ == "__main__":
    main()
