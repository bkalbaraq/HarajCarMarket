"""
db.py - one place to open the SQLite database.

Older SQLite builds (including some Windows Python installs) don't ship the
math functions LN(), EXP() and SQRT(). The analysis queries use them for the
log-linear depreciation fit and for confidence intervals, so they are
registered here from Python's math module if SQLite doesn't already have them.
"""

import math
import os
import sqlite3
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
# Public, anonymised database: safe to publish, used for results/ and docs/.
DB_PATH = os.path.join(HERE, "data", "haraj_market.db")
# Full database with titles, links and usernames: local only
# (data/private/ is in .gitignore).
PRIVATE_DB_PATH = os.path.join(HERE, "data", "private", "haraj_market_full.db")


def _safe(fn):
    def wrapped(x):
        try:
            return None if x is None else fn(x)
        except (ValueError, OverflowError):
            return None
    return wrapped


def add_math_functions(conn):
    try:
        conn.execute("SELECT LN(1), EXP(0), SQRT(4)").fetchone()
    except sqlite3.OperationalError:
        conn.create_function("LN", 1, _safe(math.log), deterministic=True)
        conn.create_function("EXP", 1, _safe(math.exp), deterministic=True)
        conn.create_function("SQRT", 1, _safe(math.sqrt), deterministic=True)
    return conn


def connect(path=DB_PATH, read_only=False):
    if read_only:
        conn = sqlite3.connect(Path(path).as_uri() + "?mode=ro", uri=True, check_same_thread=False)
    else:
        conn = sqlite3.connect(path)
        conn.execute("PRAGMA foreign_keys = ON")
    return add_math_functions(conn)
