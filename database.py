import sqlite3
import os
import re
from typing import List, Dict, Tuple, Optional
from models.movie import Movie
from models.user import User
from models.rating import Rating

DB_DIR = os.path.join(os.path.dirname(__file__), "database")
DB_PATH = os.path.join(DB_DIR, "movie.db")


def get_conn() -> sqlite3.Connection:
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """初始化数据库表"""
    conn = get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS movies (
            movie_id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            genre TEXT DEFAULT '',
            rating REAL DEFAULT 0.0,
            year INTEGER,
            director TEXT DEFAULT '',
            actors TEXT DEFAULT '',
            overview TEXT DEFAULT '',
            poster_url TEXT DEFAULT '',
            vote_count INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS ratings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            movie_id INTEGER NOT NULL,
            score REAL NOT NULL CHECK(score >= 0 AND score <= 10),
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
            FOREIGN KEY (movie_id) REFERENCES movies(movie_id) ON DELETE CASCADE,
            UNIQUE(user_id, movie_id)
        );
    """)
    conn.commit()
    conn.close()


# ==========================================
# MOVIE 表 CRUD 操作
# ==========================================

def insert_movie(movie: Movie) -> None:
    conn = get_conn()
    conn.execute(
        """INSERT OR REPLACE INTO movies
           (movie_id, title, genre, rating, year, director, actors, overview, poster_url, vote_count)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            movie.movie_id, movie.title, movie.genre,
            movie.rating, movie.year, movie.director, movie.actors,
            movie.overview, movie.poster_url, movie.vote_count
        ),
    )
    conn.commit()
    conn.close()


def update_movie(movie: Movie) -> None:
    conn = get_conn()
    conn.execute(
        """UPDATE movies SET 
           title = ?, genre = ?, rating = ?, year = ?, director = ?, 
           actors = ?, overview = ?, poster_url = ?, vote_count = ?
           WHERE movie_id = ?""",
        (
            movie.title, movie.genre, movie.rating, movie.year, movie.director,
            movie.actors, movie.overview, movie.poster_url, movie.vote_count,
            movie.movie_id
        ),
    )
    conn.commit()
    conn.close()


def delete_movie(movie_id: int) -> None:
    conn = get_conn()
    conn.execute("DELETE FROM movies WHERE movie_id = ?", (movie_id,))
    conn.commit()
    conn.close()


def get_movie_by_id(movie_id: int) -> Optional[Movie]:
    conn = get_conn()
    row = conn.execute("SELECT * FROM movies WHERE movie_id = ?", (movie_id,)).fetchone()
    conn.close()
    if row:
        d = dict(row)
        return Movie(
            movie_id=d["movie_id"], title=d["title"], genre=d["genre"],
            rating=d["rating"], year=d["year"], director=d["director"],
            actors=d["actors"], overview=d["overview"], poster_url=d["poster_url"],
            vote_count=d["vote_count"]
        )
    return None


def get_all_movies() -> Dict[int, Movie]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM movies").fetchall()
    conn.close()
    movies = {}
    for row in rows:
        d = dict(row)
        movies[d["movie_id"]] = Movie(
            movie_id=d["movie_id"], title=d["title"], genre=d["genre"],
            rating=d["rating"], year=d["year"], director=d["director"],
            actors=d["actors"], overview=d["overview"], poster_url=d["poster_url"],
            vote_count=d["vote_count"]
        )
    return movies


def get_movies_paginated(
    page: int,
    per_page: int,
    search_query: str = "",
    genre_filter: str = ""
) -> Tuple[List[Movie], int]:
    """带有搜索、筛选和分页功能的电影列表查询"""
    conn = get_conn()
    where_clauses = []
    params = []
    
    if search_query:
        where_clauses.append("title LIKE ?")
        params.append(f"%{search_query}%")
        
    if genre_filter:
        where_clauses.append("genre LIKE ?")
        params.append(f"%{genre_filter}%")
        
    where_str = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    
    # 获取符合条件的总数
    count_sql = f"SELECT COUNT(*) FROM movies {where_str}"
    total_count = conn.execute(count_sql, params).fetchone()[0]
    
    # 分页查询
    limit_sql = f"SELECT * FROM movies {where_str} ORDER BY rating DESC, vote_count DESC LIMIT ? OFFSET ?"
    params.extend([per_page, (page - 1) * per_page])
    rows = conn.execute(limit_sql, params).fetchall()
    conn.close()
    
    movies = []
    for row in rows:
        d = dict(row)
        movies.append(Movie(
            movie_id=d["movie_id"], title=d["title"], genre=d["genre"],
            rating=d["rating"], year=d["year"], director=d["director"],
            actors=d["actors"], overview=d["overview"], poster_url=d["poster_url"],
            vote_count=d["vote_count"]
        ))
    return movies, total_count


# ==========================================
# USER 表 CRUD 操作
# ==========================================

def insert_user(user: User) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT OR REPLACE INTO users (user_id, username) VALUES (?, ?)",
        (user.user_id, user.username),
    )
    conn.commit()
    conn.close()


def update_user(user: User) -> None:
    conn = get_conn()
    conn.execute(
        "UPDATE users SET username = ? WHERE user_id = ?",
        (user.username, user.user_id),
    )
    conn.commit()
    conn.close()


def delete_user(user_id: int) -> None:
    conn = get_conn()
    conn.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()


def get_user_by_id(user_id: int) -> Optional[User]:
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()
    if row:
        return User(user_id=row["user_id"], username=row["username"])
    return None


def get_all_users() -> Dict[int, User]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM users").fetchall()
    conn.close()
    users = {}
    for row in rows:
        d = dict(row)
        users[d["user_id"]] = User(user_id=d["user_id"], username=d["username"])
    return users


def get_users_paginated(page: int, per_page: int, search_query: str = "") -> Tuple[List[User], int]:
    conn = get_conn()
    where_str = ""
    params = []
    if search_query:
        where_str = "WHERE username LIKE ? OR user_id = ?"
        params.extend([f"%{search_query}%", search_query])
        
    total_count = conn.execute(f"SELECT COUNT(*) FROM users {where_str}", params).fetchone()[0]
    
    sql = f"SELECT * FROM users {where_str} LIMIT ? OFFSET ?"
    params.extend([per_page, (page - 1) * per_page])
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    
    users = []
    for row in rows:
        users.append(User(user_id=row["user_id"], username=row["username"]))
    return users, total_count


# ==========================================
# RATING 表 CRUD 操作
# ==========================================

def save_rating(user_id: int, movie_id: int, score: float) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT OR REPLACE INTO ratings (user_id, movie_id, score) VALUES (?, ?, ?)",
        (user_id, movie_id, score),
    )
    conn.commit()
    conn.close()


def delete_rating(user_id: int, movie_id: int) -> None:
    conn = get_conn()
    conn.execute(
        "DELETE FROM ratings WHERE user_id = ? AND movie_id = ?",
        (user_id, movie_id),
    )
    conn.commit()
    conn.close()


def get_all_ratings() -> List[Dict]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM ratings").fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_ratings_paginated(page: int, per_page: int, search_query: str = "") -> Tuple[List[Dict], int]:
    """管理后台专用的打分分页查询"""
    conn = get_conn()
    where_str = ""
    params = []
    if search_query:
        where_str = "WHERE user_id = ? OR movie_id = ?"
        params.extend([search_query, search_query])
        
    total_count = conn.execute(f"SELECT COUNT(*) FROM ratings {where_str}", params).fetchone()[0]
    
    sql = f"""
        SELECT r.id, r.user_id, r.movie_id, r.score, m.title as movie_title
        FROM ratings r
        JOIN movies m ON r.movie_id = m.movie_id
        {where_str}
        ORDER BY r.id DESC
        LIMIT ? OFFSET ?
    """
    params.extend([per_page, (page - 1) * per_page])
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(row) for row in rows], total_count


def load_all_ratings(users: Dict[int, User]) -> None:
    """高性能一次性载入所有用户的评分列表"""
    conn = get_conn()
    rows = conn.execute("SELECT user_id, movie_id, score FROM ratings").fetchall()
    conn.close()
    for row in rows:
        uid = row["user_id"]
        mid = row["movie_id"]
        score = row["score"]
        if uid in users:
            users[uid]._ratings[mid] = score


# ==========================================
# 辅助统计接口
# ==========================================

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


def get_rating_count() -> int:
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM ratings").fetchone()[0]
    conn.close()
    return count


# ==========================================
# MOVIELENS 原始数据批量导入
# ==========================================

def import_movielens_data() -> None:
    """解析 MovieLens 电影和用户交互评分，批量灌入 SQLite 数据库"""
    import pandas as pd
    import numpy as np

    base_proj_dir = os.path.dirname(__file__)
    ml_dir = os.path.join(base_proj_dir, "ml-latest-small", "ml-latest-small")
    links_path = os.path.join(ml_dir, "links.csv")
    movies_path = os.path.join(ml_dir, "movies.csv")
    ratings_path = os.path.join(ml_dir, "ratings.csv")

    if not (os.path.exists(links_path) and os.path.exists(movies_path) and os.path.exists(ratings_path)):
        print("MovieLens 数据文件未找到，跳过导入。")
        return

    print("正在加载 MovieLens CSV 文件...")
    links_df = pd.read_csv(links_path)
    movies_df = pd.read_csv(movies_path)
    ratings_df = pd.read_csv(ratings_path)

    # 1. 过滤清洗 links
    links_df = links_df.dropna(subset=['tmdbId'])
    links_df['tmdbId'] = links_df['tmdbId'].astype(int)
    links_df = links_df.drop_duplicates(subset=['tmdbId'])

    # 2. 聚合评分数据 (转换评分到 0-10 分制)
    print("正在计算电影的打分均值与总数...")
    rating_stats = ratings_df.groupby('movieId')['rating'].agg(['mean', 'count']).reset_index()
    rating_stats['mean'] = (rating_stats['mean'] * 2).round(2)
    rating_stats.rename(columns={'mean': 'avg_rating', 'count': 'vote_count'}, inplace=True)

    # 合并 movies, links 以及评分统计
    merged_movies = pd.merge(movies_df, links_df, on='movieId', how='inner')
    merged_movies = pd.merge(merged_movies, rating_stats, on='movieId', how='left')
    merged_movies['avg_rating'] = merged_movies['avg_rating'].fillna(0.0)
    merged_movies['vote_count'] = merged_movies['vote_count'].fillna(0).astype(int)

    # 3. 翻译类别 (英文 -> 中文)
    GENRE_MAP = {
        'Action': '动作', 'Adventure': '冒险', 'Animation': '动画',
        'Children': '儿童', 'Comedy': '喜剧', 'Crime': '犯罪',
        'Documentary': '纪录', 'Drama': '剧情', 'Fantasy': '奇幻',
        'Film-Noir': '黑色电影', 'Horror': '恐怖', 'Musical': '音乐',
        'Mystery': '悬疑', 'Romance': '爱情', 'Sci-Fi': '科幻',
        'Thriller': '惊悚', 'War': '战争', 'Western': '西部',
        'IMAX': 'IMAX', '(no genres listed)': '无类型'
    }

    def clean_ml_title_year(title_str):
        # 匹配标题和年份，例如 "Toy Story (1995)"
        m = re.search(r"(.+)\s\((\d{4})\)\s*$", title_str.strip())
        if m:
            title = m.group(1).strip()
            year = int(m.group(2))
        else:
            title = title_str.strip()
            year = 0
        title = re.sub(r"\s+", " ", title)
        title = re.sub(r"[<>:\"/\\|?*]", "", title)
        return pd.Series([title, year])

    def clean_ml_genres(genres_str):
        if pd.isna(genres_str) or not genres_str:
            return '无类型'
        genres = genres_str.split('|')
        cn_genres = [GENRE_MAP.get(g.strip(), g.strip()) for g in genres]
        return ','.join(cn_genres)

    print("正在解析电影标题、年份与类别...")
    parsed_title_year = merged_movies['title'].apply(clean_ml_title_year)
    merged_movies['clean_title'] = parsed_title_year[0]
    merged_movies['year'] = parsed_title_year[1]
    merged_movies['clean_genre'] = merged_movies['genres'].apply(clean_ml_genres)

    # 4. 匹配 ratings 并过滤
    print("正在匹配评分与 TMDB ID...")
    ratings_merged = pd.merge(ratings_df, links_df[['movieId', 'tmdbId']], on='movieId', how='inner')
    ratings_merged = ratings_merged.drop_duplicates(subset=['userId', 'tmdbId'])
    ratings_merged['rating'] = (ratings_merged['rating'] * 2).round(1)

    unique_users = ratings_merged['userId'].unique()

    # 5. 安全清空旧数据并导入新数据 (使用事务)
    print("正在清空旧数据并写入新数据到 SQLite...")
    conn = get_conn()
    conn.execute("PRAGMA synchronous = OFF")
    conn.execute("PRAGMA journal_mode = MEMORY")

    # 清空
    conn.execute("DELETE FROM ratings")
    conn.execute("DELETE FROM users")
    conn.execute("DELETE FROM movies")

    # 插入 movies
    print(f"导入电影库 ({len(merged_movies)} 部)...")
    movie_tuples = []
    for idx, row in merged_movies.iterrows():
        movie_tuples.append((
            int(row['tmdbId']),
            str(row['clean_title']),
            str(row['clean_genre']),
            float(row['avg_rating']),
            int(row['year']),
            "",  # director
            "",  # actors
            "",  # overview
            "",  # poster_url
            int(row['vote_count'])
        ))
    conn.executemany(
        """INSERT INTO movies 
           (movie_id, title, genre, rating, year, director, actors, overview, poster_url, vote_count)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        movie_tuples
    )

    # 插入 users
    print(f"导入用户列表 ({len(unique_users)} 人)...")
    user_tuples = [(int(uid), f"用户{uid}") for uid in unique_users]
    conn.executemany(
        "INSERT INTO users (user_id, username) VALUES (?, ?)",
        user_tuples
    )

    # 插入 ratings
    print(f"导入评分记录 ({len(ratings_merged)} 条)...")
    rating_tuples = []
    for idx, row in ratings_merged.iterrows():
        rating_tuples.append((
            int(row['userId']),
            int(row['tmdbId']),
            float(row['rating'])
        ))
    conn.executemany(
        "INSERT INTO ratings (user_id, movie_id, score) VALUES (?, ?, ?)",
        rating_tuples
    )

    conn.commit()
    conn.close()
    print("MovieLens 数据批量导入数据库成功！")
