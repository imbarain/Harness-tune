#!/usr/bin/env python3
import json
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

SUMMARIES = Path.home() / ".gemini" / "antigravity-cli" / "conversation_summaries.db"


def summaries_db(summaries=None):
    if summaries is not None:
        return Path(summaries).expanduser().resolve()
    env_dir = os.environ.get("ANTIGRAVITY_APP_DATA_DIR")
    return (Path(env_dir).expanduser().resolve() / "conversation_summaries.db") if env_dir else SUMMARIES


def stored_title(conversation_id, summaries=None):
    path = summaries_db(summaries)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=0.1)) as db:
        row = db.execute(
            "SELECT title FROM conversation_summaries WHERE conversation_id = ?",
            (conversation_id,),
        ).fetchone()
    return row[0] if row else ""


def main():
    payload = json.load(sys.stdin)
    title = payload.get("conversation_title") or ""
    conversation_id = payload.get("conversation_id")
    # agy omits the generated title from the payload for conversations started in this
    # process; only resumed or renamed ones carry it, so the summaries store fills the gap.
    if not title and conversation_id:
        try:
            title = stored_title(conversation_id)
        except (OSError, sqlite3.Error, ValueError):
            pass
    print(title or "agy")


if __name__ == "__main__":
    main()
