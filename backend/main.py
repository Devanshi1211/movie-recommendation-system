"""
=============================================================================
FastAPI Backend: main.py
Project: Cinematic Movie Recommendation System
Description:
    Production REST API serving Machine Learning Recommendations,
    TMDB metadata enrichment, trending/popular discovery, and movie details.
=============================================================================
"""

import os
import requests
from typing import List, Optional
from concurrent.futures import ThreadPoolExecutor
from pydantic import BaseModel
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    from backend.recommendation import MovieRecommender
except ImportError:
    from recommendation import MovieRecommender

# Initialize FastAPI App
app = FastAPI(
    title="Cinematic Movie Recommendation Engine API",
    description="REST API for ML Content-Based Filtering & TMDB Movie Discovery",
    version="2.0.0"
)

# Configure CORS for Frontend (Render Static Site / Vercel) and Local Development
_raw_origins = os.environ.get("ALLOWED_ORIGINS") or os.environ.get("FRONTEND_URL") or ""
_cors_origins = [o.strip().rstrip("/") for o in _raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins if _cors_origins else ["*"],
    allow_credentials=bool(_cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load Models (prefer backend/models when deployed with root dir = backend, else repo root models/)
_base_dir = os.path.dirname(os.path.abspath(__file__))
_local_models_dir = os.path.join(_base_dir, "models")
_parent_models_dir = os.path.abspath(os.path.join(_base_dir, "..", "models"))
models_dir = _local_models_dir if os.path.isdir(_local_models_dir) else _parent_models_dir
recommender = MovieRecommender(models_dir=models_dir)

PLACEHOLDER_POSTER = "https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=500&auto=format&fit=crop&q=60"
PLACEHOLDER_BACKDROP = "https://images.unsplash.com/photo-1517604931442-7e0c8ed2963c?w=1280&auto=format&fit=crop&q=60"
PLACEHOLDER_AVATAR = "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=200&auto=format&fit=crop&q=60"

def get_api_key():
    return os.environ.get("TMDB_API_KEY", "").strip()

# In-memory TMDB Cache
_details_cache = {}
_trending_cache = []
_popular_cache = []

def search_tmdb_movie_id(title: str) -> Optional[int]:
    """Search TMDB API by title and return matching ID."""
    api_key = get_api_key()
    if not title or not api_key:
        return None
    url = f"https://api.themoviedb.org/3/search/movie?api_key={api_key}&query={requests.utils.quote(str(title))}&language=en-US&page=1"
    try:
        res = requests.get(url, timeout=4)
        if res.status_code == 200:
            results = res.json().get("results", [])
            if results:
                clean_title = str(title).strip().lower()
                for r in results:
                    if r.get("title", "").strip().lower() == clean_title or r.get("original_title", "").strip().lower() == clean_title:
                        return r.get("id")
                return results[0].get("id")
    except Exception:
        pass
    return None

def fetch_movie_details(movie_id, fallback_title=None):
    """Fetch complete movie details with credits and videos."""
    cache_key = f"{movie_id}_{fallback_title}"
    if cache_key in _details_cache:
        return _details_cache[cache_key]

    api_key = get_api_key()
    valid_id = None
    try:
        valid_id = int(movie_id)
    except (ValueError, TypeError):
        valid_id = None

    data = None
    if api_key and valid_id and valid_id > 0:
        url = f"https://api.themoviedb.org/3/movie/{valid_id}?api_key={api_key}&language=en-US&append_to_response=credits,videos"
        try:
            res = requests.get(url, timeout=4)
            if res.status_code == 200:
                data = res.json()
        except Exception:
            pass

    if api_key and not data and fallback_title:
        searched_id = search_tmdb_movie_id(fallback_title)
        if searched_id and searched_id != valid_id:
            url = f"https://api.themoviedb.org/3/movie/{searched_id}?api_key={api_key}&language=en-US&append_to_response=credits,videos"
            try:
                res = requests.get(url, timeout=4)
                if res.status_code == 200:
                    data = res.json()
            except Exception:
                pass

    if data:
        poster_path = data.get("poster_path")
        backdrop_path = data.get("backdrop_path")
        crew = data.get("credits", {}).get("crew", [])
        directors = [c["name"] for c in crew if c.get("job") == "Director"]

        cast_list = data.get("credits", {}).get("cast", [])
        cast = []
        for c in cast_list[:8]:
            photo_path = c.get("profile_path")
            cast.append({
                "name": c.get("name", "Unknown Actor"),
                "character": c.get("character", "Role"),
                "photo": f"https://image.tmdb.org/t/p/w185{photo_path}" if photo_path else None
            })

        videos = data.get("videos", {}).get("results", [])
        trailer_key = None
        for vid in videos:
            if vid.get("site") == "YouTube" and vid.get("type") in ["Trailer", "Teaser"]:
                trailer_key = vid.get("key")
                break

        languages = [lang.get("english_name", lang.get("name", "")) for lang in data.get("spoken_languages", [])]
        raw_date = data.get("release_date", "N/A")
        prod_companies = [pc.get("name") for pc in data.get("production_companies", []) if pc.get("name")]

        result = {
            "id": data.get("id", movie_id),
            "title": data.get("title", fallback_title or "Unknown Title"),
            "original_title": data.get("original_title", data.get("title", "N/A")),
            "tagline": data.get("tagline", ""),
            "overview": data.get("overview", "No synopsis available."),
            "rating": round(data.get("vote_average", 0.0), 1),
            "vote_count": data.get("vote_count", 0),
            "release_date": raw_date,
            "year": raw_date[:4] if raw_date and raw_date != "N/A" else "N/A",
            "genres": [g["name"] for g in data.get("genres", [])],
            "runtime": f"{data.get('runtime', 0)} mins" if data.get("runtime") else "N/A",
            "status": data.get("status", "Released"),
            "production_companies": ", ".join(prod_companies[:4]) if prod_companies else "Independent",
            "poster_url": f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else PLACEHOLDER_POSTER,
            "backdrop_url": f"https://image.tmdb.org/t/p/w1280{backdrop_path}" if backdrop_path else PLACEHOLDER_BACKDROP,
            "director": ", ".join(directors) if directors else "Not Available",
            "cast": cast,
            "trailer_key": trailer_key,
            "language": ", ".join(languages) if languages else (data.get("original_language", "en").upper()),
            "status_code": "success"
        }
        _details_cache[cache_key] = result
        return result

    local_row = recommender.get_movie_row(fallback_title) if fallback_title else None
    local_genres = list(local_row.get("genres", [])) if local_row is not None and isinstance(local_row.get("genres"), (list, tuple)) else ["Feature Film"]
    local_year = str(local_row.get("release_year", "N/A")) if local_row is not None else "N/A"
    local_rating = round(float(local_row.get("vote_average", 7.0)), 1) if local_row is not None else 7.0

    fallback_result = {
        "id": movie_id,
        "title": fallback_title or "Movie Details",
        "original_title": fallback_title or "N/A",
        "tagline": "",
        "overview": "Live TMDB synopsis is currently unavailable.",
        "rating": local_rating,
        "vote_count": 0,
        "release_date": "N/A",
        "year": local_year,
        "genres": local_genres or ["Feature Film"],
        "runtime": "N/A",
        "status": "Released",
        "production_companies": "Not Available",
        "poster_url": PLACEHOLDER_POSTER,
        "backdrop_url": PLACEHOLDER_BACKDROP,
        "director": "Not Available",
        "cast": [],
        "trailer_key": None,
        "language": "English",
        "status_code": "fallback"
    }
    if api_key:
        _details_cache[cache_key] = fallback_result
    return fallback_result

# ---------------------------------------------------------
# PYDANTIC SCHEMAS
# ---------------------------------------------------------
class RecommendRequest(BaseModel):
    movie_title: str
    top_n: Optional[int] = 10

# ---------------------------------------------------------
# API ROUTES
# ---------------------------------------------------------
@app.get("/")
def read_root():
    return {
        "message": "CineMind ML Movie Recommendation Engine API is running",
        "version": "2.0.0",
        "documentation": "/docs"
    }

@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "movies_loaded": len(recommender.movies) if recommender.movies is not None else 0,
        "similarity_matrix_loaded": recommender.similarity is not None
    }

@app.get("/api/movies/titles")
def get_movie_titles():
    """Returns list of all available movie titles in dataset."""
    if recommender.movies is not None:
        titles = list(recommender.movies["title"].values)
        return {"count": len(titles), "titles": titles}
    return {"count": 0, "titles": []}

@app.get("/api/movies/search")
def search_movies(q: str = Query(..., min_length=1)):
    """Search movies matching query in local dataset and enrich with TMDB metadata."""
    if recommender.movies is None:
        return {"query": q, "results": []}

    matches = recommender.movies[recommender.movies["title"].str.contains(q.strip(), case=False, na=False)].head(8)
    items = [(int(row.get("id")), row.get("title")) for _, row in matches.iterrows()]
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(lambda p: fetch_movie_details(p[0], fallback_title=p[1]), items))

    return {"query": q, "count": len(results), "results": results}

@app.get("/api/movies/trending")
def get_trending_movies():
    """Fetch weekly trending movies from TMDB."""
    global _trending_cache
    if _trending_cache:
        return {"results": _trending_cache}

    api_key = get_api_key()
    if not api_key:
        return {"results": [], "message": "TMDB_API_KEY is not configured."}
    url = f"https://api.themoviedb.org/3/trending/movie/week?api_key={api_key}"
    try:
        res = requests.get(url, timeout=5)
        if res.status_code == 200:
            movies_raw = res.json().get("results", [])[:8]
            processed = []
            for m in movies_raw:
                poster = m.get("poster_path")
                backdrop = m.get("backdrop_path")
                processed.append({
                    "id": m.get("id"),
                    "title": m.get("title"),
                    "overview": m.get("overview", "No synopsis."),
                    "rating": round(m.get("vote_average", 0.0), 1),
                    "year": m.get("release_date", "N/A")[:4] if m.get("release_date") else "N/A",
                    "poster_url": f"https://image.tmdb.org/t/p/w500{poster}" if poster else PLACEHOLDER_POSTER,
                    "backdrop_url": f"https://image.tmdb.org/t/p/w1280{backdrop}" if backdrop else PLACEHOLDER_BACKDROP
                })
            _trending_cache = processed
            return {"results": processed}
    except Exception:
        pass
    return {"results": []}

@app.get("/api/movies/popular")
def get_popular_movies():
    """Fetch popular movies from TMDB."""
    global _popular_cache
    if _popular_cache:
        return {"results": _popular_cache}

    api_key = get_api_key()
    if not api_key:
        return {"results": [], "message": "TMDB_API_KEY is not configured."}
    url = f"https://api.themoviedb.org/3/movie/popular?api_key={api_key}&language=en-US&page=1"
    try:
        res = requests.get(url, timeout=5)
        if res.status_code == 200:
            movies_raw = res.json().get("results", [])[:8]
            processed = []
            for m in movies_raw:
                poster = m.get("poster_path")
                backdrop = m.get("backdrop_path")
                processed.append({
                    "id": m.get("id"),
                    "title": m.get("title"),
                    "overview": m.get("overview", "No synopsis."),
                    "rating": round(m.get("vote_average", 0.0), 1),
                    "year": m.get("release_date", "N/A")[:4] if m.get("release_date") else "N/A",
                    "poster_url": f"https://image.tmdb.org/t/p/w500{poster}" if poster else PLACEHOLDER_POSTER,
                    "backdrop_url": f"https://image.tmdb.org/t/p/w1280{backdrop}" if backdrop else PLACEHOLDER_BACKDROP
                })
            _popular_cache = processed
            return {"results": processed}
    except Exception:
        pass
    return {"results": []}

@app.get("/api/movies/{movie_id}")
def get_movie_by_id(movie_id: int, title: Optional[str] = None):
    """Returns complete cinematic movie details by ID with title fallback."""
    details = fetch_movie_details(movie_id, fallback_title=title)
    return details

@app.get("/api/movies/{movie_id}/similar")
def get_similar_movies(movie_id: int, title: Optional[str] = None):
    """Returns 5 similar movies using ML Content-Based Cosine Similarity."""
    target_title = title
    if not target_title and recommender.movies is not None:
        matched = recommender.movies[recommender.movies["id"] == movie_id]
        if not matched.empty:
            target_title = matched.iloc[0]["title"]

    if not target_title:
        details = fetch_movie_details(movie_id)
        target_title = details.get("title")

    if not target_title:
        return {"movie_id": movie_id, "similar": []}

    raw = recommender.recommend_content_based(target_title, top_n=5)

    def _enrich(item):
        det = dict(fetch_movie_details(item["id"], fallback_title=item["title"]))
        det["similarity_score"] = item["similarity_score"]
        det["fallback_title"] = item["title"]
        return det

    with ThreadPoolExecutor(max_workers=5) as pool:
        similar_movies = list(pool.map(_enrich, raw))

    return {"movie_id": movie_id, "target_title": target_title, "similar": similar_movies}

@app.post("/api/recommend")
def recommend_movies(payload: RecommendRequest):
    """
    Main ML Recommendation Endpoint:
    Returns Top N similar movies ranked by cosine similarity score.
    """
    movie_title = payload.movie_title.strip()
    top_n = payload.top_n or 10

    raw = recommender.recommend_content_based(movie_title, top_n=top_n)
    if not raw:
        # Check if title exists with partial match
        if recommender.movies is not None:
            matches = recommender.movies[recommender.movies["title"].str.contains(movie_title, case=False, na=False)]
            if not matches.empty:
                movie_title = matches.iloc[0]["title"]
                raw = recommender.recommend_content_based(movie_title, top_n=top_n)

    if not raw:
        return {
            "movie_title": payload.movie_title,
            "count": 0,
            "recommendations": [],
            "message": f"No recommendations found for '{payload.movie_title}'."
        }

    def _enrich(item):
        det = dict(fetch_movie_details(item["id"], fallback_title=item["title"]))
        det["similarity_score"] = item["similarity_score"]
        det["fallback_title"] = item["title"]
        return det

    with ThreadPoolExecutor(max_workers=5) as pool:
        enriched = list(pool.map(_enrich, raw))

    return {
        "movie_title": movie_title,
        "count": len(enriched),
        "recommendations": enriched
    }

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port, reload=False)
