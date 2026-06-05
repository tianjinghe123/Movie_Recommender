"""函数封装推荐算法 + numpy 评分矩阵 + 余弦相似度协同过滤"""

import math
import numpy as np
from typing import List, Dict, Tuple, Optional
from .models import Movie, User, Recommender


def compute_genre_match(movie: Movie, user: User, all_movies: Dict[int, Movie]) -> float:
    """基于内容：计算电影与用户类型偏好的匹配度"""
    favorites = user.get_favorite_genres(all_movies)
    if not favorites:
        return 0.0
    fav_genres = {g: s for g, s in favorites}
    score = 0.0
    for genre in movie.genres:
        score += fav_genres.get(genre, 0.0)
    return round(score / max(len(movie.genres), 1), 2)


def content_based_recommend(
    user: User,
    recommender: Recommender,
    top_n: int = 10,
) -> List[Tuple[Movie, float]]:
    """基于内容的推荐：根据用户高评分电影的类型偏好推荐"""
    rated_ids = set(user.ratings.keys())
    candidates = []
    for movie in recommender.movies.values():
        if movie.movie_id in rated_ids:
            continue
        match = compute_genre_match(movie, user, recommender.movies)
        if match > 0:
            candidates.append((movie, match * movie.rating))
    candidates.sort(key=lambda x: x[1], reverse=True)
    return candidates[:top_n]


def build_rating_matrix(recommender: Recommender) -> Tuple[np.ndarray, List[int], List[int]]:
    """numpy 构建用户-电影评分矩阵"""
    user_ids = sorted(recommender.users.keys())
    movie_ids = sorted(recommender.movies.keys())
    if not user_ids or not movie_ids:
        return np.array([]), user_ids, movie_ids

    user_idx = {uid: i for i, uid in enumerate(user_ids)}
    movie_idx = {mid: j for j, mid in enumerate(movie_ids)}

    matrix = np.full((len(user_ids), len(movie_ids)), np.nan)
    for uid, user in recommender.users.items():
        for mid, score in user.ratings.items():
            if mid in movie_idx:
                matrix[user_idx[uid], movie_idx[mid]] = score

    return matrix, user_ids, movie_ids


def cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
    """计算两个向量的余弦相似度"""
    mask = ~np.isnan(vec1) & ~np.isnan(vec2)
    if np.sum(mask) < 2:
        return 0.0
    a, b = vec1[mask], vec2[mask]
    dot = np.dot(a, b)
    norm = np.linalg.norm(a) * np.linalg.norm(b)
    if norm == 0:
        return 0.0
    return float(dot / norm)


def collaborative_filtering(
    target_user_id: int,
    recommender: Recommender,
    top_n: int = 10,
) -> List[Tuple[Movie, float]]:
    """基于余弦相似度的协同过滤推荐算法"""
    matrix, user_ids, movie_ids = build_rating_matrix(recommender)
    if matrix.size == 0 or target_user_id not in user_ids:
        return content_based_recommend(
            recommender.get_user(target_user_id), recommender, top_n,
        )

    target_idx = user_ids.index(target_user_id)
    target_vec = matrix[target_idx]
    rated_movies = set(
        movie_ids[j] for j in range(len(movie_ids)) if not np.isnan(target_vec[j])
    )

    # 计算目标用户与其他用户的相似度
    similarities: List[Tuple[int, float]] = []
    for i, uid in enumerate(user_ids):
        if uid == target_user_id:
            continue
        sim = cosine_similarity(target_vec, matrix[i])
        if sim > 0:
            similarities.append((uid, sim))
    similarities.sort(key=lambda x: x[1], reverse=True)
    top_similar = similarities[: min(20, len(similarities))]

    if not top_similar:
        return content_based_recommend(
            recommender.get_user(target_user_id), recommender, top_n,
        )

    # 预测未评分电影的得分
    predictions: Dict[int, Tuple[float, float]] = {}  # movie_id -> (weighted_sum, sim_sum)
    for uid, sim in top_similar:
        user = recommender.get_user(uid)
        if not user:
            continue
        for mid, score in user.ratings.items():
            if mid in rated_movies:
                continue
            if mid not in predictions:
                predictions[mid] = (0.0, 0.0)
            ws, ss = predictions[mid]
            predictions[mid] = (ws + sim * score, ss + sim)

    result = []
    for mid, (ws, ss) in predictions.items():
        if ss > 0:
            predicted = ws / ss
            movie = recommender.get_movie(mid)
            if movie:
                result.append((movie, round(predicted, 2)))

    result.sort(key=lambda x: x[1], reverse=True)
    return result[:top_n]


def recommend(
    user_id: int,
    recommender: Recommender,
    top_n: int = 10,
    use_collaborative: bool = True,
) -> List[Tuple[Movie, float]]:
    """综合推荐：协同过滤 + 基于内容的混合推荐"""
    user = recommender.get_user(user_id)
    if not user or user.rated_count == 0:
        return []

    if use_collaborative and len(recommender.users) >= 2:
        cf_result = collaborative_filtering(user_id, recommender, top_n)
        if cf_result:
            return cf_result

    return content_based_recommend(user, recommender, top_n)


def matrix_stats(recommender: Recommender) -> dict:
    """numpy 评分矩阵运算与分析"""
    matrix, user_ids, movie_ids = build_rating_matrix(recommender)
    if matrix.size == 0:
        return {}

    valid_mask = ~np.isnan(matrix)
    all_scores = matrix[valid_mask]

    if all_scores.size == 0:
        return {}

    stats = {
        "总评分数": int(all_scores.size),
        "平均分": round(float(np.mean(all_scores)), 2),
        "中位数": round(float(np.median(all_scores)), 2),
        "标准差": round(float(np.std(all_scores)), 2),
        "最高分": round(float(np.max(all_scores)), 2),
        "最低分": round(float(np.min(all_scores)), 2),
        "用户数": len(user_ids),
        "电影数": len(movie_ids),
        "矩阵密度": f"{round(float(np.sum(valid_mask)) / matrix.size * 100, 1)}%",
    }

    # 每个用户的平均评分
    user_means = np.nanmean(matrix, axis=1)
    stats["用户平均评分范围"] = f"{round(float(np.min(user_means)), 1)} - {round(float(np.max(user_means)), 1)}"

    # 每部电影的平均评分
    movie_means = np.nanmean(matrix, axis=0)
    stats["电影平均评分范围"] = f"{round(float(np.min(movie_means)), 1)} - {round(float(np.max(movie_means)), 1)}"

    return stats
