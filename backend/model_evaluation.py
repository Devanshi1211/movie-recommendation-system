"""
=============================================================================
Module: model_evaluation.py
Project: Cinematic Machine Learning Movie Recommendation System
Description:
    Evaluates the Recommendation System using industry-standard ML metrics:
    1. Genre Precision@K (Relevance of recommendations)
    2. NDCG@K (Normalized Discounted Cumulative Gain - Ranking Quality)
    3. Intra-List Diversity (ILD - Pairwise dissimilarity among top-K)
    4. Catalog Coverage (Percentage of catalog reachable via recommendations)
=============================================================================
"""

import json
import os
import numpy as np
import pandas as pd
from recommendation import MovieRecommender


def jaccard_similarity(list1, list2):
    """Compute Jaccard similarity between two lists of categories/genres."""
    s1, s2 = set(list1), set(list2)
    if not s1 or not s2:
        return 0.0
    return len(s1.intersection(s2)) / len(s1.union(s2))


def evaluate_recommender(recommender=None, sample_size=200, k=5):
    """
    Evaluates recommendation system across a representative sample of catalog movies.
    
    Args:
        recommender (MovieRecommender): Initialized recommender instance
        sample_size (int): Number of seed movies to evaluate
        k (int): Cutoff rank (e.g., Top 5)
        
    Returns:
        dict: Evaluation metric summary
    """
    if recommender is None:
        recommender = MovieRecommender()

    if not recommender.is_ready():
        raise RuntimeError("Recommender model artifacts are not loaded!")
    recommender.ensure_similarity_matrix()

    df = recommender.movies
    np.random.seed(42)
    sample_indices = np.random.choice(len(df), size=min(sample_size, len(df)), replace=False)
    sample_movies = df.iloc[sample_indices]["title"].tolist()

    precisions = []
    ndcgs = []
    diversities = []
    recommended_set = set()

    for title in sample_movies:
        seed_row = recommender.get_movie_row(title)
        if seed_row is None:
            continue

        seed_genres = seed_row.get("genres", [])
        recs = recommender.recommend_content_based(title, top_n=k)
        if not recs:
            continue

        # 1. Precision@K: Fraction of recs sharing at least one genre
        relevant_count = 0
        relevances = []
        rec_indices = []

        for r in recs:
            rec_title = r["title"]
            recommended_set.add(rec_title)
            rec_row = recommender.get_movie_row(rec_title)
            rec_genres = rec_row.get("genres", []) if rec_row is not None else []
            overlap = set(seed_genres).intersection(set(rec_genres))
            is_relevant = 1 if overlap else 0
            relevant_count += is_relevant

            # Relevance grade = Jaccard similarity for NDCG
            rel_grade = jaccard_similarity(seed_genres, rec_genres)
            relevances.append(rel_grade)

            if rec_row is not None:
                rec_indices.append(rec_row.name)

        precision = relevant_count / len(recs)
        precisions.append(precision)

        # 2. NDCG@K Calculation
        dcg = sum([rel / np.log2(rank + 2) for rank, rel in enumerate(relevances)])
        ideal_relevances = sorted(relevances, reverse=True)
        idcg = sum([rel / np.log2(rank + 2) for rank, rel in enumerate(ideal_relevances)])
        ndcg = (dcg / idcg) if idcg > 0 else (1.0 if not relevances or max(relevances) == 0 else 0.0)
        ndcgs.append(ndcg)

        # 3. Intra-List Diversity (ILD)
        # Average pairwise distance (1 - cosine_similarity) between recommended items
        if len(rec_indices) >= 2:
            pairwise_distances = []
            for i in range(len(rec_indices)):
                for j in range(i + 1, len(rec_indices)):
                    idx_a = rec_indices[i]
                    idx_b = rec_indices[j]
                    sim_val = float(recommender.similarity[idx_a, idx_b])
                    pairwise_distances.append(1.0 - sim_val)
            diversities.append(np.mean(pairwise_distances))

    # 4. Catalog Coverage
    catalog_coverage = len(recommended_set) / len(df)

    results = {
        "evaluation_sample_size": len(precisions),
        "k": k,
        "precision_at_k": round(float(np.mean(precisions)), 4),
        "ndcg_at_k": round(float(np.mean(ndcgs)), 4),
        "intra_list_diversity": round(float(np.mean(diversities)), 4),
        "catalog_coverage_pct": round(float(catalog_coverage * 100), 2),
        "total_catalog_size": len(df),
        "unique_recommended_count": len(recommended_set)
    }

    # Save to models directory
    os.makedirs("models", exist_ok=True)
    with open("models/evaluation_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    return results


if __name__ == "__main__":
    print("=" * 65)
    print("📊 RUNNING RECOMMENDER EVALUATION BENCHMARK")
    print("=" * 65)
    metrics = evaluate_recommender(sample_size=150, k=5)
    print(f"✓ Precision@5:          {metrics['precision_at_k'] * 100:.1f}% (Genre Relevance)")
    print(f"✓ NDCG@5:               {metrics['ndcg_at_k']:.3f} (Ranking Quality)")
    print(f"✓ Intra-List Diversity: {metrics['intra_list_diversity']:.3f} (Dissimilarity within Top-5)")
    print(f"✓ Catalog Coverage:     {metrics['catalog_coverage_pct']}% of full dataset reachable")
    print("=" * 65)
    print("Metrics written to models/evaluation_results.json")
