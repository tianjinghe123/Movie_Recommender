"""matplotlib 可视化评分分布、类型偏好图"""

import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from typing import List, Dict
from .models import Movie, User

# 尝试使用中文字体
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

CHART_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "charts")
os.makedirs(CHART_DIR, exist_ok=True)


def plot_rating_distribution(ratings: List[float], user_name: str = "") -> str:
    """绘制用户评分分布直方图"""
    if not ratings:
        return ""
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(ratings, bins=10, range=(0, 10), color="#4C72B0", edgecolor="white", alpha=0.85)
    ax.set_xlabel("评分", fontsize=12)
    ax.set_ylabel("电影数量", fontsize=12)
    ax.set_title(f"{user_name} 的评分分布" if user_name else "评分分布", fontsize=14)
    ax.set_xlim(0, 10)
    ax.grid(axis="y", alpha=0.3)
    path = os.path.join(CHART_DIR, "rating_distribution.png")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def plot_genre_preference(genres: List[tuple], user_name: str = "") -> str:
    """绘制用户类型偏好柱状图"""
    if not genres:
        return ""
    labels = [g[0] for g in genres]
    values = [g[1] for g in genres]
    colors = plt.cm.Set3(range(len(labels)))
    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.bar(range(len(labels)), values, color=colors, edgecolor="white")
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=10)
    ax.set_ylabel("偏好评分均值", fontsize=12)
    ax.set_title(f"{user_name} 的类型偏好" if user_name else "类型偏好", fontsize=14)
    for bar, val in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.1,
                str(val), ha="center", va="bottom", fontsize=9)
    ax.grid(axis="y", alpha=0.3)
    path = os.path.join(CHART_DIR, "genre_preference.png")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def plot_genre_distribution(movies: List[Movie]) -> str:
    """绘制电影库类型分布饼图"""
    genre_count: Dict[str, int] = {}
    for m in movies:
        for g in m.genres:
            genre_count[g] = genre_count.get(g, 0) + 1
    if not genre_count:
        return ""
    labels = list(genre_count.keys())
    sizes = list(genre_count.values())
    fig, ax = plt.subplots(figsize=(8, 8))
    wedges, texts, autotexts = ax.pie(
        sizes, labels=labels, autopct="%1.1f%%",
        colors=plt.cm.Pastel2(range(len(labels))),
        textprops={"fontsize": 9},
    )
    ax.set_title("电影类型分布", fontsize=14)
    path = os.path.join(CHART_DIR, "genre_distribution.png")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def plot_rating_comparison(stats: dict) -> str:
    """绘制评分矩阵统计概览"""
    if not stats:
        return ""
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.axis("off")
    text = "\n".join(f"{k}: {v}" for k, v in stats.items())
    ax.text(0.5, 0.5, text, transform=ax.transAxes, fontsize=12,
            verticalalignment="center", horizontalalignment="center",
            fontfamily="monospace",
            bbox=dict(boxstyle="round", facecolor="#f0f0f0", alpha=0.8))
    ax.set_title("评分矩阵统计", fontsize=14)
    path = os.path.join(CHART_DIR, "matrix_stats.png")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path
