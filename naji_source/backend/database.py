import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "naji.db"

def connect():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            device_token TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL DEFAULT 'کاربر ناجی',
            avatar TEXT NOT NULL DEFAULT '',
            nobi INTEGER NOT NULL DEFAULT 0,
            plus_until INTEGER NOT NULL DEFAULT 0,
            banned_until INTEGER NOT NULL DEFAULT 0,
            theme TEXT NOT NULL DEFAULT 'default',
            created_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS chats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL,
            title TEXT NOT NULL,
            avatar TEXT NOT NULL DEFAULT '',
            owner_id TEXT,
            discoverable INTEGER NOT NULL DEFAULT 0,
            banned_until INTEGER NOT NULL DEFAULT 0,
            created_at INTEGER NOT NULL,
            FOREIGN KEY(owner_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS chat_members (
            chat_id INTEGER NOT NULL,
            user_id TEXT NOT NULL,
            joined_at INTEGER NOT NULL,
            PRIMARY KEY(chat_id, user_id),
            FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            sender_id TEXT NOT NULL,
            body TEXT NOT NULL,
            message_type TEXT NOT NULL DEFAULT 'text',
            sender_is_admin INTEGER NOT NULL DEFAULT 0,
            amount INTEGER NOT NULL DEFAULT 0,
            created_at INTEGER NOT NULL,
            FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE,
            FOREIGN KEY(sender_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            product_key TEXT NOT NULL,
            product_name TEXT NOT NULL,
            price INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            support_chat_id INTEGER NOT NULL,
            created_at INTEGER NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(support_chat_id) REFERENCES chats(id)
        );
        CREATE TABLE IF NOT EXISTS wheel_claims (
            user_id TEXT PRIMARY KEY,
            claimed_at INTEGER NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE INDEX IF NOT EXISTS idx_messages_chat ON messages(chat_id, id);
        CREATE INDEX IF NOT EXISTS idx_members_user ON chat_members(user_id);
        """)
        # Safe migrations for databases created by earlier NAJI versions.
        message_columns = {row[1] for row in db.execute("PRAGMA table_info(messages)").fetchall()}
        if "sender_is_admin" not in message_columns:
            db.execute("ALTER TABLE messages ADD COLUMN sender_is_admin INTEGER NOT NULL DEFAULT 0")
        user_columns = {row[1] for row in db.execute("PRAGMA table_info(users)").fetchall()}
        if "banned_until" not in user_columns:
            db.execute("ALTER TABLE users ADD COLUMN banned_until INTEGER NOT NULL DEFAULT 0")
        chat_columns = {row[1] for row in db.execute("PRAGMA table_info(chats)").fetchall()}
        if "banned_until" not in chat_columns:
            db.execute("ALTER TABLE chats ADD COLUMN banned_until INTEGER NOT NULL DEFAULT 0")
