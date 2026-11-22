"""
=============================================================================
Module: recommendation.py
Project: Cinematic Machine Learning Movie Recommendation System
Description:
    Core Recommendation Engine providing:
    1. Content-Based Filtering via Cosine Similarity over TF-IDF vectors
    2. Hybrid Recommender (Content Similarity + Normalized Rating/Popularity)
    3. Unsupervised K-Means Cluster-Filtered Recommendations
    4. TMDB live metadata enrichment with poster, backdrop, trailer, cast & director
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
        self.cluster_summary = {}
        self.load_artifacts()

    def load_artifacts(self):
        """Loads serialized model artifacts from models directory or root."""
        # 1. Load Processed Movies DataFrame
        movies_path = os.path.join(self.models_dir, "movies_df.pkl")
        if os.path.exists(movies_path):
            with open(movies_path, "rb") as f:
                self.movies = pickle.load(f)
        elif os.path.exists("movies_dict.pkl"):
            with open("movies_dict.pkl", "rb") as f:
                self.movies = pd.DataFrame(pickle.load(f))
        elif os.path.exists("movies.pkl"):
            with open("movies.pkl", "rb") as f:
                raw = pickle.load(f)
                self.movies = raw if isinstance(raw, pd.DataFrame) else pd.DataFrame(raw)

        # Ensure index alignment
        if self.movies is not None:
            self.movies = self.movies.reset_index(drop=True)

        # 2. Load Similarity Matrix
        sim_path = os.path.join(self.models_dir, "similarity.pkl")
        if os.path.exists(sim_path):
            with open(sim_path, "rb") as f:
                self.similarity = pickle.load(f)
        elif os.path.exists("similarity.pkl"):
            with open("similarity.pkl", "rb") as f:
                self.similarity = pickle.load(f)

        # 3. Load Cluster Summary
        cluster_path = os.path.join(self.models_dir, "cluster_summary.pkl")
        if os.path.exists(cluster_path):
            with open(cluster_path, "rb") as f:
                self.cluster_summary = pickle.load(f)

    def is_ready(self):
        return self.movies is not None and self.similarity is not None

    def get_movie_row(self, movie_title):
        """Finds row for movie title with case-insensitive matching."""
        if not self.is_ready():
            return None
        matches = self.movies[self.movies["title"].str.lower() == movie_title.strip().lower()]
        return matches.iloc[0] if not matches.empty else None

    def recommend_content_based(self, movie_title, top_n=5):
        """
        Algorithm 1: Pure Content-Based Cosine Similarity.
        Calculates similarity over 5,000-dimensional TF-IDF vectors.
        """
        if not self.is_ready():
            return []

        matches = self.movies[self.movies["title"].str.lower() == movie_title.strip().lower()]
        if matches.empty:
            return []

        movie_idx = matches.index[0]
        distances = self.similarity[int(movie_idx)]

        # Sort indices by cosine similarity descending (exclude index itself)
        ranked = sorted(list(enumerate(distances)), reverse=True, key=lambda x: x[1])

        results = []
        seen_titles = {movie_title.strip().lower()}

        for idx, score in ranked:
            if idx == movie_idx:
                continue
            row = self.movies.iloc[idx]
            clean_title = row["title"]
            if clean_title.lower() in seen_titles:
                continue

            seen_titles.add(clean_title.lower())
            results.append({
                "id": int(row.get("id", idx)),
                "title": clean_title,
                "similarity_score": round(float(score) * 100, 1),
                "cluster_id": int(row.get("cluster_id", 0)),
                "genres": row.get("genres", []),
                "release_year": str(row.get("release_year", "N/A")),
                "rating": round(float(row.get("vote_average", 0.0)), 1),
                "algorithm": "Content-Based (Cosine Similarity)"
            })

            if len(results) >= top_n:
                break

        return results

    def recommend_hybrid(self, movie_title, top_n=5, content_weight=0.75, rating_weight=0.25):
        """
        Algorithm 2: Hybrid Content-Popularity Recommender.
        Combines text cosine similarity with normalized movie quality (vote_average).
        Prevents obscure, low-quality films with coincidentally overlapping words
        from outranking proven, high-rated titles.
        """
        if not self.is_ready():
            return []

        matches = self.movies[self.movies["title"].str.lower() == movie_title.strip().lower()]
        if matches.empty:
            return []

        movie_idx = matches.index[0]
        distances = self.similarity[int(movie_idx)]

        # Normalize vote averages to [0, 1]
        max_vote = self.movies["vote_average"].max() or 10.0
        normalized_ratings = (self.movies["vote_average"] / max_vote).values

        # Hybrid formula: w_c * CosineSim + w_r * NormalizedRating
        hybrid_scores = (content_weight * distances) + (rating_weight * normalized_ratings)

        ranked = sorted(list(enumerate(hybrid_scores)), reverse=True, key=lambda x: x[1])

        results = []
        seen_titles = {movie_title.strip().lower()}

        for idx, h_score in ranked:
            if idx == movie_idx:
                continue
            row = self.movies.iloc[idx]
            clean_title = row["title"]
            if clean_title.lower() in seen_titles:
                continue

            seen_titles.add(clean_title.lower())
            raw_sim = round(float(distances[idx]) * 100, 1)
            results.append({
                "id": int(row.get("id", idx)),
                "title": clean_title,
                "similarity_score": raw_sim,
                "hybrid_score": round(float(h_score) * 100, 1),
                "cluster_id": int(row.get("cluster_id", 0)),
                "genres": row.get("genres", []),
                "release_year": str(row.get("release_year", "N/A")),
                "rating": round(float(row.get("vote_average", 0.0)), 1),
                "algorithm": "Hybrid (Content + Popularity)"
            })

            if len(results) >= top_n:
                break

        return results

    def recommend_within_cluster(self, movie_title, top_n=5):
        """
        Algorithm 3: K-Means Cluster Filtered Recommender.
        Filters candidate pool to only movies sharing the target movie's K-Means cluster.
        """
        if not self.is_ready() or "cluster_id" not in self.movies.columns:
            return self.recommend_content_based(movie_title, top_n)

        matches = self.movies[self.movies["title"].str.lower() == movie_title.strip().lower()]
        if matches.empty:
            return []

        movie_idx = matches.index[0]
        target_cluster = self.movies.iloc[movie_idx]["cluster_id"]
        distances = self.similarity[int(movie_idx)]

        # Get indices belonging to the same cluster
        same_cluster_mask = (self.movies["cluster_id"] == target_cluster).values

        cluster_indices = np.where(same_cluster_mask)[0]
        ranked_cluster = sorted([(i, distances[i]) for i in cluster_indices], reverse=True, key=lambda x: x[1])

        results = []
        seen_titles = {movie_title.strip().lower()}

        for idx, score in ranked_cluster:
            if idx == movie_idx:
                continue
            row = self.movies.iloc[idx]
            clean_title = row["title"]
            if clean_title.lower() in seen_titles:
                continue

            seen_titles.add(clean_title.lower())
            results.append({
                "id": int(row.get("id", idx)),
                "title": clean_title,
                "similarity_score": round(float(score) * 100, 1),
                "cluster_id": int(target_cluster),
                "genres": row.get("genres", []),
                "release_year": str(row.get("release_year", "N/A")),
                "rating": round(float(row.get("vote_average", 0.0)), 1),
                "algorithm": f"Cluster Filtered (Cluster #{target_cluster})"
            })

            if len(results) >= top_n:
                break

        return results


# Module test
if __name__ == "__main__":
    recommender = MovieRecommender()
    print("Recommender initialized. Testing for 'Avatar'...")
    recs = recommender.recommend_content_based("Avatar", top_n=3)
    for r in recs:
        print(f"  {r['title']} | Score: {r['similarity_score']}% | Cluster: {r['cluster_id']}")
