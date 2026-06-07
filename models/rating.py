from dataclasses import dataclass

@dataclass
class Rating:
    """评分记录类：关联用户与电影评分关系"""
    user_id: int
    movie_id: int
    score: float
