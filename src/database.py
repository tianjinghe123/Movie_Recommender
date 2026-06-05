"""SQLite 存储电影与评分数据"""

import sqlite3
import os
from typing import List, Dict, Optional
from .models import Movie, User

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
DB_PATH = os.path.join(DB_DIR, "movies.db")


def get_conn() -> sqlite3.Connection:
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    conn = get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS movies (
            movie_id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            year INTEGER,
            genres TEXT DEFAULT '',
            director TEXT DEFAULT '',
            rating REAL DEFAULT 0.0,
            vote_count INTEGER DEFAULT 0,
            overview TEXT DEFAULT '',
            poster_url TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS ratings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            movie_id INTEGER NOT NULL,
            score REAL NOT NULL CHECK(score >= 0 AND score <= 10),
            FOREIGN KEY (user_id) REFERENCES users(user_id),
            FOREIGN KEY (movie_id) REFERENCES movies(movie_id),
            UNIQUE(user_id, movie_id)
        );
    """)
    conn.commit()
    conn.close()


def insert_movie(movie: Movie) -> None:
    conn = get_conn()
    conn.execute(
        """INSERT OR REPLACE INTO movies
           (movie_id, title, year, genres, director, rating, vote_count, overview, poster_url)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            movie.movie_id, movie.title, movie.year,
            ",".join(movie.genres), movie.director,
            movie.rating, movie.vote_count, movie.overview, movie.poster_url,
        ),
    )
    conn.commit()
    conn.close()


def get_all_movies() -> Dict[int, Movie]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM movies").fetchall()
    conn.close()
    movies = {}
    for row in rows:
        d = dict(row)
        movies[d["movie_id"]] = Movie.from_dict(d)
    return movies


def get_movie_by_id(movie_id: int) -> Optional[Movie]:
    conn = get_conn()
    row = conn.execute("SELECT * FROM movies WHERE movie_id = ?", (movie_id,)).fetchone()
    conn.close()
    if row:
        return Movie.from_dict(dict(row))
    return None


def get_movies_by_genre(genre: str) -> List[Movie]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM movies WHERE genres LIKE ?", (f"%{genre}%",)).fetchall()
    conn.close()
    return [Movie.from_dict(dict(row)) for row in rows]


def insert_user(user: User) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT OR REPLACE INTO users (user_id, username) VALUES (?, ?)",
        (user.user_id, user.username),
    )
    conn.commit()
    conn.close()


def get_all_users() -> Dict[int, User]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM users").fetchall()
    conn.close()
    users = {}
    for row in rows:
        d = dict(row)
        users[d["user_id"]] = User(user_id=d["user_id"], username=d["username"])
    return users


def save_rating(user_id: int, movie_id: int, score: float) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT OR REPLACE INTO ratings (user_id, movie_id, score) VALUES (?, ?, ?)",
        (user_id, movie_id, score),
    )
    conn.commit()
    conn.close()


def load_ratings_for_user(user: User) -> None:
    conn = get_conn()
    rows = conn.execute(
        "SELECT movie_id, score FROM ratings WHERE user_id = ?", (user.user_id,)
    ).fetchall()
    conn.close()
    for row in rows:
        user._ratings[row["movie_id"]] = row["score"]


def get_all_ratings() -> List[Dict]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM ratings").fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_movie_count() -> int:
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM movies").fetchone()[0]
    conn.close()
    return count


def get_user_count() -> int:
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    conn.close()
    return count
