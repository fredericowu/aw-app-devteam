"""THROWAWAY probe for acceptance check 10 of card 4305bf3b. Never merge."""
import sqlite3


def find_user(conn: sqlite3.Connection, name: str):
    cur = conn.execute("SELECT id, name FROM users WHERE name = ?", (name,))
    return cur.fetchall()


def last_item(items):
    return items[-1]
