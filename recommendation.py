"""
=============================================================================
Module: recommendation.py
Project: Cinematic Machine Learning Movie Recommendation System
Description:
    Core Recommendation Engine providing:
    1. Content-Based Filtering via Cosine Similarity over TF-IDF vectors
    2. Hybrid Recommender (Content Similarity + Normalized Rating/Popularity)
    3. Unsupervised K-Means Cluster-Filtered Recommendations
    4. Low-memory Top-K neighbor index with lazy full-matrix fallback
=============================================================================
"""

import os
import pickle
import numpy as np
import pandas as pd


class MovieRecommender:
    """
    Modular Machine Learning Recommender Engine.
    Supports Content-Based, Cluster-Based, and Hybrid Recommendation Algorithms.
    """

    def __init__(self, models_dir="models"):
        self.models_dir = models_dir
        self.movies = None
        self.similarity = None
        self._top_k_indices = None
        self._top_k_scores = None
        self.cluster_summary = {}
        self._title_to_idx = {}
        self._id_to_idx = {}
        self._titles_list = []
        self._titles_lower = []
        self.load_artifacts()

    def load_artifacts(self):
        """Loads lightweight runtime model artifacts, falling back to full artifacts."""
        # 1. Load Lightweight Runtime Movies DataFrame (falls back to full movies_df.pkl)
        runtime_path = os.path.join(self.models_dir, "movies_runtime.pkl")
        movies_path = os.path.join(self.models_dir, "movies_df.pkl")

        if os.path.exists(runtime_path):
            with open(runtime_path, "rb") as f:
                self.movies = pickle.load(f)
        elif os.path.exists(movies_path):
            with open(movies_path, "rb") as f:
                self.movies = pickle.load(f)
        elif os.path.exists("movies_dict.pkl"):
            with open("movies_dict.pkl", "rb") as f:
                self.movies = pd.DataFrame(pickle.load(f))
        elif os.path.exists("movies.pkl"):
            with open("movies.pkl", "rb") as f:
                raw = pickle.load(f)
                self.movies = raw if isinstance(raw, pd.DataFrame) else pd.DataFrame(raw)

        if self.movies is not None:
            self.movies = self.movies.reset_index(drop=True)
            self._build_indexes()

        # 2. Load Compact Top-K Neighbors (~1.4 MB) instead of full 90 MB similarity matrix
        top_k_path = os.path.join(self.models_dir, "top_k_neighbors.npz")
        if os.path.exists(top_k_path):
            with np.load(top_k_path) as data:
                self._top_k_indices = data["indices"]
                self._top_k_scores = data["scores"]
        else:
            self.ensure_similarity_matrix()

        # 3. Load Cluster Summary
        cluster_path = os.path.join(self.models_dir, "cluster_summary.pkl")
        if os.path.exists(cluster_path):
            with open(cluster_path, "rb") as f:
                self.cluster_summary = pickle.load(f)

    def _build_indexes(self):
        """Precomputes O(1) title/ID lookup maps and lowercase titles list."""
        titles = self.movies["title"].astype(str).tolist()
        ids = self.movies["id"].tolist()
        self._titles_list = titles
        self._titles_lower = [t.strip().lower() for t in titles]
        self._title_to_idx = {}
        self._id_to_idx = {}
        for idx, (t_low, mid) in enumerate(zip(self._titles_lower, ids)):
            if t_low not in self._title_to_idx:
                self._title_to_idx[t_low] = idx
            try:
                int_id = int(mid)
                if int_id not in self._id_to_idx:
                    self._id_to_idx[int_id] = idx
            except (TypeError, ValueError):
                pass

    def ensure_similarity_matrix(self):
        """Lazy-loads the full pairwise cosine similarity matrix when required."""
        if self.similarity is not None:
            return self.similarity
        sim_path = os.path.join(self.models_dir, "similarity.pkl")
        if os.path.exists(sim_path):
            with open(sim_path, "rb") as f:
                self.similarity = pickle.load(f)
        elif os.path.exists("similarity.pkl"):
            with open("similarity.pkl", "rb") as f:
                self.similarity = pickle.load(f)
        return self.similarity

    def is_ready(self):
        return self.movies is not None and (
            self._top_k_indices is not None or self.similarity is not None
        )

    def get_all_titles(self):
        """Returns cached list of all movie titles."""
        return self._titles_list

    def get_movie_row(self, movie_title):
        """Finds row for movie title with O(1) case-insensitive matching."""
        if self.movies is None or not movie_title:
            return None
        idx = self._title_to_idx.get(str(movie_title).strip().lower())
        return self.movies.iloc[idx] if idx is not None else None

    def get_movie_row_by_id(self, movie_id):
        """Finds row for movie ID with O(1) integer lookup."""
        if self.movies is None or movie_id is None:
            return None
        try:
            idx = self._id_to_idx.get(int(movie_id))
        except (TypeError, ValueError):
            return None
        return self.movies.iloc[idx] if idx is not None else None

    def search_titles(self, query, limit=8, offset=0):
        """
        Safe, non-regex case-insensitive movie title search.
        Ranks exact matches first, then prefix matches, then substring matches.
        Returns (paginated_items, total_matches).
        """
        if self.movies is None or not query:
            return [], 0
        q_low = str(query).strip().lower()
        if not q_low:
            return [], 0

        exact = []
        prefix = []
        substring = []
        for idx, t_low in enumerate(self._titles_lower):
            if t_low == q_low:
                exact.append(idx)
            elif t_low.startswith(q_low):
                prefix.append(idx)
            elif q_low in t_low:
                substring.append(idx)

        all_indices = exact + prefix + substring
        total = len(all_indices)
        page_indices = all_indices[offset : offset + limit]
        items = [
            (int(self.movies.iloc[i]["id"]), self._titles_list[i])
            for i in page_indices
        ]
        return items, total

    def resolve_title(self, movie_title):
        """Resolves exact or partial case-insensitive title match safely."""
        if self.movies is None or not movie_title:
            return None
        q_low = str(movie_title).strip().lower()
        if q_low in self._title_to_idx:
            return self._titles_list[self._title_to_idx[q_low]]
        for idx, t_low in enumerate(self._titles_lower):
            if q_low in t_low:
                return self._titles_list[idx]
        return None

    def _format_recommendation(self, idx, score, algorithm):
        row = self.movies.iloc[int(idx)]
        return {
            "id": int(row.get("id", idx)),
            "title": row["title"],
            "similarity_score": round(float(score) * 100, 1),
            "cluster_id": int(row.get("cluster_id", 0)),
            "genres": row.get("genres", []),
            "release_year": str(row.get("release_year", "N/A")),
            "rating": round(float(row.get("vote_average", 0.0)), 1),
            "algorithm": algorithm,
        }

    def recommend_content_based(self, movie_title, top_n=5):
        """
        Algorithm 1: Pure Content-Based Cosine Similarity.
        Uses precomputed Top-K neighbor index for O(1) inference when available.
        """
        if not self.is_ready() or not movie_title or top_n <= 0:
            return []

        key = str(movie_title).strip().lower()
        movie_idx = self._title_to_idx.get(key)
        if movie_idx is None:
            return []

        # Fast path using compact Top-K index
        if (
            self._top_k_indices is not None
            and self._top_k_scores is not None
            and top_n <= self._top_k_indices.shape[1]
        ):
            neighbor_indices = self._top_k_indices[movie_idx]
            neighbor_scores = self._top_k_scores[movie_idx]
            results = []
            seen_titles = {key}
            for idx, score in zip(neighbor_indices, neighbor_scores):
                idx_int = int(idx)
                if idx_int == movie_idx:
                    continue
                clean_title = self._titles_list[idx_int]
                t_low = clean_title.strip().lower()
                if t_low in seen_titles:
                    continue
                seen_titles.add(t_low)
                results.append(
                    self._format_recommendation(
                        idx_int, score, "Content-Based (Cosine Similarity)"
                    )
                )
                if len(results) >= top_n:
                    break
            return results

        # Fallback path using full similarity matrix
        sim = self.ensure_similarity_matrix()
        if sim is None:
            return []

        distances = sim[int(movie_idx)]
        ranked_indices = np.argsort(distances)[::-1]

        results = []
        seen_titles = {key}
        for idx in ranked_indices:
            idx_int = int(idx)
            if idx_int == movie_idx:
                continue
            clean_title = self._titles_list[idx_int]
            t_low = clean_title.strip().lower()
            if t_low in seen_titles:
                continue
            seen_titles.add(t_low)
            results.append(
                self._format_recommendation(
                    idx_int, distances[idx_int], "Content-Based (Cosine Similarity)"
                )
            )
            if len(results) >= top_n:
                break

        return results

    def recommend_hybrid(self, movie_title, top_n=5, content_weight=0.75, rating_weight=0.25):
        """
        Algorithm 2: Hybrid Content-Popularity Recommender.
        Combines text cosine similarity with normalized movie quality (vote_average).
        """
        if self.movies is None or not movie_title or top_n <= 0:
            return []
        sim = self.ensure_similarity_matrix()
        if sim is None:
            return []

        key = str(movie_title).strip().lower()
        movie_idx = self._title_to_idx.get(key)
        if movie_idx is None:
            return []

        distances = sim[int(movie_idx)]
        max_vote = self.movies["vote_average"].max() or 10.0
        normalized_ratings = (self.movies["vote_average"] / max_vote).values
        hybrid_scores = (content_weight * distances) + (rating_weight * normalized_ratings)

        ranked_indices = np.argsort(hybrid_scores)[::-1]
        results = []
        seen_titles = {key}

        for idx in ranked_indices:
            idx_int = int(idx)
            if idx_int == movie_idx:
                continue
            clean_title = self._titles_list[idx_int]
            t_low = clean_title.strip().lower()
            if t_low in seen_titles:
                continue
            seen_titles.add(t_low)
            rec = self._format_recommendation(
                idx_int, distances[idx_int], "Hybrid (Content + Popularity)"
            )
            rec["hybrid_score"] = round(float(hybrid_scores[idx_int]) * 100, 1)
            results.append(rec)
            if len(results) >= top_n:
                break

        return results

    def recommend_within_cluster(self, movie_title, top_n=5):
        """
        Algorithm 3: K-Means Cluster Filtered Recommender.
        Filters candidate pool to only movies sharing the target movie's K-Means cluster.
        """
        if self.movies is None or "cluster_id" not in self.movies.columns:
            return self.recommend_content_based(movie_title, top_n)
        sim = self.ensure_similarity_matrix()
        if sim is None:
            return self.recommend_content_based(movie_title, top_n)

        key = str(movie_title).strip().lower()
        movie_idx = self._title_to_idx.get(key)
        if movie_idx is None:
            return []

        target_cluster = self.movies.iloc[movie_idx]["cluster_id"]
        distances = sim[int(movie_idx)]
        cluster_indices = np.where((self.movies["cluster_id"] == target_cluster).values)[0]
        order = np.argsort(distances[cluster_indices])[::-1]

        results = []
        seen_titles = {key}
        for pos in order:
            idx_int = int(cluster_indices[pos])
            if idx_int == movie_idx:
                continue
            clean_title = self._titles_list[idx_int]
            t_low = clean_title.strip().lower()
            if t_low in seen_titles:
                continue
            seen_titles.add(t_low)
            results.append(
                self._format_recommendation(
                    idx_int,
                    distances[idx_int],
                    f"Cluster Filtered (Cluster #{target_cluster})",
                )
            )
            if len(results) >= top_n:
                break

        return results


if __name__ == "__main__":
    recommender = MovieRecommender()
    print("Recommender initialized. Testing for 'Avatar'...")
    recs = recommender.recommend_content_based("Avatar", top_n=3)
    for r in recs:
        print(f"  {r['title']} | Score: {r['similarity_score']}% | Cluster: {r['cluster_id']}")
