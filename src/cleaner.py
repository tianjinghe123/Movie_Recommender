"""正则表达式清洗和提取电影信息"""

import re
from typing import List, Optional


def clean_title(title: str) -> str:
    """清洗电影标题：去除多余空格和特殊字符"""
    title = re.sub(r"\s+", " ", title.strip())
    title = re.sub(r"[<>:\"/\\|?*]", "", title)
    return title


def extract_year(text: str) -> Optional[int]:
    """从文本中提取年份（如 2023）"""
    m = re.search(r"(19|20)\d{2}", text)
    if m:
        year = int(m.group())
        if 1900 <= year <= 2030:
            return year
    return None


def extract_rating(text: str) -> Optional[float]:
    """从文本中提取评分（如 8.5 或 8.5/10）"""
    m = re.search(r"(\d+\.?\d*)\s*(?:/10)?", text)
    if m:
        rating = float(m.group(1))
        if 0 <= rating <= 10:
            return rating
    return None


def split_genres(genre_str: str) -> List[str]:
    """分割类型标签：按 / , 空格等分割"""
    genres = re.split(r"[/,，、\s]+", genre_str.strip())
    return [g.strip() for g in genres if g.strip()]


def extract_director(text: str) -> str:
    """从职员信息中提取导演名字"""
    m = re.search(r"导演[：:]\s*(.+?)(?:\s|$)", text)
    if m:
        return m.group(1).strip()
    return ""


def normalize_douban_data(raw: dict) -> dict:
    """清洗豆瓣 API 返回的原始数据"""
    title = clean_title(raw.get("title", "未知电影"))
    year = extract_year(raw.get("year", "")) or 0
    genres = split_genres(raw.get("genres", ""))
    director = raw.get("directors", "")
    if isinstance(director, list) and director:
        director = director[0].get("name", "")
    director = str(director)
    rating = 0.0
    rating_obj = raw.get("rating", {})
    if isinstance(rating_obj, dict):
        rating = float(rating_obj.get("average", 0))
    return {
        "title": title,
        "year": year,
        "genres": genres,
        "director": director,
        "rating": rating,
    }
