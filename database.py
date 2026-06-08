import sqlite3
import os
from config import DATABASE_PATH, ANIME_LIST, GENRE_LIST
from config import DATABASE_PATH, ANIME_LIST, GENRE_LIST, TIMEZONE_OFFSET
from datetime import datetime, timedelta

def to_local(dt_str):
    if not dt_str:
        return dt_str
    try:
        dt = datetime.strptime(str(dt_str)[:19], "%Y-%m-%d %H:%M:%S")
        dt = dt + timedelta(hours=TIMEZONE_OFFSET)
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return dt_str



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
            avatar TEXT DEFAULT '',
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

        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS likes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            UNIQUE(post_id, user_id)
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
        );

        CREATE INDEX IF NOT EXISTS idx_posts_expires ON posts(expires_at);
        CREATE INDEX IF NOT EXISTS idx_posts_user ON posts(user_id);
        CREATE INDEX IF NOT EXISTS idx_messages_receiver ON messages(receiver_id);
        CREATE INDEX IF NOT EXISTS idx_messages_sender ON messages(sender_id);
        CREATE INDEX IF NOT EXISTS idx_comments_post ON comments(post_id);
        CREATE INDEX IF NOT EXISTS idx_likes_post ON likes(post_id);
        CREATE INDEX IF NOT EXISTS idx_notifs_user ON notifications(user_id);
    """)

    conn.commit()
    conn.close()


def clean_expired_posts():
    conn = get_connection()
    conn.execute("DELETE FROM posts WHERE expires_at < DATETIME('now')")
    conn.commit()
    conn.close()


def get_user_by_id(user_id):
    conn = get_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return user


def get_user_by_username(username):
    conn = get_connection()
    user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    return user


def get_all_active_posts():
    conn = get_connection()
    posts = conn.execute("""
        SELECT posts.id, posts.content, posts.created_at, posts.expires_at,
               posts.duration_days, users.username, users.id AS user_id,
               users.avatar,
               COUNT(DISTINCT likes.id) AS like_count,
               COUNT(DISTINCT comments.id) AS comment_count
        FROM posts
        JOIN users ON posts.user_id = users.id
        LEFT JOIN likes ON likes.post_id = posts.id
        LEFT JOIN comments ON comments.post_id = posts.id
        WHERE posts.expires_at > DATETIME('now')
        GROUP BY posts.id
        ORDER BY posts.created_at DESC
    """).fetchall()
    conn.close()
    return posts


def get_posts_by_user(user_id):
    conn = get_connection()
    posts = conn.execute("""
        SELECT posts.id, posts.content, posts.created_at, posts.expires_at,
               posts.duration_days, users.username, users.id AS user_id,
               users.avatar,
               COUNT(DISTINCT likes.id) AS like_count,
               COUNT(DISTINCT comments.id) AS comment_count
        FROM posts
        JOIN users ON posts.user_id = users.id
        LEFT JOIN likes ON likes.post_id = posts.id
        LEFT JOIN comments ON comments.post_id = posts.id
        WHERE posts.user_id = ? AND posts.expires_at > DATETIME('now')
        GROUP BY posts.id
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


def update_avatar(user_id, filename):
    conn = get_connection()
    conn.execute("UPDATE users SET avatar = ? WHERE id = ?", (filename, user_id))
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
        f"SELECT * FROM users WHERE {where_clause}",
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
    conn.execute(
        "INSERT INTO messages (sender_id, receiver_id, content) VALUES (?, ?, ?)",
        (sender_id, receiver_id, content)
    )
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
            other_user.avatar AS other_avatar,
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


def get_comments(post_id):
    conn = get_connection()
    comments = conn.execute("""
        SELECT comments.*, users.username, users.avatar
        FROM comments
        JOIN users ON comments.user_id = users.id
        WHERE comments.post_id = ?
        ORDER BY comments.created_at ASC
    """, (post_id,)).fetchall()
    conn.close()
    return comments


def add_comment(post_id, user_id, content):
    conn = get_connection()
    conn.execute(
        "INSERT INTO comments (post_id, user_id, content) VALUES (?, ?, ?)",
        (post_id, user_id, content)
    )
    conn.commit()
    conn.close()

def get_post_by_id(post_id):
    conn = get_connection()
    post = conn.execute("""
        SELECT posts.*, users.username, users.id AS user_id, users.avatar,
               COUNT(DISTINCT likes.id) AS like_count,
               COUNT(DISTINCT comments.id) AS comment_count
        FROM posts
        JOIN users ON posts.user_id = users.id
        LEFT JOIN likes ON likes.post_id = posts.id
        LEFT JOIN comments ON comments.post_id = posts.id
        WHERE posts.id = ? AND posts.expires_at > DATETIME('now')
        GROUP BY posts.id
    """, (post_id,)).fetchone()
    conn.close()
    return post



def toggle_like(post_id, user_id):
    conn = get_connection()
    existing = conn.execute(
        "SELECT id FROM likes WHERE post_id = ? AND user_id = ?",
        (post_id, user_id)
    ).fetchone()

    if existing:
        conn.execute(
            "DELETE FROM likes WHERE post_id = ? AND user_id = ?",
            (post_id, user_id)
        )
        liked = False
    else:
        conn.execute(
            "INSERT INTO likes (post_id, user_id) VALUES (?, ?)",
            (post_id, user_id)
        )
        liked = True

    like_count = conn.execute(
        "SELECT COUNT(*) AS cnt FROM likes WHERE post_id = ?",
        (post_id,)
    ).fetchone()["cnt"]

    conn.commit()
    conn.close()
    return liked, like_count


def user_liked_post(post_id, user_id):
    conn = get_connection()
    result = conn.execute(
        "SELECT id FROM likes WHERE post_id = ? AND user_id = ?",
        (post_id, user_id)
    ).fetchone()
    conn.close()
    return result is not None


def get_liked_posts(user_id, post_ids):
    if not post_ids:
        return set()
    conn = get_connection()
    placeholders = ",".join("?" * len(post_ids))
    rows = conn.execute(
        f"SELECT post_id FROM likes WHERE user_id = ? AND post_id IN ({placeholders})",
        [user_id] + list(post_ids)
    ).fetchall()
    conn.close()
    return {row["post_id"] for row in rows}


def add_notification(user_id, actor_id, notif_type, post_id=None):
    if user_id == actor_id:
        return
    conn = get_connection()
    existing = conn.execute("""
        SELECT id FROM notifications
        WHERE user_id = ? AND actor_id = ? AND type = ? AND post_id IS ?
        AND is_read = 0
    """, (user_id, actor_id, notif_type, post_id)).fetchone()

    if not existing:
        conn.execute("""
            INSERT INTO notifications (user_id, actor_id, type, post_id)
            VALUES (?, ?, ?, ?)
        """, (user_id, actor_id, notif_type, post_id))
        conn.commit()
    conn.close()


def get_notifications(user_id, limit=30):
    conn = get_connection()
    notifs = conn.execute("""
        SELECT notifications.*,
               users.username AS actor_name,
               users.avatar AS actor_avatar
        FROM notifications
        JOIN users ON notifications.actor_id = users.id
        WHERE notifications.user_id = ?
        ORDER BY notifications.created_at DESC
        LIMIT ?
    """, (user_id, limit)).fetchall()
    conn.close()
    return notifs


def get_unread_notifications_count(user_id):
    conn = get_connection()
    result = conn.execute(
        "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = ? AND is_read = 0",
        (user_id,)
    ).fetchone()
    conn.close()
    return result["cnt"] if result else 0


def mark_notifications_read(user_id):
    conn = get_connection()
    conn.execute(
        "UPDATE notifications SET is_read = 1 WHERE user_id = ? AND is_read = 0",
        (user_id,)
    )
    conn.commit()
    conn.close()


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

    reasonable_max = 100
    percentage = min(int((score / reasonable_max) * 100), 100) if score > 0 else 0
    return percentage, common


def get_admin_stats():
    conn = get_connection()
    stats = {}
    stats["users"] = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
    stats["posts"] = conn.execute(
        "SELECT COUNT(*) AS cnt FROM posts WHERE expires_at > DATETIME('now')"
    ).fetchone()["cnt"]
    stats["comments"] = conn.execute("SELECT COUNT(*) AS cnt FROM comments").fetchone()["cnt"]
    stats["messages"] = conn.execute("SELECT COUNT(*) AS cnt FROM messages").fetchone()["cnt"]
    stats["likes"] = conn.execute("SELECT COUNT(*) AS cnt FROM likes").fetchone()["cnt"]
    conn.close()
    return stats


def get_recent_users(limit=10):
    conn = get_connection()
    users = conn.execute(
        "SELECT * FROM users ORDER BY created_at DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return users


def get_recent_posts_admin(limit=10):
    conn = get_connection()
    posts = conn.execute("""
        SELECT posts.*, users.username
        FROM posts
        JOIN users ON posts.user_id = users.id
        ORDER BY posts.created_at DESC
        LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return posts


def get_all_users():
    conn = get_connection()
    users = conn.execute(
        "SELECT * FROM users ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return users


def get_all_posts_admin():
    conn = get_connection()
    posts = conn.execute("""
        SELECT posts.*, users.username,
               COUNT(DISTINCT comments.id) AS comment_count,
               COUNT(DISTINCT likes.id) AS like_count
        FROM posts
        JOIN users ON posts.user_id = users.id
        LEFT JOIN comments ON comments.post_id = posts.id
        LEFT JOIN likes ON likes.post_id = posts.id
        GROUP BY posts.id
        ORDER BY posts.created_at DESC
    """).fetchall()
    conn.close()
    return posts


def admin_delete_user(user_id):
    conn = get_connection()
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()


def admin_delete_post(post_id):
    conn = get_connection()
    conn.execute("DELETE FROM posts WHERE id = ?", (post_id,))
    conn.commit()
    conn.close()


def admin_delete_comment(comment_id):
    conn = get_connection()
    conn.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
    conn.commit()
    conn.close()
