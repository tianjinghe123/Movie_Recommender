import os
import time
import math
import numpy as np
from typing import List
from flask import Flask, render_template, request, redirect, url_for, jsonify, session
from database import (
    init_db, get_conn, get_movie_count, get_user_count, get_rating_count,
    get_movies_paginated, get_movie_by_id, get_users_paginated, get_user_by_id,
    get_ratings_paginated, save_rating, delete_rating, insert_movie, update_movie,
    delete_movie, insert_user, update_user, delete_user, import_movielens_data,
    load_all_ratings, get_all_movies, get_all_users, get_all_ratings
)
from models.movie import Movie
from models.user import User
from models.rating import Rating
from recommender import Recommender, matrix_stats_numpy
from scraper import TMDBCrawler, DEFAULT_API_KEY
from analysis import (
    plot_rating_distribution, plot_genre_distribution,
    plot_user_genre_radar, plot_top_10_movies,
    plot_year_trends, plot_performance_comparison,
    plot_single_movie_ratings, plot_user_rating_distribution
)

app = Flask(__name__)
app.secret_key = "movie_recommender_secret_key"


def _load_recommender() -> Recommender:
    """载入完整的推荐器数据"""
    rec = Recommender()
    movies = get_all_movies()
    for m in movies.values():
        rec.add_movie(m)
    users = get_all_users()
    load_all_ratings(users)
    for u in users.values():
        rec.add_user(u)
    return rec


def enrich_movies_on_demand(movies_list: List[Movie]) -> None:
    """针对当前页面要显示的电影列表，批量查漏补缺动态补全 TMDB 详情"""
    api_key = os.environ.get("TMDB_API_KEY", "") or DEFAULT_API_KEY
    if not api_key:
        return
    
    missing_movies = [m for m in movies_list if not m.director or not m.poster_url or not m.overview]
    if not missing_movies:
        return
        
    crawler = TMDBCrawler(api_key)
    missing_ids = [m.movie_id for m in missing_movies]
    enriched = crawler.enrich_movies(missing_ids)
    if enriched:
        conn = get_conn()
        conn.executemany(
            """UPDATE movies 
               SET director = ?, actors = ?, overview = ?, poster_url = ? 
               WHERE movie_id = ?""",
            [(e["director"], e["actors"], e["overview"], e["poster_url"], e["movie_id"]) for e in enriched]
        )
        conn.commit()
        conn.close()
        
        enriched_dict = {e["movie_id"]: e for e in enriched}
        for m in missing_movies:
            if m.movie_id in enriched_dict:
                m.director = enriched_dict[m.movie_id]["director"]
                m.actors = enriched_dict[m.movie_id]["actors"]
                m.overview = enriched_dict[m.movie_id]["overview"]
                m.poster_url = enriched_dict[m.movie_id]["poster_url"]


@app.before_request
def before_request():
    """默认模拟用户 ID = 1 登录状态"""
    if "user_id" not in session:
        session["user_id"] = 1


@app.route("/switch_user/<int:user_id>")
def switch_user(user_id: int):
    """Navbar 切换用户模拟接口"""
    user = get_user_by_id(user_id)
    if user:
        session["user_id"] = user.user_id
    return redirect(request.referrer or url_for("index"))


# ==========================================
# 页面 1：首页 Dashboard
# ==========================================
@app.route("/")
def index():
    movie_cnt = get_movie_count()
    user_cnt = get_user_count()
    rating_cnt = get_rating_count()

    # 获取当前用户的推荐数量 (默认为 6)
    rec_cnt = 6

    # 查询热门电影 (按打分人数降序)
    conn = get_conn()
    rows = conn.execute("SELECT * FROM movies ORDER BY vote_count DESC LIMIT 6").fetchall()
    popular_movies = [Movie(**dict(r)) for r in rows]

    # 查询最新电影 (按年份及评分降序)
    rows = conn.execute("SELECT * FROM movies WHERE year > 0 ORDER BY year DESC, rating DESC LIMIT 6").fetchall()
    latest_movies = [Movie(**dict(r)) for r in rows]
    conn.close()

    # 计算推荐电影
    recommender = _load_recommender()
    recs = recommender.recommend_movies(session["user_id"], top_n=6, use_collaborative=True)
    recommended_movies = [item[0] for item in recs]

    # 动态查漏补缺：补全首页展示电影的海报等详情
    enrich_movies_on_demand(popular_movies + latest_movies + recommended_movies)

    # 获取全部用户用于 navbar 切换
    all_users = sorted(get_all_users().values(), key=lambda u: u.user_id)[:100]

    return render_template(
        "index.html",
        movie_cnt=movie_cnt,
        user_cnt=user_cnt,
        rating_cnt=rating_cnt,
        rec_cnt=rec_cnt,
        popular_movies=popular_movies,
        latest_movies=latest_movies,
        recommended_movies=recommended_movies,
        all_users=all_users,
        current_user_id=session["user_id"]
    )


# ==========================================
# 页面 2：电影库页面 (搜索、筛选、分页)
# ==========================================
@app.route("/movies")
def movies():
    page = request.args.get("page", 1, type=int)
    search_q = request.args.get("q", "").strip()
    genre_f = request.args.get("genre", "").strip()
    
    per_page = 12
    user_id = session["user_id"]
    
    recommender = _load_recommender()
    
    # 核心算法排序：获取针对当前用户计算并排序后的所有电影
    personalized_movies = recommender.get_all_movies_personalized(user_id)
    
    # 根据搜索条件与类别筛选在内存中进行过滤
    filtered_movies = []
    for movie, pred_score, reason in personalized_movies:
        if search_q and search_q.lower() not in movie.title.lower():
            continue
        if genre_f and genre_f not in movie.genre:
            continue
            
        # 绑定预测分数与推荐原因为临时属性，供模板渲染
        movie.pred_score = pred_score
        movie.rec_reason = reason
        filtered_movies.append(movie)
        
    total_count = len(filtered_movies)
    total_pages = math.ceil(total_count / per_page)
    
    # 切片分页
    movies_list = filtered_movies[(page - 1) * per_page : page * per_page]
    
    # 动态查漏补缺：补全当前页展示电影的海报等详情
    enrich_movies_on_demand(movies_list)
    
    all_genres = [
        "动作", "冒险", "动画", "儿童", "喜剧", "犯罪",
        "纪录", "剧情", "家庭", "奇幻", "历史", "恐怖",
        "音乐", "悬疑", "爱情", "科幻", "惊悚", "战争", "西部"
    ]
    
    all_users = sorted(get_all_users().values(), key=lambda u: u.user_id)[:100]
    
    return render_template(
        "movies.html",
        movies=movies_list,
        page=page,
        total_pages=total_pages,
        total_count=total_count,
        search_query=search_q,
        genre_filter=genre_f,
        all_genres=all_genres,
        all_users=all_users,
        current_user_id=user_id
    )


# ==========================================
# 页面 3：电影详情页
# ==========================================
@app.route("/movie/<int:movie_id>")
def movie_detail(movie_id: int):
    movie = get_movie_by_id(movie_id)
    if not movie:
        return "电影不存在", 404

    # 1. 动态自愈：补全缺失的 TMDB 演员、海报与简介等详情
    if not movie.director or not movie.poster_url or not movie.overview:
        api_key = os.environ.get("TMDB_API_KEY", "") or DEFAULT_API_KEY
        if api_key:
            crawler = TMDBCrawler(api_key)
            enriched = crawler.fetch_single_movie(movie_id)
            if enriched:
                movie.director = enriched["director"]
                movie.actors = enriched["actors"]
                movie.overview = enriched["overview"]
                movie.poster_url = enriched["poster_url"]
                
                # 写入数据库
                conn = get_conn()
                conn.execute(
                    """UPDATE movies 
                       SET director = ?, actors = ?, overview = ?, poster_url = ? 
                       WHERE movie_id = ?""",
                    (movie.director, movie.actors, movie.overview, movie.poster_url, movie_id)
                )
                conn.commit()
                conn.close()

    # 2. 当前用户对该电影的打分情况
    conn = get_conn()
    row = conn.execute(
        "SELECT score FROM ratings WHERE user_id = ? AND movie_id = ?",
        (session["user_id"], movie_id)
    ).fetchone()
    my_rating = row[0] if row else None

    # 3. 获取该电影的所有打分，用于绘制评分直方分布图
    all_scores_rows = conn.execute(
        "SELECT score FROM ratings WHERE movie_id = ?",
        (movie_id,)
    ).fetchall()
    conn.close()

    scores = [float(r["score"]) for r in all_scores_rows]
    movie_chart = plot_single_movie_ratings(movie_id, scores)

    all_users = sorted(get_all_users().values(), key=lambda u: u.user_id)[:100]

    return render_template(
        "movie_detail.html",
        movie=movie,
        my_rating=my_rating,
        movie_chart=movie_chart,
        all_users=all_users,
        current_user_id=session["user_id"]
    )


@app.route("/rate", methods=["POST"])
def rate():
    user_id = session["user_id"]
    movie_id = int(request.form["movie_id"])
    score = float(request.form["score"])
    save_rating(user_id, movie_id, score)
    return redirect(url_for("movie_detail", movie_id=movie_id))


@app.route("/delete_rating/<int:movie_id>")
def remove_rating(movie_id: int):
    delete_rating(session["user_id"], movie_id)
    return redirect(request.referrer or url_for("index"))


# ==========================================
# 页面 4：我的评分页面
# ==========================================
@app.route("/my_ratings")
def my_ratings():
    conn = get_conn()
    rows = conn.execute(
        """SELECT r.movie_id, r.score, m.title, m.genre, m.year, m.poster_url 
           FROM ratings r 
           JOIN movies m ON r.movie_id = m.movie_id 
           WHERE r.user_id = ? 
           ORDER BY r.id DESC""",
        (session["user_id"],)
    ).fetchall()
    conn.close()
    
    rated_list = [dict(r) for r in rows]
    all_users = sorted(get_all_users().values(), key=lambda u: u.user_id)[:100]

    return render_template(
        "ratings.html",
        rated_list=rated_list,
        all_users=all_users,
        current_user_id=session["user_id"]
    )


# ==========================================
# 页面 5：推荐系统页面 (NumPy评分矩阵、CF流程图、余弦相似度计算、推荐理由)
# ==========================================
@app.route("/recommend")
def recommend():
    user_id = session["user_id"]
    recommender = _load_recommender()

    # 1. 算法时间性能评测
    start_time = time.time()
    cf_recs = recommender.recommend_movies(user_id, top_n=10, use_collaborative=True)
    cf_time = time.time() - start_time

    start_time = time.time()
    cb_recs = recommender.recommend_movies(user_id, top_n=10, use_collaborative=False)
    cb_time = time.time() - start_time

    # 保存算法执行时间至 session 用于画性能对比图
    session["cf_time"] = cf_time
    session["cb_time"] = cb_time

    # 2. 计算最相似用户及其相似度评分
    sim_users = recommender.calculate_similarity(user_id)[:5]

    # 3. 构造局部的评分矩阵供前端展示 (抽取 Top 10 相似用户与前 10 部电影)
    matrix_centered, user_ids, movie_ids = recommender.build_rating_matrix()
    matrix_subset = None
    matrix_users = []
    matrix_movies = []
    
    if matrix_centered.size > 0 and user_id in user_ids:
        # 获取与其相似度最高的一些用户编号
        selected_uids = [user_id] + [uid for uid, _ in sim_users][:9]
        # 获取打分最多的前 10 部电影
        conn = get_conn()
        movie_rows = conn.execute("SELECT movie_id, title FROM movies ORDER BY vote_count DESC LIMIT 10").fetchall()
        conn.close()
        selected_mids = [r["movie_id"] for r in movie_rows]
        matrix_movies = [r["title"][:6] + "..." if len(r["title"]) > 6 else r["title"] for r in movie_rows]
        matrix_users = [f"用户{uid}" for uid in selected_uids]

        u_indices = [user_ids.index(uid) for uid in selected_uids if uid in user_ids]
        m_indices = [movie_ids.index(mid) for mid in selected_mids if mid in movie_ids]
        
        # 裁剪出评分矩阵子集
        if u_indices and m_indices:
            matrix_subset = matrix_centered[np.ix_(u_indices, m_indices)].round(2).tolist()

    all_users = sorted(get_all_users().values(), key=lambda u: u.user_id)[:100]

    return render_template(
        "recommend.html",
        cf_recs=cf_recs,
        cb_recs=cb_recs,
        sim_users=sim_users,
        cf_time=cf_time,
        cb_time=cb_time,
        matrix_subset=matrix_subset,
        matrix_users=matrix_users,
        matrix_movies=matrix_movies,
        all_users=all_users,
        current_user_id=user_id
    )


# ==========================================
# 页面 6：数据分析页面
# ==========================================
@app.route("/analysis")
def analysis():
    recommender = _load_recommender()
    user_id = session["user_id"]
    user = recommender.get_user(user_id)

    # 1. 获取当前用户的个人历史评分，绘制个人评分分布图
    user_ratings = []
    if user:
        user_ratings = list(user.ratings.values())
    
    rating_dist_path = plot_user_rating_distribution(user_ratings, user_id)

    # 2. 绘制当前用户兴趣特征雷达图
    radar_path = ""
    if user and user_ratings:
        from recommender import get_user_profile
        profile = get_user_profile(user, recommender.movies)
        sorted_profile = sorted(profile.items(), key=lambda x: x[1], reverse=True)
        radar_path = plot_user_genre_radar(sorted_profile, user_id)

    all_users = sorted(get_all_users().values(), key=lambda u: u.user_id)[:100]

    return render_template(
        "analysis.html",
        rating_dist_chart=rating_dist_path,
        user_radar_chart=radar_path,
        all_users=all_users,
        current_user_id=user_id
    )


# ==========================================
# 页面 7：数据库管理页面 (CRUD)
# ==========================================
@app.route("/admin")
def admin():
    movie_page = request.args.get("movie_page", 1, type=int)
    user_page = request.args.get("user_page", 1, type=int)
    rating_page = request.args.get("rating_page", 1, type=int)
    
    q_movie = request.args.get("q_movie", "").strip()
    q_user = request.args.get("q_user", "").strip()
    q_rating = request.args.get("q_rating", "").strip()
    
    per_page = 10
    
    movies_list, m_total = get_movies_paginated(movie_page, per_page, q_movie)
    users_list, u_total = get_users_paginated(user_page, per_page, q_user)
    ratings_list, r_total = get_ratings_paginated(rating_page, per_page, q_rating)
    
    all_users = sorted(get_all_users().values(), key=lambda u: u.user_id)[:100]
    
    return render_template(
        "admin.html",
        movies=movies_list,
        users=users_list,
        ratings=ratings_list,
        
        m_page=movie_page,
        m_total_pages=math.ceil(m_total / per_page),
        q_movie=q_movie,
        
        u_page=user_page,
        u_total_pages=math.ceil(u_total / per_page),
        q_user=q_user,
        
        r_page=rating_page,
        r_total_pages=math.ceil(r_total / per_page),
        q_rating=q_rating,
        
        all_users=all_users,
        current_user_id=session["user_id"]
    )


# ==========================================
# ADMIN CRUD 后端控制器
# ==========================================

# 1. 电影 CRUD 控制器
@app.route("/admin/movie/create", methods=["POST"])
def admin_create_movie():
    movie_id = int(request.form["movie_id"])
    title = request.form["title"].strip()
    genre = request.form["genre"].strip()
    rating = float(request.form["rating"])
    year = int(request.form["year"])
    director = request.form["director"].strip()
    actors = request.form["actors"].strip()
    overview = request.form["overview"].strip()
    poster_url = request.form["poster_url"].strip()
    
    m = Movie(
        movie_id=movie_id, title=title, genre=genre, rating=rating, year=year,
        director=director, actors=actors, overview=overview, poster_url=poster_url
    )
    insert_movie(m)
    return redirect(url_for("admin", movie_page=1))


@app.route("/admin/movie/update", methods=["POST"])
def admin_update_movie():
    movie_id = int(request.form["movie_id"])
    title = request.form["title"].strip()
    genre = request.form["genre"].strip()
    rating = float(request.form["rating"])
    year = int(request.form["year"])
    director = request.form["director"].strip()
    actors = request.form["actors"].strip()
    overview = request.form["overview"].strip()
    poster_url = request.form["poster_url"].strip()
    
    m = Movie(
        movie_id=movie_id, title=title, genre=genre, rating=rating, year=year,
        director=director, actors=actors, overview=overview, poster_url=poster_url
    )
    update_movie(m)
    return redirect(url_for("admin", movie_page=request.form.get("page", 1)))


@app.route("/admin/movie/delete/<int:movie_id>")
def admin_delete_movie(movie_id: int):
    delete_movie(movie_id)
    return redirect(request.referrer or url_for("admin"))


# 2. 用户 CRUD 控制器
@app.route("/admin/user/create", methods=["POST"])
def admin_create_user():
    user_id = int(request.form["user_id"])
    username = request.form["username"].strip()
    u = User(user_id=user_id, username=username)
    insert_user(u)
    return redirect(url_for("admin", user_page=1))


@app.route("/admin/user/update", methods=["POST"])
def admin_update_user():
    user_id = int(request.form["user_id"])
    username = request.form["username"].strip()
    u = User(user_id=user_id, username=username)
    update_user(u)
    return redirect(url_for("admin", user_page=request.form.get("page", 1)))


@app.route("/admin/user/delete/<int:user_id>")
def admin_delete_user(user_id: int):
    delete_user(user_id)
    return redirect(request.referrer or url_for("admin"))


# 3. 评分 CRUD 控制器
@app.route("/admin/rating/create", methods=["POST"])
def admin_create_rating():
    user_id = int(request.form["user_id"])
    movie_id = int(request.form["movie_id"])
    score = float(request.form["score"])
    save_rating(user_id, movie_id, score)
    return redirect(url_for("admin", rating_page=1))


@app.route("/admin/rating/update", methods=["POST"])
def admin_update_rating():
    user_id = int(request.form["user_id"])
    movie_id = int(request.form["movie_id"])
    score = float(request.form["score"])
    save_rating(user_id, movie_id, score)
    return redirect(url_for("admin", rating_page=request.form.get("page", 1)))


@app.route("/admin/rating/delete/<int:user_id>/<int:movie_id>")
def admin_delete_rating(user_id: int, movie_id: int):
    delete_rating(user_id, movie_id)
    return redirect(request.referrer or url_for("admin"))


# ==========================================
# 自动运行数据导入及服务启动
# ==========================================

def main():
    init_db()
    if get_movie_count() == 0:
        print("数据库为空，开始导入 MovieLens 交互数据...")
        import_movielens_data()
        
    # 无论数据库是不是刚刚被创建，都检查一下最热门的 100 部电影是否缺失海报/详情，若缺失则通过 TMDB 补充
    api_key = os.environ.get("TMDB_API_KEY", "") or DEFAULT_API_KEY
    if api_key:
        conn = get_conn()
        rows = conn.execute(
            """SELECT movie_id FROM movies 
               WHERE movie_id IN (SELECT movie_id FROM movies ORDER BY vote_count DESC LIMIT 100) 
               AND (poster_url IS NULL OR poster_url = '')"""
        ).fetchall()
        conn.close()
        
        missing_ids = [row["movie_id"] for row in rows]
        if missing_ids:
            print(f"检测到 {len(missing_ids)} 部热门电影缺失详情，开始通过 TMDB API 补充...")
            crawler = TMDBCrawler(api_key)
            enriched = crawler.enrich_movies(missing_ids)
            if enriched:
                conn = get_conn()
                conn.executemany(
                    """UPDATE movies 
                       SET director = ?, actors = ?, overview = ?, poster_url = ? 
                       WHERE movie_id = ?""",
                    [(e["director"], e["actors"], e["overview"], e["poster_url"], e["movie_id"]) for e in enriched]
                )
                conn.commit()
                conn.close()
                print(f"成功通过 TMDB API 补充了 {len(enriched)} 部热门电影详情！")
    else:
        print("未检测到 API Key，跳过抓取详细信息。")

    print("启动 Flask 推荐系统服务器: http://127.0.0.1:5000")
    app.run(debug=True, host="127.0.0.1", port=5000)


if __name__ == "__main__":
    main()
