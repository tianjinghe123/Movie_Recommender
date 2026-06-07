import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np
from typing import List, Tuple, Dict
from models.movie import Movie

# 尝试载入可用的中文字体，确保图表中文标签显示正常
_CHINESE_FONTS = [
    "Microsoft YaHei", "SimHei", "Noto Sans CJK SC",
    "WenQuanYi Micro Hei", "PingFang SC", "AR PL UMing CN",
]
_font_family = "sans-serif"
for _name in _CHINESE_FONTS:
    for _f in fm.fontManager.ttflist:
        if _name.lower() in _f.name.lower():
            _font_family = _f.name
            break
    else:
        continue
    break

plt.rcParams["font.family"] = _font_family
plt.rcParams["axes.unicode_minus"] = False
plt.style.use("dark_background")  # 全局使用深色图表风格

# 设置图表配色方案 (基于 Netflix 极简深色设计)
BG_COLOR = "#141414"
CARD_COLOR = "#1F1F1F"
PRIMARY_COLOR = "#E50914"  # Netflix 亮红
ACCENT_COLORS = ["#E50914", "#FF5C5C", "#FFA0A0", "#FFC8C8", "#4C72B0", "#55A868", "#C44E52", "#8172B2", "#CCB974", "#64B5CD"]

CHART_DIR = os.path.join(os.path.dirname(__file__), "static", "charts")
os.makedirs(CHART_DIR, exist_ok=True)


def plot_rating_distribution(ratings: List[float]) -> str:
    """1. 绘制全局评分分布直方图"""
    if not ratings:
        return ""
    fig, ax = plt.subplots(figsize=(7, 4.5), facecolor=BG_COLOR)
    ax.set_facecolor(CARD_COLOR)
    
    # 绘制直方图
    ax.hist(ratings, bins=10, range=(0, 10), color=PRIMARY_COLOR, edgecolor="#141414", alpha=0.85)
    ax.set_xlabel("评分", fontsize=11, color="white")
    ax.set_ylabel("频数", fontsize=11, color="white")
    ax.set_title("评分分布直方图", fontsize=13, color="white", pad=15)
    ax.grid(True, linestyle="--", alpha=0.1, color="white")
    
    path = os.path.join(CHART_DIR, "rating_dist.png")
    fig.tight_layout()
    fig.savefig(path, dpi=120, facecolor=BG_COLOR)
    plt.close(fig)
    return "charts/rating_dist.png"


def plot_genre_distribution(movies: List[Movie]) -> str:
    """2. 绘制电影库类别分布占比图 (前 10 种电影类型)"""
    genre_count: Dict[str, int] = {}
    for m in movies:
        genres = [g.strip() for g in m.genre.split(",") if g.strip()]
        for g in genres:
            genre_count[g] = genre_count.get(g, 0) + 1
            
    if not genre_count:
        return ""
        
    sorted_genres = sorted(genre_count.items(), key=lambda x: x[1], reverse=True)[:10]
    labels = [g[0] for g in sorted_genres]
    sizes = [g[1] for g in sorted_genres]
    
    fig, ax = plt.subplots(figsize=(6, 5), facecolor=BG_COLOR)
    wedges, texts, autotexts = ax.pie(
        sizes, labels=labels, autopct="%1.1f%%",
        colors=plt.cm.Dark2(range(len(labels))),
        textprops={"fontsize": 9, "color": "white"},
        startangle=90
    )
    
    ax.set_title("前 10 电影类型分布图", fontsize=13, color="white", pad=15)
    path = os.path.join(CHART_DIR, "genre_dist.png")
    fig.tight_layout()
    fig.savefig(path, dpi=120, facecolor=BG_COLOR)
    plt.close(fig)
    return "charts/genre_dist.png"


def plot_user_genre_radar(genre_scores: List[Tuple[str, float]], user_id: int) -> str:
    """3. 绘制用户类型偏好雷达图"""
    if not genre_scores:
        return ""
    
    # 限制显示前 6 个类型，形成六边形雷达图
    top_genres = genre_scores[:6]
    while len(top_genres) < 3: # 至少需要三个轴形成闭合多边形
        top_genres.append(("其他", 0.0))
        
    labels = [g[0] for g in top_genres]
    values = [g[1] for g in top_genres]
    
    # 将雷达图首尾相连封闭
    num_vars = len(labels)
    angles = np.linspace(0, 2 * np.pi, num_vars, endpoint=False).tolist()
    values += values[:1]
    angles += angles[:1]
    
    fig, ax = plt.subplots(figsize=(6, 5), subplot_kw=dict(polar=True), facecolor=BG_COLOR)
    ax.set_facecolor(CARD_COLOR)
    
    # 绘制多边形边框和填充色
    ax.plot(angles, values, color=PRIMARY_COLOR, linewidth=2)
    ax.fill(angles, values, color=PRIMARY_COLOR, alpha=0.3)
    
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)
    
    ax.set_thetagrids(np.degrees(angles[:-1]), labels, fontsize=10, color="white")
    ax.set_ylim(0, 10)
    
    # 设置刻度轴颜色
    ax.tick_params(colors="white")
    ax.set_title("偏好类型雷达图", fontsize=13, color="white", pad=15)
    
    path = os.path.join(CHART_DIR, f"user_{user_id}_radar.png")
    fig.tight_layout()
    fig.savefig(path, dpi=120, facecolor=BG_COLOR)
    plt.close(fig)
    return f"charts/user_{user_id}_radar.png"


def plot_top_10_movies(movies: List[Movie]) -> str:
    """4. 绘制 TOP 10 电影评分柱状图 (电影库中评分最高且有至少 10 次评分的前 10 部)"""
    qualified_movies = [m for m in movies if m.vote_count >= 10]
    sorted_movies = sorted(qualified_movies, key=lambda m: m.rating, reverse=True)[:10]
    
    if not sorted_movies:
        return ""
        
    labels = [m.title[:6] + "..." if len(m.title) > 6 else m.title for m in sorted_movies]
    scores = [m.rating for m in sorted_movies]
    
    fig, ax = plt.subplots(figsize=(8.5, 4.5), facecolor=BG_COLOR)
    ax.set_facecolor(CARD_COLOR)
    
    bars = ax.bar(labels, scores, color=PRIMARY_COLOR, edgecolor="#141414", width=0.55)
    
    # 在柱状图上方标注分数
    for bar in bars:
        yval = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2, yval + 0.1, f"{yval:.1f}", ha="center", va="bottom", color="white", fontsize=9)
        
    ax.set_ylabel("平均评分 (0-10)", color="white", fontsize=11)
    ax.set_ylim(0, 11)
    ax.set_title("电影评分 Top 10 柱状图", fontsize=13, color="white", pad=15)
    ax.tick_params(colors="white")
    ax.grid(True, axis="y", linestyle="--", alpha=0.1, color="white")
    
    path = os.path.join(CHART_DIR, "top_10_movies.png")
    fig.tight_layout()
    fig.savefig(path, dpi=120, facecolor=BG_COLOR)
    plt.close(fig)
    return "charts/top_10_movies.png"


def plot_year_trends(movies: List[Movie]) -> str:
    """5. 绘制电影库年度上映趋势图 (折线图)"""
    year_count: Dict[int, int] = {}
    for m in movies:
        if m.year > 1900:
            year_count[m.year] = year_count.get(m.year, 0) + 1
            
    if not year_count:
        return ""
        
    # 按年份递增排列
    sorted_years = sorted(year_count.items(), key=lambda x: x[0])
    years = [y[0] for y in sorted_years]
    counts = [y[1] for y in sorted_years]
    
    fig, ax = plt.subplots(figsize=(8.5, 4.5), facecolor=BG_COLOR)
    ax.set_facecolor(CARD_COLOR)
    
    ax.plot(years, counts, color=PRIMARY_COLOR, marker="o", markersize=3, linewidth=2, label="电影上映数量")
    ax.fill_between(years, counts, color=PRIMARY_COLOR, alpha=0.15)
    
    ax.set_xlabel("上映年份", color="white", fontsize=11)
    ax.set_ylabel("上映电影数量", color="white", fontsize=11)
    ax.set_title("电影上映数量年度趋势图", fontsize=13, color="white", pad=15)
    ax.tick_params(colors="white")
    ax.grid(True, linestyle="--", alpha=0.1, color="white")
    
    path = os.path.join(CHART_DIR, "year_trends.png")
    fig.tight_layout()
    fig.savefig(path, dpi=120, facecolor=BG_COLOR)
    plt.close(fig)
    return "charts/year_trends.png"


def plot_performance_comparison(cf_time: float, cb_time: float) -> str:
    """6. 绘制推荐算法性能分析图 (协同过滤与内容推荐耗时对比柱状图)"""
    labels = ["协同过滤 (CF)", "基于内容推荐 (CB)"]
    times = [cf_time, cb_time]
    
    fig, ax = plt.subplots(figsize=(6, 4.5), facecolor=BG_COLOR)
    ax.set_facecolor(CARD_COLOR)
    
    colors = [PRIMARY_COLOR, "#FFA0A0"]
    bars = ax.bar(labels, times, color=colors, edgecolor="#141414", width=0.45)
    
    for bar in bars:
        yval = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2, yval + (max(times)*0.01), f"{yval:.4f}s", ha="center", va="bottom", color="white", fontsize=10)
        
    ax.set_ylabel("算法执行时间 (秒)", color="white", fontsize=11)
    ax.set_ylim(0, max(times) * 1.15 if max(times) > 0 else 1.0)
    ax.set_title("推荐算法性能分析对比图", fontsize=13, color="white", pad=15)
    ax.tick_params(colors="white")
    ax.grid(True, axis="y", linestyle="--", alpha=0.1, color="white")
    
    path = os.path.join(CHART_DIR, "algo_perf.png")
    fig.tight_layout()
    fig.savefig(path, dpi=120, facecolor=BG_COLOR)
    plt.close(fig)
    return "charts/algo_perf.png"


def plot_single_movie_ratings(movie_id: int, scores: List[float]) -> str:
    """绘制单部电影的评分分布直方图"""
    if not scores:
        return ""
    
    fig, ax = plt.subplots(figsize=(6, 3.5), facecolor=BG_COLOR)
    ax.set_facecolor(CARD_COLOR)
    
    # 评分范围为 0-10 分，划分为 10 个 bin
    ax.hist(scores, bins=10, range=(0, 10), color=PRIMARY_COLOR, edgecolor="#141414", alpha=0.85)
    ax.set_xlabel("评分 (0-10)", fontsize=10, color="white")
    ax.set_ylabel("评分频数", fontsize=10, color="white")
    ax.set_title("该电影历史评分分布图", fontsize=11, color="white", pad=12)
    ax.grid(True, linestyle="--", alpha=0.1, color="white")
    ax.tick_params(colors="white")
    
    path = os.path.join(CHART_DIR, f"movie_{movie_id}_dist.png")
    fig.tight_layout()
    fig.savefig(path, dpi=120, facecolor=BG_COLOR)
    plt.close(fig)
    return f"charts/movie_{movie_id}_dist.png"


def plot_user_rating_distribution(ratings: List[float], user_id: int) -> str:
    """绘制指定用户的个人评分分布直方图"""
    if not ratings:
        return ""
    fig, ax = plt.subplots(figsize=(6, 4.5), facecolor=BG_COLOR)
    ax.set_facecolor(CARD_COLOR)
    
    ax.hist(ratings, bins=10, range=(0, 10), color=PRIMARY_COLOR, edgecolor="#141414", alpha=0.85)
    ax.set_xlabel("评分 (0-10)", fontsize=11, color="white")
    ax.set_ylabel("频数", fontsize=11, color="white")
    ax.set_title(f"用户 {user_id} 个人评分分布直方图", fontsize=13, color="white", pad=15)
    ax.grid(True, linestyle="--", alpha=0.1, color="white")
    ax.tick_params(colors="white")
    
    path = os.path.join(CHART_DIR, f"user_{user_id}_rating_dist.png")
    fig.tight_layout()
    fig.savefig(path, dpi=120, facecolor=BG_COLOR)
    plt.close(fig)
    return f"charts/user_{user_id}_rating_dist.png"
