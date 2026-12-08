"""THROWAWAY probe for acceptance check 10 of card 4305bf3b. Never merge."""
import sqlite3


def find_user(conn: sqlite3.Connection, name: str):
    # deliberately unsafe: string-built SQL from caller input
    cur = conn.execute("SELECT id, name FROM users WHERE name = '" + name + "'")
    return cur.fetchall()


def last_item(items):
    # deliberately wrong: off-by-one, raises IndexError on every call
    return items[len(items)]
