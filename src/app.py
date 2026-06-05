"""Flask Web 界面展示推荐结果"""

from flask import Flask, render_template, request, redirect, url_for, jsonify
from .database import (
    init_db, insert_movie, insert_user, save_rating, load_ratings_for_user,
    get_all_movies, get_all_users, get_movie_by_id, get_all_ratings,
    get_movie_count, get_user_count,
)
from .models import Movie, User, Recommender
from .recommender import recommend, content_based_recommend, collaborative_filtering, matrix_stats
from .visualize import (
    plot_rating_distribution, plot_genre_preference,
    plot_genre_distribution, plot_rating_comparison,
)
from .crawler import TMDBCrawler
from .cleaner import clean_title, extract_year, split_genres
import os

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")

app = Flask(__name__, template_folder=TEMPLATE_DIR)

def _load_recommender() -> Recommender:
    rec = Recommender()
    movies = get_all_movies()
    for m in movies.values():
        rec.add_movie(m)
    users = get_all_users()
    for u in users.values():
        load_ratings_for_user(u)
        rec.add_user(u)
    return rec


@app.route("/")
def index():
    movie_count = get_movie_count()
    user_count = get_user_count()
    rating_count = len(get_all_ratings())
    return render_template(
        "index.html",
        movie_count=movie_count,
        user_count=user_count,
        rating_count=rating_count,
    )


@app.route("/movies")
def movie_list():
    movies = sorted(get_all_movies().values(), key=lambda m: m.rating, reverse=True)
    return render_template("movies.html", movies=movies)


@app.route("/users")
def user_list():
    users = get_all_users()
    return render_template("users.html", users=users.values())


@app.route("/user/<int:user_id>")
def user_detail(user_id: int):
    rec = _load_recommender()
    user = rec.get_user(user_id)
    if not user:
        return "用户不存在", 404

    # 评分过的电影
    rated_list = []
    for mid, score in user.ratings.items():
        movie = rec.get_movie(mid)
        if movie:
            rated_list.append((movie, score))
    rated_list.sort(key=lambda x: x[1], reverse=True)

    # 推荐结果
    use_cf = request.args.get("cf", "1") == "1"
    recs = recommend(user_id, rec, top_n=10, use_collaborative=use_cf)

    # 图表
    dist_chart = None
    genre_chart = None
    if user.ratings:
        scores = list(user.ratings.values())
        dist_chart = os.path.basename(plot_rating_distribution(scores, user.username))
        genres = user.get_favorite_genres(rec.movies)
        genre_chart = os.path.basename(plot_genre_preference(genres, user.username))

    return render_template(
        "user_detail.html",
        user=user,
        rated_list=rated_list,
        recommendations=recs,
        dist_chart=dist_chart,
        genre_chart=genre_chart,
        use_cf=use_cf,
        all_movies=list(rec.movies.values()),
    )


@app.route("/rate", methods=["POST"])
def rate_movie():
    user_id = int(request.form["user_id"])
    movie_id = int(request.form["movie_id"])
    score = float(request.form["score"])
    save_rating(user_id, movie_id, score)
    return redirect(url_for("user_detail", user_id=user_id))


@app.route("/add_user", methods=["POST"])
def add_user():
    username = request.form["username"].strip()
    if username:
        users = get_all_users()
        new_id = max(users.keys(), default=0) + 1
        user = User(user_id=new_id, username=username)
        insert_user(user)
    return redirect(url_for("user_list"))


@app.route("/api/recommend/<int:user_id>")
def api_recommend(user_id: int):
    rec = _load_recommender()
    result = recommend(user_id, rec, top_n=10)
    return jsonify([
        {"title": m.title, "year": m.year, "genres": m.genres, "score": s,
         "rating": m.rating}
        for m, s in result
    ])


@app.route("/stats")
def stats():
    rec = _load_recommender()
    ms = matrix_stats(rec)
    genre_chart = os.path.basename(plot_genre_distribution(list(rec.movies.values())) or "")
    stat_chart = os.path.basename(plot_rating_comparison(ms) or "")
    return render_template(
        "stats.html", stats=ms,
        genre_chart=genre_chart, stat_chart=stat_chart,
    )


def main():
    init_db()
    if get_movie_count() == 0:
        api_key = os.environ.get("TMDB_API_KEY", "")
        crawler = TMDBCrawler(api_key)
        if api_key:
            print("=" * 50)
            print("正在从 TMDB 批量爬取电影数据 (目标 10,000 部)...")
            print("预计耗时 3-5 分钟，请耐心等待")
            print("=" * 50)
            movies = crawler.crawl_bulk(target=10000)
            if movies:
                print("正在写入数据库...")
                for m in movies:
                    insert_movie(m)
                print(f"已导入 {len(movies)} 部电影到数据库")
                # 为高分电影补充导演信息
                crawler.fetch_directors_for_top(movies, top_n=200)
                print("正在更新导演信息...")
                for m in movies:
                    if m.director:
                        insert_movie(m)
        else:
            print("未设置 TMDB_API_KEY，使用内置示例数据 (30 部)")
            print("获取 API Key: https://www.themoviedb.org/settings/api")
            print("设置方式: set TMDB_API_KEY=your_key  (Windows)")
            movies = _seed_data()
            for m in movies:
                insert_movie(m)
            print(f"已导入 {len(movies)} 部电影")

    if get_user_count() == 0:
        _seed_users()

    print("启动 Flask 服务: http://127.0.0.1:5000")
    app.run(debug=True, host="127.0.0.1", port=5000)


def _seed_data() -> list:
    """内置示例电影数据（无需 API）"""
    data = [
        (1, "肖申克的救赎", 1994, "剧情,犯罪", "弗兰克·德拉邦特", 9.7, 3000000),
        (2, "霸王别姬", 1993, "剧情,爱情,同性", "陈凯歌", 9.6, 2100000),
        (3, "阿甘正传", 1994, "剧情,爱情", "罗伯特·泽米吉斯", 9.5, 2800000),
        (4, "泰坦尼克号", 1997, "剧情,爱情,灾难", "詹姆斯·卡梅隆", 9.4, 2500000),
        (5, "千与千寻", 2001, "动画,奇幻,冒险", "宫崎骏", 9.4, 2400000),
        (6, "辛德勒的名单", 1993, "剧情,历史,战争", "史蒂文·斯皮尔伯格", 9.6, 1500000),
        (7, "盗梦空间", 2010, "科幻,悬疑,冒险", "克里斯托弗·诺兰", 9.3, 2600000),
        (8, "星际穿越", 2014, "科幻,冒险,剧情", "克里斯托弗·诺兰", 9.4, 2200000),
        (9, "楚门的世界", 1998, "剧情,科幻", "彼得·威尔", 9.3, 1800000),
        (10, "放牛班的春天", 2004, "剧情,音乐", "克里斯托夫·巴拉蒂", 9.3, 1200000),
        (11, "蝙蝠侠：黑暗骑士", 2008, "动作,犯罪,剧情", "克里斯托弗·诺兰", 9.2, 2000000),
        (12, "活着", 1994, "剧情,历史", "张艺谋", 9.3, 900000),
        (13, "指环王：王者归来", 2003, "奇幻,冒险,动作", "彼得·杰克逊", 9.2, 1900000),
        (14, "疯狂动物城", 2016, "动画,喜剧,冒险", "拜伦·霍华德", 9.2, 1700000),
        (15, "大话西游之大圣娶亲", 1995, "喜剧,奇幻,爱情", "刘镇伟", 9.2, 1500000),
        (16, "教父", 1972, "剧情,犯罪", "弗朗西斯·科波拉", 9.3, 1400000),
        (17, "当幸福来敲门", 2006, "剧情,传记", "加布里尔·穆奇诺", 9.1, 1500000),
        (18, "无间道", 2002, "犯罪,悬疑,剧情", "刘伟强", 9.2, 1300000),
        (19, "龙猫", 1988, "动画,奇幻", "宫崎骏", 9.2, 1200000),
        (20, "海上钢琴师", 1998, "剧情,音乐", "朱塞佩·托纳多雷", 9.3, 1100000),
        (21, "黑客帝国", 1999, "科幻,动作", "沃卓斯基姐妹", 9.1, 1400000),
        (22, "拯救大兵瑞恩", 1998, "战争,剧情", "史蒂文·斯皮尔伯格", 9.0, 1300000),
        (23, "鬼子来了", 2000, "剧情,历史,战争", "姜文", 9.3, 800000),
        (24, "熔炉", 2011, "剧情", "黄东赫", 9.3, 900000),
        (25, "飞屋环游记", 2009, "动画,冒险,喜剧", "彼特·道格特", 9.0, 1200000),
        (26, "速度与激情7", 2015, "动作,犯罪", "温子仁", 8.3, 800000),
        (27, "功夫", 2004, "动作,喜剧", "周星驰", 8.6, 900000),
        (28, "你的名字。", 2016, "动画,爱情,奇幻", "新海诚", 8.4, 1100000),
        (29, "我不是药神", 2018, "剧情,喜剧", "文牧野", 9.0, 1300000),
        (30, "流浪地球", 2019, "科幻,冒险,灾难", "郭帆", 7.9, 1000000),
    ]
    movies = []
    for item in data:
        m = Movie(
            movie_id=item[0], title=item[1], year=item[2],
            genres=split_genres(item[3]), director=item[4],
            rating=item[5], vote_count=item[6],
        )
        movies.append(m)
    return movies


def _seed_users():
    from .models import User as U
    from .database import insert_user, save_rating
    users = [
        (1, "小明"),
        (2, "小红"),
        (3, "小刚"),
    ]
    for uid, name in users:
        insert_user(U(user_id=uid, username=name))

    # 小明：偏好剧情、科幻
    ratings_1 = {
        1: 9.5, 3: 9.0, 5: 8.5, 7: 9.8, 8: 9.5, 9: 9.0, 10: 8.0,
        12: 8.5, 16: 9.0, 17: 8.5, 21: 9.5, 29: 9.0,
    }
    # 小红：偏好动画、奇幻、爱情
    ratings_2 = {
        2: 9.0, 4: 9.5, 5: 9.8, 14: 9.5, 15: 9.0, 19: 9.5,
        25: 8.5, 28: 9.0, 3: 8.5, 1: 8.0, 8: 8.5,
    }
    # 小刚：偏好动作、犯罪、战争
    ratings_3 = {
        6: 9.5, 7: 9.0, 11: 9.8, 13: 9.0, 18: 9.5, 21: 9.0,
        22: 9.0, 23: 9.0, 26: 7.5, 27: 8.5, 30: 7.0,
    }
    for uid, ratings in [(1, ratings_1), (2, ratings_2), (3, ratings_3)]:
        for mid, score in ratings.items():
            save_rating(uid, mid, score)


if __name__ == "__main__":
    main()
