"""
=============================================================================
Module: train_model.py
Project: Cinematic Machine Learning Movie Recommendation System
Description:
    Reproducible Machine Learning Training Pipeline:
    1. Preprocesses raw movie dataset via preprocessing.py
    2. Trains TF-IDF Vectorizer (5,000 feature dimensions)
    3. Computes Pairwise Cosine Similarity matrix
    4. Trains Unsupervised K-Means Clustering for Pattern Recognition
    5. Computes 2D TruncatedSVD / PCA projection for cluster visualization
    6. Saves all trained artifacts into models/ directory
=============================================================================
"""

import os
import json
import pickle
import time
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer, CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.cluster import KMeans
from sklearn.decomposition import TruncatedSVD

from preprocessing import load_and_preprocess_data


def train_and_save_pipeline(output_dir="models"):
    """
    Executes the complete ML training pipeline and serializes model artifacts.
    """
    start_time = time.time()
    os.makedirs(output_dir, exist_ok=True)
    print("=" * 65)
    print("🚀 STARTING CINEMATIC MACHINE LEARNING TRAINING PIPELINE")
    print("=" * 65)

    # ---------------------------------------------------------
    # 1. Preprocessing & Feature Engineering
    # ---------------------------------------------------------
    print("\n[Step 1/5] Loading & Preprocessing Raw Dataset...")
    df, stats = load_and_preprocess_data()
    print(f"  ✓ Cleaned {len(df)} movies across {stats['total_genres']} distinct genres.")
    print(f"  ✓ Total vocabulary size: {stats['vocabulary_size']} unique word stems.")

    # ---------------------------------------------------------
    # 2. Vectorization (TF-IDF & CountVectorizer)
    # ---------------------------------------------------------
    print("\n[Step 2/5] Training TF-IDF & Count Vectorizers...")
    tfidf = TfidfVectorizer(max_features=5000, stop_words="english", norm="l2")
    tfidf_matrix = tfidf.fit_transform(df["tags"])
    print(f"  ✓ TF-IDF Feature Matrix Shape: {tfidf_matrix.shape}")

    # CountVectorizer baseline for comparative evaluation
    cv = CountVectorizer(max_features=5000, stop_words="english")
    cv_matrix = cv.fit_transform(df["tags"])
    print(f"  ✓ CountVectorizer Matrix Shape: {cv_matrix.shape}")

    # ---------------------------------------------------------
    # 3. Cosine Similarity Matrix Computation
    # ---------------------------------------------------------
    print("\n[Step 3/5] Calculating Pairwise Cosine Similarity Matrix...")
    # Using float32 halves RAM usage from ~185MB to ~92MB with identical precision
    similarity_matrix = cosine_similarity(tfidf_matrix).astype(np.float32)
    print(f"  ✓ Cosine Similarity Matrix: {similarity_matrix.shape} (dtype: float32)")

    # ---------------------------------------------------------
    # 4. Pattern Recognition: K-Means Clustering & 2D Projection
    # ---------------------------------------------------------
    print("\n[Step 4/5] Training K-Means Clustering & SVD 2D Projection...")
    num_clusters = 8
    kmeans = KMeans(n_clusters=num_clusters, random_state=42, n_init=10, max_iter=300)
    df["cluster_id"] = kmeans.fit_predict(tfidf_matrix)

    # Analyze Cluster Top Keywords & Dominant Genres
    feature_names = np.array(tfidf.get_feature_names_out())
    cluster_summary = {}

    for cluster_idx in range(num_clusters):
        # Cluster centroid top words
        center = kmeans.cluster_centers_[cluster_idx]
        top_keyword_indices = center.argsort()[::-1][:8]
        top_keywords = feature_names[top_keyword_indices].tolist()

        # Dominant genres in this cluster
        cluster_movies = df[df["cluster_id"] == cluster_idx]
        genre_pool = [g for sub in cluster_movies["genres"] for g in sub]
        genre_counts = pd.Series(genre_pool).value_counts().head(3).to_dict()

        cluster_summary[cluster_idx] = {
            "cluster_id": cluster_idx,
            "movie_count": len(cluster_movies),
            "top_keywords": top_keywords,
            "dominant_genres": genre_counts,
            "sample_movies": cluster_movies["title"].head(5).tolist()
        }

    # TruncatedSVD for 2D Dimensionality Reduction (PCA on sparse text)
    svd = TruncatedSVD(n_components=2, random_state=42)
    coords_2d = svd.fit_transform(tfidf_matrix)
    df["pca_x"] = np.round(coords_2d[:, 0], 4)
    df["pca_y"] = np.round(coords_2d[:, 1], 4)
    print(f"  ✓ Unsupervised K-Means created {num_clusters} semantic movie clusters.")
    print(f"  ✓ SVD 2D explained variance ratio: {round(float(svd.explained_variance_ratio_.sum()) * 100, 2)}%")

    # ---------------------------------------------------------
    # 5. Model Artifact Serialization
    # ---------------------------------------------------------
    print(f"\n[Step 5/5] Saving Serialized Artifacts to '{output_dir}/'...")

    # 1. Main Processed DataFrame
    with open(os.path.join(output_dir, "movies_df.pkl"), "wb") as f:
        pickle.dump(df, f)

    # 2. TF-IDF Vectorizer
    with open(os.path.join(output_dir, "tfidf_vectorizer.pkl"), "wb") as f:
        pickle.dump(tfidf, f)

    # 3. Similarity Matrix
    with open(os.path.join(output_dir, "similarity.pkl"), "wb") as f:
        pickle.dump(similarity_matrix, f)

    # 3b. Lightweight Top-K Neighbor Index & Runtime Catalog for fast API cold starts
    top_k = 50
    n_movies = len(similarity_matrix)
    top_indices = np.zeros((n_movies, top_k), dtype=np.int16)
    top_scores = np.zeros((n_movies, top_k), dtype=np.float32)
    for i in range(n_movies):
        row_sim = similarity_matrix[i].astype(np.float32, copy=True)
        row_sim[i] = -1.0
        part = np.argpartition(row_sim, -top_k)[-top_k:]
        part = part[np.argsort(row_sim[part])[::-1]]
        top_indices[i] = part
        top_scores[i] = row_sim[part]
    np.savez(os.path.join(output_dir, "top_k_neighbors.npz"), indices=top_indices, scores=top_scores)

    runtime_cols = [
        "id", "title", "overview", "genres", "cast", "director",
        "release_date", "release_year", "vote_average", "vote_count",
        "runtime", "cluster_id",
    ]
    df_runtime = df[runtime_cols].copy()
    for col in ["title", "overview", "director", "release_date", "release_year"]:
        df_runtime[col] = df_runtime[col].astype(object)
    with open(os.path.join(output_dir, "movies_runtime.pkl"), "wb") as f:
        pickle.dump(df_runtime, f, protocol=pickle.HIGHEST_PROTOCOL)

    # 4. KMeans Model
    with open(os.path.join(output_dir, "kmeans_model.pkl"), "wb") as f:
        pickle.dump(kmeans, f)

    # 5. Cluster Summary
    with open(os.path.join(output_dir, "cluster_summary.pkl"), "wb") as f:
        pickle.dump(cluster_summary, f)

    # 6. Preprocessing & Training Metadata JSON
    metadata = {
        "training_date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "training_duration_seconds": round(time.time() - start_time, 2),
        "total_movies": len(df),
        "features_dim": tfidf_matrix.shape[1],
        "similarity_matrix_shape": list(similarity_matrix.shape),
        "clusters_count": num_clusters,
        "preprocessing_stats": stats,
        "clusters": cluster_summary
    }

    with open(os.path.join(output_dir, "training_metadata.json"), "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    # Keep root compatibility for existing deployments
    with open("movies_dict.pkl", "wb") as f:
        pickle.dump(df[["id", "title", "tags", "cluster_id", "genres", "release_year", "vote_average"]].to_dict(), f)
    with open("similarity.pkl", "wb") as f:
        pickle.dump(similarity_matrix, f)

    elapsed = round(time.time() - start_time, 2)
    print("=" * 65)
    print(f"✅ MODEL TRAINING & ARTIFACT EXPORT COMPLETE IN {elapsed}s!")
    print(f"   Artifacts successfully written to: {os.path.abspath(output_dir)}")
    print("=" * 65)

    return df, similarity_matrix, cluster_summary


if __name__ == "__main__":
    train_and_save_pipeline()
