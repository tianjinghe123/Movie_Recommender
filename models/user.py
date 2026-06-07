from dataclasses import dataclass, field
from typing import Dict

@dataclass
class User:
    """用户类：管理用户信息和评分记录"""
    user_id: int
    username: str = ""
    _ratings: Dict[int, float] = field(default_factory=dict, repr=False)

    def __post_init__(self):
        if not self.username:
            self.username = f"用户{self.user_id}"

    def rate_movie(self, movie_id: int, score: float) -> None:
        """添加或更新对指定电影的评分 (0-10)"""
        if not (0 <= score <= 10):
            raise ValueError("评分必须在 0 到 10 之间")
        self._ratings[movie_id] = score

    @property
    def ratings(self) -> Dict[int, float]:
        """返回用户的评分字典"""
        return dict(self._ratings)

    @property
    def rated_count(self) -> int:
        """用户评分电影数量"""
        return len(self._ratings)
