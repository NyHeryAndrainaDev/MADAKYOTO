import sqlite3
import os
from config import DATABASE_PATH


def migrate():
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    print("Migration en cours...")

    try:
        cursor.execute("ALTER TABLE users ADD COLUMN avatar TEXT DEFAULT ''")
        print("+ Colonne avatar ajoutee")
    except sqlite3.OperationalError:
        print("= Colonne avatar deja presente")

    try:
        cursor.execute("ALTER TABLE users ADD COLUMN is_admin INTEGER DEFAULT 0")
        print("+ Colonne is_admin ajoutee")
    except sqlite3.OperationalError:
        print("= Colonne is_admin deja presente")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)
    print("+ Table comments OK")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS likes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            UNIQUE(post_id, user_id)
        )
    """)
    print("+ Table likes OK")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            actor_id INTEGER NOT NULL,
            type TEXT NOT NULL,
            post_id INTEGER,
            is_read INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (actor_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)
    print("+ Table notifications OK")

    cursor.execute("CREATE INDEX IF NOT EXISTS idx_comments_post ON comments(post_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_likes_post ON likes(post_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_notifs_user ON notifications(user_id)")

    conn.commit()
    conn.close()
    print("Migration terminee. Tous les comptes sont preserves.")


def set_admin(username):
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET is_admin = 1 WHERE username = ?", (username,))
    if cursor.rowcount == 0:
        print(f"Utilisateur '{username}' introuvable.")
    else:
        print(f"'{username}' est maintenant admin.")
    conn.commit()
    conn.close()


if __name__ == "__main__":
    import sys
    migrate()
    if len(sys.argv) > 1:
        set_admin(sys.argv[1])
