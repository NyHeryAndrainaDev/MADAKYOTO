import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

SECRET_KEY = os.environ.get("SECRET_KEY", "nakama-secret-key-change-in-production")

DATABASE_PATH = os.path.join(BASE_DIR, "data.db")

UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
MAX_CONTENT_LENGTH = 10 * 1024 * 1024

POST_DURATIONS = {
    "14": 14,
    "30": 30,
}

DEFAULT_POST_DURATION_DAYS = 14

ANIME_LIST = [
    "Attack on Titan",
    "Bleach",
    "Death Note",
    "Demon Slayer",
    "Dragon Ball Z",
    "Fullmetal Alchemist Brotherhood",
    "Hunter x Hunter",
    "Jujutsu Kaisen",
    "My Hero Academia",
    "Naruto",
    "One Piece",
    "Sword Art Online",
    "Tokyo Ghoul",
    "Vinland Saga",
    "Black Clover",
    "Chainsaw Man",
    "Re:Zero",
    "Steins;Gate",
    "Code Geass",
    "Neon Genesis Evangelion",
]

GENRE_LIST = [
    "Action",
    "Adventure",
    "Comedy",
    "Drama",
    "Fantasy",
    "Horror",
    "Isekai",
    "Mecha",
    "Mystery",
    "Psychological",
    "Romance",
    "Sci-Fi",
    "Seinen",
    "Shonen",
    "Shojo",
    "Slice of Life",
    "Supernatural",
    "Thriller",
]

CITY_LIST = [
    "Antananarivo",
    "Antsirabe",
    "Mahajanga",
    "Toamasina",
    "Fianarantsoa",
    "Toliary",
    "Antsiranana",
    "Ambositra",
    "Morondava",
    "Autre",
]

UI = {
    "app_name": "MADAKYOTO",
    "tagline": "Trouve ton nakama",
    "nav_home": "Nakama Feed",
    "nav_explore": "Explorer",
    "nav_profile": "Profil Otaku",
    "nav_messages": "Messages",
    "nav_notifications": "Notifications",
    "nav_logout": "Quitter",
    "nav_login": "Connexion",
    "nav_register": "S'inscrire",
    "post_placeholder": "Partage quelque chose, senpai...",
    "explore_title": "Explorer les Nakamas",
    "match_score": "Score Nakama",
    "match_common": "En commun",
    "profile_waifu": "Waifu",
    "profile_husbando": "Husbando",
    "profile_city": "Ville",
    "profile_bio": "Bio",
    "profile_animes": "Animes favoris",
    "profile_genres": "Genres favoris",
    "messages_title": "Messages Prives",
    "send_button": "Envoyer",
    "post_button": "Poster",
    "login_title": "Connexion - Senpai",
    "register_title": "Rejoindre les Nakamas",
    "notifications_title": "Notifications",
}

TIMEZONE_OFFSET = 3