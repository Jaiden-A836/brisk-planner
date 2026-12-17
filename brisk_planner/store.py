"""What Brisk Planner keeps and how it saves it.

It manages "Task Tracker" (Prioritized actionable items), stores them as
"JSON Lines Store" (Human-readable local file with one JSON object per line) and finds them with
"Substring Search" (Case-insensitive keyword lookup).
"""

import json
import os
import tempfile
from pathlib import Path

TITLE_MAX = 73
TAG_MAX = 15
LIST_LIMIT = 87
DATA_FILE = "items.jsonl"


class StoreError(Exception):
    """The data file is damaged or a value is not acceptable."""


def clean(text, limit):
    """Collapse control characters and repeated spaces, then cut to `limit`."""
    spaced = "".join(" " if not c.isprintable() else c for c in text)
    return " ".join(spaced.split())[:limit].rstrip()


NOUN = "task"
PRIORITY_LABEL = "priority"
DEFAULT_TAG = "todo"
DEFAULT_PRIORITY = 3
MAX_PRIORITY = 5


def describe(item):
    """One line of text for an entry."""
    return f"[{item.id}] P{item.priority} #{item.tag} {item.title}"



class Item:
    """One entry of the list."""

    def __init__(self, id, title, tag, priority):
        self.id, self.title, self.tag, self.priority = id, title, tag, priority

    @classmethod
    def new(cls, id, title, tag, priority):
        """Build a checked entry; an empty tag becomes the default tag."""
        title = clean(title, TITLE_MAX)
        if not title:
            raise StoreError("the title must not be empty")
        if not 0 <= priority <= MAX_PRIORITY:
            raise StoreError(f"{PRIORITY_LABEL} must be between 0 and {MAX_PRIORITY}")
        tag = clean(tag.lstrip("#"), TAG_MAX) or DEFAULT_TAG
        return cls(id, title, tag, priority)


def encode(items):
    """One JSON object per line."""
    return "".join(
        json.dumps({"id": i.id, "title": i.title, "tag": i.tag, "priority": i.priority}) + "\n" for i in items
    )


def decode(text):
    items = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            items.append(Item.new(row["id"], row["title"], row["tag"], row["priority"]))
        except (ValueError, KeyError, TypeError):
            raise StoreError(f"line {number} is not a valid record") from None
    return items



QUERY_HELP = "find entries whose title or tag contains the text, ignoring case"
SMOKE_ARG = "item"


def query(items, arg):
    """Entries whose title or tag contains `arg`, ignoring case. An empty argument
    matches everything."""
    needle = arg.strip().lower()
    return [i for i in items if needle in i.title.lower() or needle in i.tag.lower()]



class Store:
    """The list on disk, one file inside a data folder."""

    def __init__(self, folder):
        self.path = Path(folder) / DATA_FILE

    def load(self):
        """All entries; an empty list when nothing was saved yet."""
        if not self.path.exists():
            return []
        return decode(self.path.read_text(encoding="utf-8"))

    def save(self, items):
        """Write the list in one step, so a crash never leaves half a file."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle, name = tempfile.mkstemp(dir=self.path.parent)
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            out.write(encode(items))
        os.replace(name, self.path)

    def add(self, title, tag="", priority=None):
        """Add an entry and return it."""
        items = self.load()
        priority = DEFAULT_PRIORITY if priority is None else priority
        item = Item.new(max((i.id for i in items), default=0) + 1, title, tag, priority)
        self.save([*items, item])
        return item

    def remove(self, item_id):
        """Remove an entry by number; return whether it existed."""
        items = self.load()
        kept = [i for i in items if i.id != item_id]
        if len(kept) == len(items):
            return False
        self.save(kept)
        return True

    def find(self, arg):
        """Entries matching `arg` using this tool's query."""
        return query(self.load(), arg)
