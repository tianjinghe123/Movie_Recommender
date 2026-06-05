"""网络编程：爬取电影数据（TMDB API 批量爬虫，目标 10,000+ 部）"""

import requests
import time
from typing import List, Dict, Optional
from .models import Movie
from .cleaner import clean_title

TMDB_BASE = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"

# 用户自行申请 TMDB API Key：https://www.themoviedb.org/settings/api
DEFAULT_API_KEY = ""


class TMDBCrawler:
    """TMDB API 批量爬虫"""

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
                f"{TMDB_BASE}{endpoint}", params=params, timeout=15
            )
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code == 429:
                time.sleep(1.5)
                return self._get(endpoint, params)
            return None
        except Exception:
            return None

    def _raw_to_movie(self, raw: dict, include_director: bool = True) -> Movie:
        """将 TMDB API 返回的原始数据转为 Movie 对象（不单独请求详情）"""
        title = clean_title(raw.get("title", "未知"))
        genres = self._genre_ids_to_names(raw.get("genre_ids", []))

        poster = raw.get("poster_path", "")
        poster_url = f"{TMDB_IMAGE_BASE}{poster}" if poster else ""
        release = raw.get("release_date", "")

        director = ""
        if include_director:
            director = self._fetch_director(raw.get("id", 0))

        return Movie(
            movie_id=raw.get("id", 0),
            title=title,
            year=int(str(release)[:4]) if release else 0,
            genres=genres,
            director=director,
            rating=raw.get("vote_average", 0.0),
            vote_count=raw.get("vote_count", 0),
            overview=raw.get("overview", ""),
            poster_url=poster_url,
        )

    def _fetch_director(self, movie_id: int) -> str:
        """获取单部电影的导演（仅在需要时调用）"""
        credits = self._get(f"/movie/{movie_id}/credits")
        if credits:
            for crew in credits.get("crew", []):
                if crew.get("job") == "Director":
                    return crew.get("name", "")
        return ""

    _GENRE_MAP = {
        28: "动作", 12: "冒险", 16: "动画", 35: "喜剧", 80: "犯罪",
        99: "纪录", 18: "剧情", 10751: "家庭", 14: "奇幻", 36: "历史",
        27: "恐怖", 10402: "音乐", 9648: "悬疑", 10749: "爱情",
        878: "科幻", 10770: "电视电影", 53: "惊悚", 10752: "战争", 37: "西部",
    }

    def _genre_ids_to_names(self, ids: List[int]) -> List[str]:
        return [self._GENRE_MAP.get(gid, "") for gid in ids if self._GENRE_MAP.get(gid)]

    def _discover_page(self, page: int, sort_by: str = "popularity.desc",
                       year_gte: int = None, year_lte: int = None,
                       vote_min: int = 50) -> Optional[dict]:
        """调用 TMDB /discover/movie 获取一页结果（每页 20 部）"""
        params = {
            "sort_by": sort_by,
            "page": page,
            "vote_count.gte": vote_min,
            "include_adult": "false",
            "include_video": "false",
        }
        if year_gte:
            params["primary_release_date.gte"] = f"{year_gte}-01-01"
        if year_lte:
            params["primary_release_date.lte"] = f"{year_lte}-12-31"
        return self._get("/discover/movie", params)

    def crawl_by_period(self, year_gte: int, year_lte: int,
                        max_pages: int = 200,
                        sort_by: str = "popularity.desc") -> List[Movie]:
        """按年份区间批量爬取电影（不抓导演，速度快）"""
        movies: List[Movie] = []
        label = f"{year_gte}-{year_lte}"
        print(f"  [{label}] 开始爬取...")

        for page in range(1, max_pages + 1):
            data = self._discover_page(page, sort_by, year_gte, year_lte)
            if not data:
                break
            results = data.get("results", [])
            if not results:
                break

            for raw in results:
                movies.append(self._raw_to_movie(raw, include_director=False))

            total_pages = data.get("total_pages", 0)
            if page % 20 == 0:
                print(f"  [{label}] 已获取 {len(movies)} 部 (第 {page}/{min(total_pages, max_pages)} 页)")
            if page >= total_pages:
                break
            time.sleep(0.28)

        print(f"  [{label}] 完成，共 {len(movies)} 部")
        return movies

    def crawl_bulk(self, target: int = 10000) -> List[Movie]:
        """批量爬取，按年代分批，目标 10,000+ 部电影

        TMDB discover 接口每页 20 部，最多 500 页/查询。
        通过将不同时间段拆分查询，可绕过单次 500 页限制。
        """
        time_periods = [
            # (起始年, 结束年, 最大页数, 排序方式)
            (2020, 2026, 200, "popularity.desc"),
            (2015, 2019, 200, "popularity.desc"),
            (2010, 2014, 200, "popularity.desc"),
            (2005, 2009, 200, "vote_average.desc"),
            (2000, 2004, 200, "vote_average.desc"),
            (1990, 1999, 200, "vote_average.desc"),
            (1980, 1989, 150, "vote_average.desc"),
            (1970, 1979, 100, "vote_average.desc"),
            (1960, 1969, 100, "vote_average.desc"),
            (1920, 1959, 100, "vote_average.desc"),
        ]

        all_movies: List[Movie] = []
        seen_ids: set = set()

        print(f"开始批量爬取 TMDB 电影数据 (目标: {target}+ 部)...")
        print(f"共 {len(time_periods)} 个时间段\n")

        for year_gte, year_lte, max_pages, sort_by in time_periods:
            if len(all_movies) >= target:
                break
            batch = self.crawl_by_period(year_gte, year_lte, max_pages, sort_by)
            new_count = 0
            for m in batch:
                if m.movie_id not in seen_ids:
                    seen_ids.add(m.movie_id)
                    all_movies.append(m)
                    new_count += 1
            print(f"  → 去重后新增 {new_count} 部，累计 {len(all_movies)} 部\n")

        print(f"批量爬取完成！共获取 {len(all_movies)} 部电影")
        return all_movies

    def fetch_directors_for_top(self, movies: List[Movie], top_n: int = 200) -> None:
        """为评分最高的 top_n 部电影补充导演信息"""
        print(f"\n正在为前 {top_n} 部高分电影获取导演信息...")
        sorted_movies = sorted(movies, key=lambda m: (m.rating * m.vote_count), reverse=True)
        for i, m in enumerate(sorted_movies[:top_n]):
            if m.director:
                continue
            director = self._fetch_director(m.movie_id)
            if director:
                m.director = director
            if (i + 1) % 50 == 0:
                print(f"  已处理 {i+1}/{top_n}")
            time.sleep(0.28)
        print(f"导演信息补充完成")
