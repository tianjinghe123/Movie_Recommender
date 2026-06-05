"""网络编程：爬取电影数据（TMDB API）"""

import requests
import time
from typing import List, Dict, Optional
from .models import Movie
from .cleaner import clean_title, split_genres

TMDB_BASE = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"

# 内置备用 API Key（建议自行申请替换）
DEFAULT_API_KEY = ""


class TMDBCrawler:
    """TMDB API 爬虫"""

    def __init__(self, api_key: str = ""):
        self.api_key = api_key or DEFAULT_API_KEY
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})

    def _get(self, endpoint: str, params: dict = None) -> Optional[dict]:
        if not self.api_key:
            return None
        params = params or {}
        params["api_key"] = self.api_key
        params["language"] = "zh-CN"
        try:
            resp = self.session.get(f"{TMDB_BASE}{endpoint}", params=params, timeout=15)
            if resp.status_code == 200:
                return resp.json()
            return None
        except Exception:
            return None

    def search_movies(self, query: str, page: int = 1) -> List[dict]:
        """搜索电影"""
        data = self._get("/search/movie", {"query": query, "page": page})
        if data is None:
            return []
        return data.get("results", [])

    def get_movie_detail(self, movie_id: int) -> Optional[dict]:
        """获取电影详情"""
        return self._get(f"/movie/{movie_id}")

    def get_popular_movies(self, page: int = 1) -> List[dict]:
        """获取热门电影"""
        data = self._get("/movie/popular", {"page": page})
        if data is None:
            return []
        return data.get("results", [])

    def get_top_rated_movies(self, page: int = 1) -> List[dict]:
        """获取高分电影"""
        data = self._get("/movie/top_rated", {"page": page})
        if data is None:
            return []
        return data.get("results", [])

    def get_movie_credits(self, movie_id: int) -> Optional[dict]:
        """获取电影演职员信息"""
        return self._get(f"/movie/{movie_id}/credits")

    def raw_to_movie(self, raw: dict) -> Movie:
        """将 TMDB 原始数据转换为 Movie 对象"""
        title = clean_title(raw.get("title", "未知"))
        genres = []
        genre_list = raw.get("genres", [])
        if genre_list and isinstance(genre_list[0], dict):
            genres = [g["name"] for g in genre_list]
        else:
            genre_ids = raw.get("genre_ids", [])
            genres = self._genre_id_to_name(genre_ids)

        director = ""
        credits = self.get_movie_credits(raw.get("id", 0))
        if credits:
            for crew in credits.get("crew", []):
                if crew.get("job") == "Director":
                    director = crew.get("name", "")
                    break

        poster = raw.get("poster_path", "")
        poster_url = f"{TMDB_IMAGE_BASE}{poster}" if poster else ""

        return Movie(
            movie_id=raw.get("id", 0),
            title=title,
            year=int(str(raw.get("release_date", ""))[:4]) if raw.get("release_date") else 0,
            genres=genres,
            director=director,
            rating=raw.get("vote_average", 0.0),
            vote_count=raw.get("vote_count", 0),
            overview=raw.get("overview", ""),
            poster_url=poster_url,
        )

    _GENRE_MAP = {
        28: "动作", 12: "冒险", 16: "动画", 35: "喜剧", 80: "犯罪",
        99: "纪录", 18: "剧情", 10751: "家庭", 14: "奇幻", 36: "历史",
        27: "恐怖", 10402: "音乐", 9648: "悬疑", 10749: "爱情",
        878: "科幻", 10770: "电视电影", 53: "惊悚", 10752: "战争", 37: "西部",
    }

    def _genre_id_to_name(self, ids: List[int]) -> List[str]:
        return [self._GENRE_MAP.get(gid, str(gid)) for gid in ids]

    def crawl_popular(self, pages: int = 3) -> List[Movie]:
        """爬取多页热门电影"""
        movies: List[Movie] = []
        seen: set = set()
        for page in range(1, pages + 1):
            results = self.get_popular_movies(page)
            for raw in results:
                mid = raw.get("id", 0)
                if mid in seen:
                    continue
                seen.add(mid)
                detail = self.get_movie_detail(mid)
                if detail:
                    movies.append(self.raw_to_movie(detail))
                time.sleep(0.25)
        return movies

    def crawl_top_rated(self, pages: int = 3) -> List[Movie]:
        """爬取多页高分电影"""
        movies: List[Movie] = []
        seen: set = set()
        for page in range(1, pages + 1):
            results = self.get_top_rated_movies(page)
            for raw in results:
                mid = raw.get("id", 0)
                if mid in seen:
                    continue
                seen.add(mid)
                detail = self.get_movie_detail(mid)
                if detail:
                    movies.append(self.raw_to_movie(detail))
                time.sleep(0.25)
        return movies
