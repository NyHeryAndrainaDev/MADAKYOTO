import sqlite3
import os
from config import DATABASE_PATH


def get_connection():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            bio TEXT DEFAULT '',
            city TEXT DEFAULT '',
            waifu TEXT DEFAULT '',
            husbando TEXT DEFAULT '',
            animes TEXT DEFAULT '',
            genres TEXT DEFAULT '',
            animes_custom TEXT DEFAULT '',
            genres_custom TEXT DEFAULT '',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            duration_days INTEGER NOT NULL DEFAULT 14,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            expires_at DATETIME NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_id INTEGER NOT NULL,
            receiver_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (receiver_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_posts_expires ON posts(expires_at);
        CREATE INDEX IF NOT EXISTS idx_posts_user ON posts(user_id);
        CREATE INDEX IF NOT EXISTS idx_messages_receiver ON messages(receiver_id);
        CREATE INDEX IF NOT EXISTS idx_messages_sender ON messages(sender_id);
    """)

    conn.commit()
    conn.close()


def clean_expired_posts():
    conn = get_connection()
    conn.execute(
        "DELETE FROM posts WHERE expires_at < DATETIME('now')"
    )
    conn.commit()
    conn.close()


def get_user_by_id(user_id):
    conn = get_connection()
    user = conn.execute(
        "SELECT * FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    conn.close()
    return user


def get_user_by_username(username):
    conn = get_connection()
    user = conn.execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()
    conn.close()
    return user


def get_all_active_posts():
    conn = get_connection()
    posts = conn.execute("""
        SELECT posts.id, posts.content, posts.created_at, posts.expires_at,
               posts.duration_days, users.username, users.id AS user_id
        FROM posts
        JOIN users ON posts.user_id = users.id
        WHERE posts.expires_at > DATETIME('now')
        ORDER BY posts.created_at DESC
    """).fetchall()
    conn.close()
    return posts


def get_posts_by_user(user_id):
    conn = get_connection()
    posts = conn.execute("""
        SELECT posts.id, posts.content, posts.created_at, posts.expires_at,
               posts.duration_days, users.username, users.id AS user_id
        FROM posts
        JOIN users ON posts.user_id = users.id
        WHERE posts.user_id = ? AND posts.expires_at > DATETIME('now')
        ORDER BY posts.created_at DESC
    """, (user_id,)).fetchall()
    conn.close()
    return posts


def create_post(user_id, content, duration_days):
    conn = get_connection()
    conn.execute("""
        INSERT INTO posts (user_id, content, duration_days, expires_at)
        VALUES (?, ?, ?, DATETIME('now', '+' || ? || ' days'))
    """, (user_id, content, duration_days, str(duration_days)))
    conn.commit()
    conn.close()


def create_user(username, password_hash):
    conn = get_connection()
    conn.execute(
        "INSERT INTO users (username, password_hash) VALUES (?, ?)",
        (username, password_hash)
    )
    conn.commit()
    conn.close()


def update_profile(user_id, bio, city, waifu, husbando,
                   animes, genres, animes_custom, genres_custom):
    conn = get_connection()
    conn.execute("""
        UPDATE users
        SET bio = ?, city = ?, waifu = ?, husbando = ?,
            animes = ?, genres = ?, animes_custom = ?, genres_custom = ?
        WHERE id = ?
    """, (bio, city, waifu, husbando,
          animes, genres, animes_custom, genres_custom, user_id))
    conn.commit()
    conn.close()


def search_users(anime_query, genre_query, city_query, exclude_id):
    conn = get_connection()

    conditions = ["id != ?"]
    params = [exclude_id]

    if anime_query:
        conditions.append("(animes LIKE ? OR animes_custom LIKE ?)")
        pattern = f"%{anime_query}%"
        params.extend([pattern, pattern])

    if genre_query:
        conditions.append("genres LIKE ?")
        params.append(f"%{genre_query}%")

    if city_query:
        conditions.append("city = ?")
        params.append(city_query)

    where_clause = " AND ".join(conditions)

    users = conn.execute(
        f"SELECT * FROM users WHERE {where_clause} ORDER BY username ASC",
        params
    ).fetchall()

    conn.close()
    return users


def get_conversation(user_a_id, user_b_id):
    conn = get_connection()
    messages = conn.execute("""
        SELECT messages.*, 
               s.username AS sender_name,
               r.username AS receiver_name
        FROM messages
        JOIN users s ON messages.sender_id = s.id
        JOIN users r ON messages.receiver_id = r.id
        WHERE (sender_id = ? AND receiver_id = ?)
           OR (sender_id = ? AND receiver_id = ?)
        ORDER BY created_at ASC
    """, (user_a_id, user_b_id, user_b_id, user_a_id)).fetchall()
    conn.close()
    return messages


def send_message(sender_id, receiver_id, content):
    conn = get_connection()
    conn.execute("""
        INSERT INTO messages (sender_id, receiver_id, content)
        VALUES (?, ?, ?)
    """, (sender_id, receiver_id, content))
    conn.commit()
    conn.close()


def mark_messages_read(sender_id, receiver_id):
    conn = get_connection()
    conn.execute("""
        UPDATE messages SET is_read = 1
        WHERE sender_id = ? AND receiver_id = ? AND is_read = 0
    """, (sender_id, receiver_id))
    conn.commit()
    conn.close()


def get_inbox(user_id):
    conn = get_connection()
    conversations = conn.execute("""
        SELECT 
            other_user.id AS other_id,
            other_user.username AS other_username,
            last_msg.content AS last_content,
            last_msg.created_at AS last_time,
            SUM(CASE WHEN m.is_read = 0 AND m.receiver_id = ? THEN 1 ELSE 0 END) AS unread_count
        FROM messages m
        JOIN users other_user ON other_user.id = CASE
            WHEN m.sender_id = ? THEN m.receiver_id
            ELSE m.sender_id
        END
        JOIN messages last_msg ON last_msg.id = (
            SELECT id FROM messages
            WHERE (sender_id = ? AND receiver_id = other_user.id)
               OR (sender_id = other_user.id AND receiver_id = ?)
            ORDER BY created_at DESC
            LIMIT 1
        )
        WHERE m.sender_id = ? OR m.receiver_id = ?
        GROUP BY other_user.id
        ORDER BY last_msg.created_at DESC
    """, (user_id, user_id, user_id, user_id, user_id, user_id)).fetchall()
    conn.close()
    return conversations


def get_unread_count(user_id):
    conn = get_connection()
    result = conn.execute(
        "SELECT COUNT(*) AS cnt FROM messages WHERE receiver_id = ? AND is_read = 0",
        (user_id,)
    ).fetchone()
    conn.close()
    return result["cnt"] if result else 0


def compute_match_score(user_a, user_b):
    score = 0
    common = []

    animes_a = set(filter(None, [x.strip() for x in (user_a["animes"] or "").split(",")]))
    animes_b = set(filter(None, [x.strip() for x in (user_b["animes"] or "").split(",")]))
    custom_a = set(filter(None, [x.strip().lower() for x in (user_a["animes_custom"] or "").split(",")]))
    custom_b = set(filter(None, [x.strip().lower() for x in (user_b["animes_custom"] or "").split(",")]))
    all_animes_a = animes_a | custom_a
    all_animes_b = animes_b | custom_b
    anime_common = all_animes_a & all_animes_b
    score += len(anime_common) * 15
    if anime_common:
        common.append(f"Animes: {', '.join(sorted(anime_common))}")

    genres_a = set(filter(None, [x.strip() for x in (user_a["genres"] or "").split(",")]))
    genres_b = set(filter(None, [x.strip() for x in (user_b["genres"] or "").split(",")]))
    genre_common = genres_a & genres_b
    score += len(genre_common) * 10
    if genre_common:
        common.append(f"Genres: {', '.join(sorted(genre_common))}")

    waifu_a = (user_a["waifu"] or "").strip().lower()
    waifu_b = (user_b["waifu"] or "").strip().lower()
    if waifu_a and waifu_b and waifu_a == waifu_b:
        score += 10
        common.append(f"Waifu: {user_a['waifu']}")

    husbando_a = (user_a["husbando"] or "").strip().lower()
    husbando_b = (user_b["husbando"] or "").strip().lower()
    if husbando_a and husbando_b and husbando_a == husbando_b:
        score += 10
        common.append(f"Husbando: {user_a['husbando']}")

    if (user_a["city"] or "").strip() == (user_b["city"] or "").strip() != "":
        score += 5
        common.append(f"Ville: {user_a['city']}")

    max_possible = (len(ANIME_LIST) * 15) + (len(GENRE_LIST) * 10) + 10 + 10 + 5
    reasonable_max = 100
    percentage = min(int((score / reasonable_max) * 100), 100) if score > 0 else 0

    return percentage, common


from config import ANIME_LIST, GENRE_LIST
