"""
=============================================================================
Module: preprocessing.py
Project: Cinematic Machine Learning Movie Recommendation System
Description:
    Handles raw dataset loading, missing value analysis, JSON field parsing,
    feature engineering, entity normalization, NLP stemming, and structured
    tags generation for TF-IDF / Cosine Similarity models.
=============================================================================
"""

import ast
import os
import pandas as pd
import numpy as np
from nltk.stem.porter import PorterStemmer


def parse_features(obj, key_name="name", limit=None):
    """Safely parse stringified JSON lists into Python string lists."""
    if pd.isna(obj) or not obj:
        return []
    try:
        parsed = ast.literal_eval(obj)
        if isinstance(parsed, list):
            items = [item.get(key_name, "") for item in parsed if isinstance(item, dict) and key_name in item]
            items = [i.strip() for i in items if i.strip()]
            return items[:limit] if limit else items
    except Exception:
        pass
    return []


def extract_director(obj):
    """Extract director name from credits crew JSON list."""
    if pd.isna(obj) or not obj:
        return "Unknown"
    try:
        crew = ast.literal_eval(obj)
        for member in crew:
            if isinstance(member, dict) and member.get("job") == "Director":
                return member.get("name", "Unknown").strip()
    except Exception:
        pass
    return "Unknown"


def collapse_entity(words_list):
    """
    Collapses spaces within multi-word entities.
    Example: ['Sam Worthington', 'Zoe Saldana'] -> ['SamWorthington', 'ZoeSaldana']
    Ensures vectorizers treat full entity names as distinct single tokens.
    """
    return [word.replace(" ", "") for word in words_list if word]


def load_and_preprocess_data(
    movies_path="tmdb_5000_movies.csv",
    credits_path="tmdb_5000_credits.csv"
):
    """
    End-to-End Data Preprocessing & Feature Engineering Pipeline.
    
    Returns:
        tuple: (processed_df, preprocessing_stats)
    """
    if not os.path.exists(movies_path) or not os.path.exists(credits_path):
        raise FileNotFoundError(f"Dataset files not found: {movies_path}, {credits_path}")

    # 1. Load Raw Datasets
    raw_movies = pd.read_csv(movies_path)
    raw_credits = pd.read_csv(credits_path)

    initial_movies_count = len(raw_movies)
    missing_analysis = raw_movies.isnull().sum()[raw_movies.isnull().sum() > 0].to_dict()

    # 2. Merge on Movie Title
    df = raw_movies.merge(raw_credits, on="title")

    # Deduplicate titles to ensure each movie has a unique index
    duplicates_removed = len(df) - df["title"].nunique()
    df = df.drop_duplicates(subset=["title"]).reset_index(drop=True)

    # 3. Handle Null Values
    # Overview is critical for content-based similarity; drop rows where overview is empty
    null_overviews = df["overview"].isnull().sum()
    df = df.dropna(subset=["overview"]).reset_index(drop=True)

    # Fill optional numeric / date fields
    df["release_date"] = df["release_date"].fillna("N/A")
    df["release_year"] = df["release_date"].apply(lambda d: str(d)[:4] if d != "N/A" and len(str(d)) >= 4 else "N/A")
    df["runtime"] = df["runtime"].fillna(0)
    df["vote_average"] = df["vote_average"].fillna(0.0)
    df["vote_count"] = df["vote_count"].fillna(0)
    df["popularity"] = df["popularity"].fillna(0.0)

    # 4. JSON Feature Extraction
    df["genres_clean"] = df["genres"].apply(lambda x: parse_features(x, "name"))
    df["keywords_clean"] = df["keywords"].apply(lambda x: parse_features(x, "name"))
    df["cast_clean"] = df["cast"].apply(lambda x: parse_features(x, "name", limit=3))
    df["director_clean"] = df["crew"].apply(extract_director)

    # 5. Entity Normalization (Remove internal spaces)
    genres_collapsed = df["genres_clean"].apply(collapse_entity)
    keywords_collapsed = df["keywords_clean"].apply(collapse_entity)
    cast_collapsed = df["cast_clean"].apply(collapse_entity)
    director_collapsed = df["director_clean"].apply(lambda d: [d.replace(" ", "")] if d != "Unknown" else [])

    # Overview word list
    overview_tokens = df["overview"].apply(lambda text: str(text).split())

    # 6. Combined Feature Engineering (Tags)
    df["tag_tokens"] = overview_tokens + genres_collapsed + keywords_collapsed + cast_collapsed + director_collapsed

    # 7. NLP Normalization with Porter Stemmer
    stemmer = PorterStemmer()

    def process_and_stem(tokens):
        stemmed = [stemmer.stem(word.lower()) for word in tokens if word]
        return " ".join(stemmed)

    df["tags"] = df["tag_tokens"].apply(process_and_stem)

    # 8. Curated DataFrame Output
    processed_df = pd.DataFrame({
        "id": df["id"],
        "title": df["title"],
        "overview": df["overview"],
        "genres": df["genres_clean"],
        "keywords": df["keywords_clean"],
        "cast": df["cast_clean"],
        "director": df["director_clean"],
        "release_date": df["release_date"],
        "release_year": df["release_year"],
        "vote_average": df["vote_average"],
        "vote_count": df["vote_count"],
        "popularity": df["popularity"],
        "runtime": df["runtime"],
        "tags": df["tags"]
    })

    # Vocabulary calculation
    all_words = " ".join(processed_df["tags"]).split()
    vocab_size = len(set(all_words))

    # All unique genres
    all_genres = sorted(list(set([g for sub in processed_df["genres"] for g in sub])))

    stats = {
        "raw_movies_count": initial_movies_count,
        "processed_movies_count": len(processed_df),
        "duplicates_removed": int(duplicates_removed),
        "null_overviews_dropped": int(null_overviews),
        "raw_missing_columns": missing_analysis,
        "vocabulary_size": vocab_size,
        "total_genres": len(all_genres),
        "genres_list": all_genres
    }

    return processed_df, stats


if __name__ == "__main__":
    print("Testing Preprocessing Pipeline...")
    df, stats = load_and_preprocess_data()
    print(f"Dataset Processed: {stats['processed_movies_count']} movies")
    print(f"Total Vocabulary: {stats['vocabulary_size']} unique stems")
    print(f"Genres ({stats['total_genres']}):", stats["genres_list"][:8])
    print("Sample Tags for Movie 0 (Avatar):\n", df.iloc[0]["tags"][:140], "...")
