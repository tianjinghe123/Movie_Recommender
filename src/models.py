"""OOP 设计：Movie 类、User 类、Recommender 类"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional


@dataclass
class Movie:
    """电影类：封装电影基本信息"""
    movie_id: int
    title: str
    year: int
    genres: List[str] = field(default_factory=list)
    director: str = ""
    rating: float = 0.0
    vote_count: int = 0
    overview: str = ""
    poster_url: str = ""

    def to_dict(self) -> dict:
        return {
            "movie_id": self.movie_id,
            "title": self.title,
            "year": self.year,
            "genres": ",".join(self.genres),
            "director": self.director,
            "rating": self.rating,
            "vote_count": self.vote_count,
            "overview": self.overview,
            "poster_url": self.poster_url,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Movie":
        genres = d.get("genres", "")
        if isinstance(genres, str):
            genres = [g.strip() for g in genres.split(",") if g.strip()]
        return cls(
            movie_id=d["movie_id"],
            title=d["title"],
            year=d.get("year", 0),
            genres=genres,
            director=d.get("director", ""),
            rating=d.get("rating", 0.0),
            vote_count=d.get("vote_count", 0),
            overview=d.get("overview", ""),
            poster_url=d.get("poster_url", ""),
        )


@dataclass
class User:
    """用户类：管理用户信息和评分记录"""
    user_id: int
    username: str
    _ratings: Dict[int, float] = field(default_factory=dict, repr=False)

    def add_rating(self, movie_id: int, score: float) -> None:
        """添加或更新对电影的评分 (0-10)"""
        if not (0 <= score <= 10):
            raise ValueError("评分必须在 0-10 之间")
        self._ratings[movie_id] = score

    def get_rating(self, movie_id: int) -> Optional[float]:
        """获取对指定电影的评分"""
        return self._ratings.get(movie_id)

    @property
    def ratings(self) -> Dict[int, float]:
        return dict(self._ratings)

    @property
    def rated_count(self) -> int:
        return len(self._ratings)

    def get_top_rated(self, n: int = 5) -> List[int]:
        """返回评分最高的 n 部电影 ID"""
        sorted_items = sorted(self._ratings.items(), key=lambda x: x[1], reverse=True)
        return [movie_id for movie_id, _ in sorted_items[:n]]

    def get_favorite_genres(self, movies: Dict[int, "Movie"]) -> List[tuple]:
        """根据高评分电影分析偏好类型"""
        genre_scores: Dict[str, float] = {}
        genre_counts: Dict[str, int] = {}
        for movie_id, score in self._ratings.items():
            if score >= 6.0 and movie_id in movies:
                for genre in movies[movie_id].genres:
                    genre_scores[genre] = genre_scores.get(genre, 0.0) + score
                    genre_counts[genre] = genre_counts.get(genre, 0) + 1
        result = [
            (genre, round(genre_scores[genre] / genre_counts[genre], 1))
            for genre in genre_scores
        ]
        result.sort(key=lambda x: x[1], reverse=True)
        return result


@dataclass
class Recommender:
    """推荐器类：封装推荐算法"""
    _movies: Dict[int, Movie] = field(default_factory=dict, repr=False)
    _users: Dict[int, User] = field(default_factory=dict, repr=False)

    def add_movie(self, movie: Movie) -> None:
        self._movies[movie.movie_id] = movie

    def add_user(self, user: User) -> None:
        self._users[user.user_id] = user

    def get_movie(self, movie_id: int) -> Optional[Movie]:
        return self._movies.get(movie_id)

    def get_user(self, user_id: int) -> Optional[User]:
        return self._users.get(user_id)

    @property
    def movies(self) -> Dict[int, Movie]:
        return dict(self._movies)

    @property
    def users(self) -> Dict[int, User]:
        return dict(self._users)
