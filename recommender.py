import numpy as np
from typing import List, Dict, Tuple, Optional
from sklearn.metrics.pairwise import cosine_similarity
from models.movie import Movie
from models.user import User
from models.rating import Rating


def get_user_profile(user: User, movies: Dict[int, Movie]) -> Dict[str, float]:
    """根据用户的高评分电影计算类型偏好权重向量 (User Profile)"""
    genre_scores = {}
    genre_counts = {}
    for mid, score in user.ratings.items():
        # 用户评分在 6.0 以上视为喜欢该类型
        if score >= 6.0 and mid in movies:
            movie = movies[mid]
            genres = [g.strip() for g in movie.genre.split(",") if g.strip()]
            for g in genres:
                genre_scores[g] = genre_scores.get(g, 0.0) + score
                genre_counts[g] = genre_counts.get(g, 0) + 1
    
    profile = {}
    for g in genre_scores:
        profile[g] = round(genre_scores[g] / genre_counts[g], 2)
    return profile


class Recommender:
    """推荐器类：封装协同过滤与基于内容的推荐算法"""
    
    def __init__(self, movies: Dict[int, Movie] = None, users: Dict[int, User] = None):
        self._movies: Dict[int, Movie] = movies if movies is not None else {}
        self._users: Dict[int, User] = users if users is not None else {}

    def add_movie(self, movie: Movie) -> None:
        self._movies[movie.movie_id] = movie

    def add_user(self, user: User) -> None:
        self._users[user.user_id] = user

    def get_movie(self, movie_id: int) -> Optional[Movie]:
        return self._movies.get(movie_id)

    def get_user(self, user_id: int) -> Optional[User]:
        return self._users.get(user_id)

    @property
    def movies(self) -> Dict[int, Movie]:
        return dict(self._movies)

    @property
    def users(self) -> Dict[int, User]:
        return dict(self._users)

    def build_rating_matrix(self) -> Tuple[np.ndarray, List[int], List[int]]:
        """NumPy 构建用户-电影评分矩阵，并进行均值中心化及缺失值填充处理"""
        user_ids = sorted(self._users.keys())
        movie_ids = sorted(self._movies.keys())
        if not user_ids or not movie_ids:
            return np.array([]), user_ids, movie_ids

        user_idx = {uid: i for i, uid in enumerate(user_ids)}
        movie_idx = {mid: j for j, mid in enumerate(movie_ids)}

        # 1. 填充原始矩阵
        matrix = np.full((len(user_ids), len(movie_ids)), np.nan)
        for uid, user in self._users.items():
            for mid, score in user.ratings.items():
                if mid in movie_idx:
                    matrix[user_idx[uid], movie_idx[mid]] = score

        # 2. 缺失值填充与中心化处理
        # 计算每个用户的平均评分，如果用户没有打分，则默认为全局平均分（或0）
        user_means = np.nanmean(matrix, axis=1)
        global_mean = np.nanmean(matrix) if not np.isnan(np.nanmean(matrix)) else 5.0
        user_means[np.isnan(user_means)] = global_mean

        # 中心化处理：评分减去用户均值，并将 NaN (缺失值) 填充为 0
        matrix_centered = matrix - user_means[:, np.newaxis]
        matrix_centered[np.isnan(matrix_centered)] = 0.0

        return matrix_centered, user_ids, movie_ids

    def calculate_similarity(self, target_user_id: int) -> List[Tuple[int, float]]:
        """使用 sklearn.metrics.pairwise.cosine_similarity 计算目标用户与其他所有用户的相似度"""
        matrix_centered, user_ids, movie_ids = self.build_rating_matrix()
        if matrix_centered.size == 0 or target_user_id not in user_ids:
            return []

        target_idx = user_ids.index(target_user_id)
        target_vector = matrix_centered[target_idx].reshape(1, -1)

        # 一次性计算目标用户与所有其他用户的余弦相似度
        sim_scores = cosine_similarity(target_vector, matrix_centered)[0]

        similarities = []
        for idx, uid in enumerate(user_ids):
            if uid == target_user_id:
                continue
            sim = float(sim_scores[idx])
            if sim > 0:
                similarities.append((uid, round(sim, 4)))

        # 降序排列
        similarities.sort(key=lambda x: x[1], reverse=True)
        return similarities

    def recommend_movies(
        self,
        user_id: int,
        top_n: int = 10,
        use_collaborative: bool = True
    ) -> List[Tuple[Movie, float, str]]:
        """混合推荐算法接口，返回列表包含: (Movie对象, 预测评分, 推荐理由)"""
        user = self.get_user(user_id)
        if not user or user.rated_count == 0:
            return []

        rated_movies = set(user.ratings.keys())

        if use_collaborative:
            # 1. 协同过滤推荐
            sim_users = self.calculate_similarity(user_id)
            if not sim_users:
                # 相似用户不足，退化到基于内容推荐
                return self.recommend_movies(user_id, top_n, use_collaborative=False)

            # 选取 Top 15 相似用户
            top_sim_users = sim_users[:15]
            sim_dict = {uid: sim for uid, sim in top_sim_users}

            # 累加相似用户的打分
            predictions: Dict[int, Tuple[float, float]] = {}  # movie_id -> (weighted_sum, sim_sum)
            for uid, sim in top_sim_users:
                sim_user = self.get_user(uid)
                if not sim_user:
                    continue
                for mid, score in sim_user.ratings.items():
                    if mid in rated_movies:
                        continue
                    if mid not in predictions:
                        predictions[mid] = (0.0, 0.0)
                    ws, ss = predictions[mid]
                    predictions[mid] = (ws + sim * score, ss + sim)

            candidates = []
            for mid, (ws, ss) in predictions.items():
                if ss > 0:
                    pred_score = round(ws / ss, 2)
                    movie = self.get_movie(mid)
                    if movie:
                        # 寻找最相似的用户作为理由支撑
                        best_sim_user = top_sim_users[0][0]
                        best_sim_val = top_sim_users[0][1]
                        reason = f"协同过滤算法发现您和【用户 {best_sim_user}】最相似 (相似度 {int(best_sim_val * 100)}%)，他非常喜欢此片。"
                        candidates.append((movie, pred_score, reason))

            candidates.sort(key=lambda x: x[1], reverse=True)
            return candidates[:top_n]

        else:
            # 2. 基于内容的推荐
            profile = get_user_profile(user, self._movies)
            if not profile:
                return []

            candidates = []
            for movie in self._movies.values():
                if movie.movie_id in rated_movies:
                    continue

                movie_genres = [g.strip() for g in movie.genre.split(",") if g.strip()]
                match_score = 0.0
                matched_genres = []
                for mg in movie_genres:
                    if mg in profile:
                        match_score += profile[mg]
                        matched_genres.append(mg)

                if match_score > 0:
                    avg_match = round(match_score / max(len(movie_genres), 1), 2)
                    # 综合相似度与电影本身的评分
                    final_score = round(avg_match * movie.rating, 2)
                    reason = f"基于内容推荐，它高度契合您喜爱的电影类型: {'、'.join(matched_genres[:3])}。"
                    candidates.append((movie, final_score, reason))

            candidates.sort(key=lambda x: x[1], reverse=True)
            return candidates[:top_n]

    def get_all_movies_personalized(self, user_id: int) -> List[Tuple[Movie, float, str]]:
        """获取所有电影并打上个性化推荐预测分和推荐理由，按照推荐分降序排序"""
        user = self.get_user(user_id)
        if not user:
            # 如果用户不存在，直接按平均分排序
            return [(m, m.rating, "热门高分推荐") for m in self._movies.values()]

        rated_movies = user.ratings  # Dict[int, float]
        
        # 1. 计算协同过滤预测
        sim_users = self.calculate_similarity(user_id)
        cf_predictions = {}
        top_sim_users = sim_users[:15]
        
        if top_sim_users:
            # 预测未看电影的分数
            predictions: Dict[int, Tuple[float, float]] = {}  # movie_id -> (weighted_sum, sim_sum)
            for uid, sim in top_sim_users:
                sim_user = self.get_user(uid)
                if not sim_user:
                    continue
                for mid, score in sim_user.ratings.items():
                    if mid not in predictions:
                        predictions[mid] = (0.0, 0.0)
                    ws, ss = predictions[mid]
                    predictions[mid] = (ws + sim * score, ss + sim)
            
            for mid, (ws, ss) in predictions.items():
                if ss > 0:
                    cf_predictions[mid] = round(ws / ss, 2)

        # 2. 计算基于内容的推荐特征
        profile = get_user_profile(user, self._movies)

        # 3. 对每一部电影打分与包装
        results = []
        for mid, movie in self._movies.items():
            if mid in rated_movies:
                # 用户已经评分的电影
                actual_score = rated_movies[mid]
                results.append((movie, actual_score, f"您在历史记录中给出了 {actual_score} 分的评价。"))
                continue
                
            # 计算预测分
            pred_score = 0.0
            reason = ""
            
            # 优先采用协同过滤预测分
            if mid in cf_predictions:
                pred_score = cf_predictions[mid]
                best_sim_user = top_sim_users[0][0]
                best_sim_val = top_sim_users[0][1]
                reason = f"协同过滤算法发现您和【用户 {best_sim_user}】最相似 (相似度 {int(best_sim_val * 100)}%)，他非常喜欢此片。"
            
            # 其次采用基于内容预测分
            elif profile:
                movie_genres = [g.strip() for g in movie.genre.split(",") if g.strip()]
                match_score = 0.0
                matched_genres = []
                for mg in movie_genres:
                    if mg in profile:
                        match_score += profile[mg]
                        matched_genres.append(mg)
                if match_score > 0:
                    avg_match = round(match_score / max(len(movie_genres), 1), 2)
                    pred_score = round(avg_match * movie.rating, 2)
                    reason = f"基于内容推荐，它高度契合您喜爱的电影类型: {'、'.join(matched_genres[:3])}。"
            
            # 兜底采用电影自身评分
            if pred_score == 0.0:
                pred_score = round(movie.rating, 2)
                reason = f"该片在系统平均评分为 {movie.rating} 分，为您推荐的高分好片。"
                
            results.append((movie, pred_score, reason))
            
        # 降序排列
        results.sort(key=lambda x: x[1], reverse=True)
        return results


def matrix_stats_numpy(recommender: Recommender) -> dict:
    """使用 NumPy 数组分析评分矩阵的分布与稀疏度"""
    user_ids = sorted(recommender.users.keys())
    movie_ids = sorted(recommender.movies.keys())
    if not user_ids or not movie_ids:
        return {}

    user_idx = {uid: i for i, uid in enumerate(user_ids)}
    movie_idx = {mid: j for j, mid in enumerate(movie_ids)}

    # 构建矩阵
    matrix = np.full((len(user_ids), len(movie_ids)), np.nan)
    for uid, user in recommender.users.items():
        for mid, score in user.ratings.items():
            if mid in movie_idx:
                matrix[user_idx[uid], movie_idx[mid]] = score

    # 矩阵均值与非空元素分析
    valid_mask = ~np.isnan(matrix)
    all_scores = matrix[valid_mask]
    if all_scores.size == 0:
        return {}

    user_means = np.nanmean(matrix, axis=1)
    user_means[np.isnan(user_means)] = 0.0

    movie_means = np.nanmean(matrix, axis=0)
    movie_means[np.isnan(movie_means)] = 0.0

    stats = {
        "评分总数": int(all_scores.size),
        "平均分": round(float(np.mean(all_scores)), 2),
        "中位数": round(float(np.median(all_scores)), 2),
        "标准差": round(float(np.std(all_scores)), 2),
        "最高评分": round(float(np.max(all_scores)), 2),
        "最低评分": round(float(np.min(all_scores)), 2),
        "用户总数": len(user_ids),
        "电影总数": len(movie_ids),
        "稀疏度": f"{round((1 - (all_scores.size / matrix.size)) * 100, 2)}%",
        "矩阵密度": f"{round((all_scores.size / matrix.size) * 100, 2)}%",
        "用户平均分范围": f"{round(float(np.min(user_means)), 1)} - {round(float(np.max(user_means)), 1)}",
        "电影平均分范围": f"{round(float(np.min(movie_means[movie_means > 0])), 1)} - {round(float(np.max(movie_means)), 1)}"
    }
    return stats
