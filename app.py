import os
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, g, jsonify
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from PIL import Image
import database as db
from config import (
    SECRET_KEY, POST_DURATIONS, DEFAULT_POST_DURATION_DAYS,
    ANIME_LIST, GENRE_LIST, CITY_LIST, UI,
    UPLOAD_FOLDER, ALLOWED_EXTENSIONS, MAX_CONTENT_LENGTH
)

app = Flask(__name__)
from database import to_local
@app.template_filter('localtime')
def localtime_filter(dt_str):
    return to_local(dt_str)
app.secret_key = SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_avatar(file, user_id):
    final_name = f"avatar_{user_id}.jpg"
    final_path = os.path.join(UPLOAD_FOLDER, final_name)

    img = Image.open(file)
    img = img.convert("RGB")
    img.thumbnail((256, 256))

    quality = 85
    while quality >= 30:
        img.save(final_path, "JPEG", quality=quality, optimize=True)
        size = os.path.getsize(final_path)
        if size <= 1 * 1024 * 1024:
            break
        quality -= 10

    return final_name


@app.before_request
def load_logged_in_user():
    user_id = session.get("user_id")
    if user_id is None:
        g.user = None
        g.unread_count = 0
        g.notif_count = 0
    else:
        g.user = db.get_user_by_id(user_id)
        g.unread_count = db.get_unread_count(user_id)
        g.notif_count = db.get_unread_notifications_count(user_id)


def login_required(view):
    from functools import wraps
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Connecte-toi d'abord, senpai.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    from functools import wraps
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("login"))
        if not g.user["is_admin"]:
            flash("Acces interdit.", "error")
            return redirect(url_for("home"))
        return view(*args, **kwargs)
    return wrapped


@app.context_processor
def inject_ui():
    return {"UI": UI}


@app.route("/")
def index():
    if g.user is None:
        return redirect(url_for("login"))
    return redirect(url_for("home"))


@app.route("/home", methods=["GET", "POST"])
@login_required
def home():
    if request.method == "POST":
        content = request.form.get("content", "").strip()
        duration = request.form.get("duration", str(DEFAULT_POST_DURATION_DAYS))

        if not content:
            flash("Le post ne peut pas etre vide.", "error")
        elif len(content) > 500:
            flash("Maximum 500 caracteres.", "error")
        elif duration not in POST_DURATIONS:
            flash("Duree invalide.", "error")
        else:
            db.create_post(g.user["id"], content, POST_DURATIONS[duration])
            flash("Post publie !", "success")
        return redirect(url_for("home"))

    posts = db.get_all_active_posts()
    post_ids = [p["id"] for p in posts]
    liked_set = db.get_liked_posts(g.user["id"], post_ids)

    return render_template(
        "home.html",
        posts=posts,
        liked_set=liked_set,
        durations=POST_DURATIONS,
        default_duration=str(DEFAULT_POST_DURATION_DAYS)
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(url_for("home"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Remplis tous les champs.", "error")
        else:
            user = db.get_user_by_username(username)
            if user is None or not check_password_hash(user["password_hash"], password):
                flash("Identifiants incorrects.", "error")
            else:
                session.clear()
                session["user_id"] = user["id"]
                flash(f"Bienvenue, {user['username']} !", "success")
                return redirect(url_for("home"))

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user is not None:
        return redirect(url_for("home"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        error = None

        if not username or not password:
            error = "Remplis tous les champs."
        elif len(username) < 3 or len(username) > 30:
            error = "Le username doit faire entre 3 et 30 caracteres."
        elif len(password) < 6:
            error = "Mot de passe trop court (min 6 caracteres)."
        elif password != confirm:
            error = "Les mots de passe ne correspondent pas."
        elif db.get_user_by_username(username) is not None:
            error = "Ce username est deja pris."

        if error:
            flash(error, "error")
        else:
            hashed = generate_password_hash(password)
            db.create_user(username, hashed)
            flash("Compte cree ! Connecte-toi maintenant.", "success")
            return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("A bientot, nakama !", "info")
    return redirect(url_for("login"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile_edit():
    if request.method == "POST":
        bio = request.form.get("bio", "").strip()[:300]
        city = request.form.get("city", "").strip()
        waifu = request.form.get("waifu", "").strip()[:100]
        husbando = request.form.get("husbando", "").strip()[:100]
        animes_custom = request.form.get("animes_custom", "").strip()[:200]
        genres_custom = request.form.get("genres_custom", "").strip()[:200]
        selected_animes = request.form.getlist("animes")
        selected_genres = request.form.getlist("genres")
        valid_animes = [a for a in selected_animes if a in ANIME_LIST]
        valid_genres = [genre for genre in selected_genres if genre in GENRE_LIST]

        db.update_profile(
            user_id=g.user["id"],
            bio=bio,
            city=city,
            waifu=waifu,
            husbando=husbando,
            animes=",".join(valid_animes),
            genres=",".join(valid_genres),
            animes_custom=animes_custom,
            genres_custom=genres_custom
        )

        avatar_file = request.files.get("avatar")
        if avatar_file and avatar_file.filename and allowed_file(avatar_file.filename):
            try:
                filename = save_avatar(avatar_file, g.user["id"])
                db.update_avatar(g.user["id"], filename)
            except Exception:
                flash("Erreur lors de l'upload de l'avatar.", "error")

        flash("Profil mis a jour !", "success")
        return redirect(url_for("profile_view", username=g.user["username"]))

    current_animes = [x.strip() for x in (g.user["animes"] or "").split(",") if x.strip()]
    current_genres = [x.strip() for x in (g.user["genres"] or "").split(",") if x.strip()]

    return render_template(
        "profile_edit.html",
        anime_list=ANIME_LIST,
        genre_list=GENRE_LIST,
        city_list=CITY_LIST,
        current_animes=current_animes,
        current_genres=current_genres
    )


@app.route("/u/<username>")
@login_required
def profile_view(username):
    target = db.get_user_by_username(username)
    if target is None:
        flash("Utilisateur introuvable.", "error")
        return redirect(url_for("home"))

    posts = db.get_posts_by_user(target["id"])
    post_ids = [p["id"] for p in posts]
    liked_set = db.get_liked_posts(g.user["id"], post_ids)
    is_own_profile = (g.user["id"] == target["id"])
    match_score = None
    match_common = []

    if not is_own_profile:
        match_score, match_common = db.compute_match_score(g.user, target)

    target_animes = [x.strip() for x in (target["animes"] or "").split(",") if x.strip()]
    target_genres = [x.strip() for x in (target["genres"] or "").split(",") if x.strip()]

    return render_template(
        "profile.html",
        target=target,
        posts=posts,
        liked_set=liked_set,
        is_own_profile=is_own_profile,
        match_score=match_score,
        match_common=match_common,
        target_animes=target_animes,
        target_genres=target_genres
    )


@app.route("/post/<int:post_id>", methods=["GET", "POST"])
@login_required
def post_detail(post_id):
    post = db.get_post_by_id(post_id)
    if post is None:
        flash("Post introuvable ou expire.", "error")
        return redirect(url_for("home"))

    if request.method == "POST":
        content = request.form.get("content", "").strip()
        if not content:
            flash("Commentaire vide.", "error")
        elif len(content) > 300:
            flash("Commentaire trop long (max 300 caracteres).", "error")
        else:
            db.add_comment(post_id, g.user["id"], content)
            db.add_notification(
                user_id=post["user_id"],
                actor_id=g.user["id"],
                notif_type="comment",
                post_id=post_id
            )
            flash("Commentaire ajoute !", "success")
        return redirect(url_for("post_detail", post_id=post_id))

    comments = db.get_comments(post_id)
    liked = db.user_liked_post(post_id, g.user["id"])
    return render_template(
        "post_detail.html",
        post=post,
        comments=comments,
        liked=liked
    )


@app.route("/like/<int:post_id>", methods=["POST"])
@login_required
def like_post(post_id):
    post = db.get_post_by_id(post_id)
    if post is None:
        return jsonify({"error": "Post introuvable"}), 404

    liked, like_count = db.toggle_like(post_id, g.user["id"])

    if liked:
        db.add_notification(
            user_id=post["user_id"],
            actor_id=g.user["id"],
            notif_type="like",
            post_id=post_id
        )

    return jsonify({"liked": liked, "like_count": like_count})


@app.route("/explore")
@login_required
def explore():
    anime_query = request.args.get("anime", "").strip()
    genre_query = request.args.get("genre", "").strip()
    city_query = request.args.get("city", "").strip()

    users_with_score = []
    searched = any([anime_query, genre_query, city_query])

    if searched:
        raw_users = db.search_users(anime_query, genre_query, city_query, g.user["id"])
        for u in raw_users:
            score, _ = db.compute_match_score(g.user, u)
            users_with_score.append((u, score))
        users_with_score.sort(key=lambda x: x[1], reverse=True)

    return render_template(
        "explore.html",
        users_with_score=users_with_score,
        searched=searched,
        anime_query=anime_query,
        genre_query=genre_query,
        city_query=city_query,
        anime_list=ANIME_LIST,
        genre_list=GENRE_LIST,
        city_list=CITY_LIST
    )


@app.route("/messages")
@login_required
def messages_inbox():
    inbox = db.get_inbox(g.user["id"])
    return render_template("messages.html", inbox=inbox)


@app.route("/messages/<int:other_id>", methods=["GET", "POST"])
@login_required
def conversation(other_id):
    other = db.get_user_by_id(other_id)
    if other is None:
        flash("Utilisateur introuvable.", "error")
        return redirect(url_for("messages_inbox"))

    if request.method == "POST":
        content = request.form.get("content", "").strip()
        if not content:
            flash("Message vide.", "error")
        elif len(content) > 1000:
            flash("Message trop long (max 1000 caracteres).", "error")
        else:
            db.send_message(g.user["id"], other_id, content)
            db.add_notification(
                user_id=other_id,
                actor_id=g.user["id"],
                notif_type="message",
                post_id=None
            )
        return redirect(url_for("conversation", other_id=other_id))

    db.mark_messages_read(other_id, g.user["id"])
    conv = db.get_conversation(g.user["id"], other_id)

    return render_template(
        "conversation.html",
        other=other,
        conversation=conv,
        current_user_id=g.user["id"]
    )


@app.route("/notifications")
@login_required
def notifications():
    notifs = db.get_notifications(g.user["id"])
    db.mark_notifications_read(g.user["id"])
    return render_template("notifications.html", notifs=notifs)


@app.route("/admin")
@admin_required
def admin_dashboard():
    stats = db.get_admin_stats()
    recent_users = db.get_recent_users(10)
    recent_posts = db.get_recent_posts_admin(10)
    return render_template(
        "admin/dashboard.html",
        stats=stats,
        recent_users=recent_users,
        recent_posts=recent_posts
    )


@app.route("/admin/users")
@admin_required
def admin_users():
    users = db.get_all_users()
    return render_template("admin/users.html", users=users)


@app.route("/admin/delete/user/<int:user_id>", methods=["POST"])
@admin_required
def admin_delete_user(user_id):
    if user_id == g.user["id"]:
        flash("Tu ne peux pas supprimer ton propre compte.", "error")
        return redirect(url_for("admin_users"))
    db.admin_delete_user(user_id)
    flash("Utilisateur supprime.", "success")
    return redirect(url_for("admin_users"))


@app.route("/admin/posts")
@admin_required
def admin_posts():
    posts = db.get_all_posts_admin()
    return render_template("admin/posts.html", posts=posts)


@app.route("/admin/delete/post/<int:post_id>", methods=["POST"])
@admin_required
def admin_delete_post(post_id):
    db.admin_delete_post(post_id)
    flash("Post supprime.", "success")
    return redirect(url_for("admin_posts"))


@app.route("/admin/delete/comment/<int:comment_id>", methods=["POST"])
@admin_required
def admin_delete_comment(comment_id):
    db.admin_delete_comment(comment_id)
    flash("Commentaire supprime.", "success")
    return redirect(url_for("admin_posts"))

@app.errorhandler(413)
def too_large(e):
    flash("Photo trop lourde. Maximum 10 MB accepté.", "error")
    return redirect(url_for("profile_edit"))    


if __name__ == "__main__":
    db.init_db()
    db.clean_expired_posts()
    app.run(debug=False, host="0.0.0.0", port=5000)
