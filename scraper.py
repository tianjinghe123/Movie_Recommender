import requests
import time
import re
from typing import List, Dict, Tuple, Optional
from models.movie import Movie

TMDB_BASE = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"
DEFAULT_API_KEY = "2cb26803c0100dce35eefe1384de4aa4"


# ==========================================
# 正则表达式清洗与提取函数
# ==========================================

def clean_title(title: str) -> str:
    """使用正则表达式清洗电影标题，去除特殊字符和多余空格"""
    title = re.sub(r"\s+", " ", title.strip())
    title = re.sub(r"[<>:\"/\\|?*]", "", title)
    return title


def extract_year(text: str) -> Optional[int]:
    """使用正则表达式从文本中提取四位数字年份 (1900-2030)"""
    m = re.search(r"\b(19|20)\d{2}\b", text)
    if m:
        year = int(m.group())
        if 1900 <= year <= 2030:
            return year
    return None


def split_genres(genre_str: str) -> List[str]:
    """使用正则表达式分割电影类别标签"""
    genres = re.split(r"[/,，、\|\s]+", genre_str.strip())
    return [g.strip() for g in genres if g.strip()]


class TMDBCrawler:
    """TMDB API 网络爬虫与数据提取类"""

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
            resp = self.session.get(
                f"{TMDB_BASE}{endpoint}", params=params, timeout=12
            )
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code == 429:
                time.sleep(1.5)
                return self._get(endpoint, params)
            return None
        except Exception:
            return None

    def _fetch_director_and_actors(self, movie_id: int) -> Tuple[str, str]:
        """获取指定电影的导演和前 5 位主演名单"""
        credits = self._get(f"/movie/{movie_id}/credits")
        director = ""
        actors = []
        if credits:
            # 1. 查找导演
            for crew in credits.get("crew", []):
                if crew.get("job") == "Director":
                    director = crew.get("name", "")
                    break
            # 2. 获取前 5 位演员
            cast = credits.get("cast", [])[:5]
            actors = [c.get("name", "") for c in cast if c.get("name")]
            
        return director, ",".join(actors)

    def enrich_movies(self, movie_ids: List[int]) -> List[dict]:
        """批量获取指定 TMDB ID 的电影详细资料 (包括简介、海报、导演、演员)"""
        enriched_data = []
        print(f"\n开始通过 TMDB API 抓取 {len(movie_ids)} 部热门电影详情...")
        for i, mid in enumerate(movie_ids):
            detail = self._get(f"/movie/{mid}")
            if not detail:
                time.sleep(0.25)
                continue

            poster = detail.get("poster_path", "")
            poster_url = f"{TMDB_IMAGE_BASE}{poster}" if poster else ""
            overview = detail.get("overview", "")
            
            # 获取演职员信息
            director, actors = self._fetch_director_and_actors(mid)

            enriched_data.append({
                "movie_id": mid,
                "director": director,
                "actors": actors,
                "overview": overview,
                "poster_url": poster_url
            })

            if (i + 1) % 20 == 0 or i == len(movie_ids) - 1:
                print(f"  已抓取 {i+1}/{len(movie_ids)} 部电影详细信息")
            time.sleep(0.25)

        return enriched_data

    def fetch_single_movie(self, movie_id: int) -> Optional[dict]:
        """获取单个 TMDB ID 的电影详细资料"""
        detail = self._get(f"/movie/{movie_id}")
        if not detail:
            return None
        poster = detail.get("poster_path", "")
        poster_url = f"{TMDB_IMAGE_BASE}{poster}" if poster else ""
        overview = detail.get("overview", "")
        
        # 获取演职员信息
        director, actors = self._fetch_director_and_actors(movie_id)
        return {
            "movie_id": movie_id,
            "director": director,
            "actors": actors,
            "overview": overview,
            "poster_url": poster_url
        }
