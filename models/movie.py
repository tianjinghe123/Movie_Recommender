from dataclasses import dataclass

@dataclass
class Movie:
    """电影类：封装电影基本信息"""
    movie_id: int
    title: str
    genre: str  # 对应类别，如 "动作,奇幻"
    rating: float
    year: int
    director: str = ""
    actors: str = ""
    overview: str = ""
    poster_url: str = ""
    vote_count: int = 0

    def show_info(self) -> str:
        """格式化输出电影详情"""
        return (f"《{self.title}》 ({self.year})\n"
                f"类型: {self.genre}\n"
                f"导演: {self.director}\n"
                f"主演: {self.actors}\n"
                f"评分: {self.rating} (共 {self.vote_count} 人评价)\n"
                f"简介: {self.overview}")
