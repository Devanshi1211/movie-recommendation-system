"""
=============================================================================
Application: app.py
Project: Cinematic Movie Recommendation System
Description:
    Production-grade Movie Recommendation Web Application with:
    - Unified, robust View Details navigation across Recommendations,
      Trending, Popular, and Search sections.
    - Dedicated, full-screen cinematic Movie Details page with hero backdrop,
      poster, overview, director, cast with actual photos, official trailer,
      and similar movies section at the bottom.
    - Persistent session state preventing unwanted redirects to "Ready to Explore".
    - Resilient TMDB ID resolution mapping dataset titles to TMDB endpoints.
    - All Machine Learning operations executing cleanly in the backend.
=============================================================================
"""

import os
import socket
import requests
import pandas as pd
import streamlit as st

from recommendation import MovieRecommender

# ---------------------------------------------------------
# 1. PAGE CONFIGURATION & METADATA
# ---------------------------------------------------------
st.set_page_config(
    page_title="CineMind | Movie Recommendation System",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ---------------------------------------------------------
# 2. TMDB DNS RESOLVER RESILIENCE (BACKEND)
# ---------------------------------------------------------
TMDB_IP = "13.224.245.63"
_real_getaddrinfo = socket.getaddrinfo

def _safe_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    if host == "api.themoviedb.org":
        try:
            return _real_getaddrinfo(TMDB_IP, port, socket.AF_INET, type, proto, flags)
        except Exception:
            pass
    return _real_getaddrinfo(host, port, family, type, proto, flags)

socket.getaddrinfo = _safe_getaddrinfo

PLACEHOLDER_POSTER = "https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=500&auto=format&fit=crop&q=60"
PLACEHOLDER_BACKDROP = "https://images.unsplash.com/photo-1517604931442-7e0c8ed2963c?w=1280&auto=format&fit=crop&q=60"
PLACEHOLDER_AVATAR = "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=200&auto=format&fit=crop&q=60"

def get_api_key():
    """Retrieve TMDB API key securely from secrets or environment."""
    key = None
    try:
        key = st.secrets.get("TMDB_API_KEY", None)
    except Exception:
        pass
    if not key:
        key = os.environ.get("TMDB_API_KEY", None)
    if not key:
        key = os.environ.get("TMDB_API_KEY", "")
    return str(key).strip() if key else ""

# ---------------------------------------------------------
# 3. TMDB METADATA SERVICE WITH SEARCH FALLBACK & CACHING
# ---------------------------------------------------------
@st.cache_data(ttl=86400, show_spinner=False)
def search_tmdb_movie_id(title):
    """Searches TMDB API by title and returns the best matching movie ID."""
    if not title:
        return None
    api_key = get_api_key()
    url = f"https://api.themoviedb.org/3/search/movie?api_key={api_key}&query={requests.utils.quote(str(title))}&language=en-US&page=1"
    try:
        res = requests.get(url, timeout=6)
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

@st.cache_data(ttl=86400, show_spinner=False)
def fetch_movie_details(movie_id, fallback_title=None):
    """
    Fetch complete movie details including credits, videos, and production companies.
    Resiliently handles dataset indices or unmapped IDs via title search fallback.
    """
    api_key = get_api_key()

    valid_id = None
    try:
        valid_id = int(movie_id)
    except (ValueError, TypeError):
        valid_id = None

    data = None

    # Step 1: Direct lookup using provided movie_id
    if valid_id and valid_id > 0:
        url = f"https://api.themoviedb.org/3/movie/{valid_id}?api_key={api_key}&language=en-US&append_to_response=credits,videos"
        try:
            res = requests.get(url, timeout=6)
            if res.status_code == 200:
                data = res.json()
        except Exception:
            pass

    # Step 2: Fallback to searching TMDB by title if direct lookup yielded nothing
    if not data and fallback_title:
        searched_id = search_tmdb_movie_id(fallback_title)
        if searched_id and searched_id != valid_id:
            url = f"https://api.themoviedb.org/3/movie/{searched_id}?api_key={api_key}&language=en-US&append_to_response=credits,videos"
            try:
                res = requests.get(url, timeout=6)
                if res.status_code == 200:
                    data = res.json()
            except Exception:
                pass

    # Step 3: Parse and package details if TMDB returned valid data
    if data:
        poster_path = data.get("poster_path")
        backdrop_path = data.get("backdrop_path")

        # Extract Director(s)
        crew = data.get("credits", {}).get("crew", [])
        directors = [c["name"] for c in crew if c.get("job") == "Director"]

        # Extract Top 8 Cast Members with profile photos
        cast_list = data.get("credits", {}).get("cast", [])
        cast = []
        for c in cast_list[:8]:
            photo_path = c.get("profile_path")
            cast.append({
                "name": c.get("name", "Unknown Actor"),
                "character": c.get("character", "Role"),
                "photo": f"https://image.tmdb.org/t/p/w185{photo_path}" if photo_path else None
            })

        # Extract YouTube Trailer Key
        videos = data.get("videos", {}).get("results", [])
        trailer_key = None
        for vid in videos:
            if vid.get("site") == "YouTube" and vid.get("type") in ["Trailer", "Teaser"]:
                trailer_key = vid.get("key")
                break

        # Spoken Languages
        languages = [lang.get("english_name", lang.get("name", "")) for lang in data.get("spoken_languages", [])]
        raw_date = data.get("release_date", "N/A")

        # Production Companies
        prod_companies = [pc.get("name") for pc in data.get("production_companies", []) if pc.get("name")]

        return {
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
            "poster_url": f"https://image.tmdb.org/t/p/w342{poster_path}" if poster_path else PLACEHOLDER_POSTER,
            "backdrop_url": f"https://image.tmdb.org/t/p/w1280{backdrop_path}" if backdrop_path else PLACEHOLDER_BACKDROP,
            "director": ", ".join(directors) if directors else "Not Available",
            "cast": cast,
            "trailer_key": trailer_key,
            "language": ", ".join(languages) if languages else (data.get("original_language", "en").upper()),
            "status_code": "success"
        }

    # Step 4: Graceful fallback dictionary if offline or unavailable
    return {
        "id": movie_id,
        "title": fallback_title or "Movie Details",
        "original_title": fallback_title or "N/A",
        "tagline": "",
        "overview": "Information is currently loading or offline.",
        "rating": 7.0,
        "vote_count": 0,
        "release_date": "N/A",
        "year": "N/A",
        "genres": ["Feature Film"],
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

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_trending_movies():
    """Fetch weekly trending movies from TMDB."""
    api_key = get_api_key()
    url = f"https://api.themoviedb.org/3/trending/movie/week?api_key={api_key}"
    try:
        res = requests.get(url, timeout=6)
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
                    "poster_url": f"https://image.tmdb.org/t/p/w342{poster}" if poster else PLACEHOLDER_POSTER,
                    "backdrop_url": f"https://image.tmdb.org/t/p/w1280{backdrop}" if backdrop else PLACEHOLDER_BACKDROP
                })
            return processed
    except Exception:
        pass
    return []

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_popular_movies():
    """Fetch popular movies from TMDB."""
    api_key = get_api_key()
    url = f"https://api.themoviedb.org/3/movie/popular?api_key={api_key}&language=en-US&page=1"
    try:
        res = requests.get(url, timeout=6)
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
                    "poster_url": f"https://image.tmdb.org/t/p/w342{poster}" if poster else PLACEHOLDER_POSTER,
                    "backdrop_url": f"https://image.tmdb.org/t/p/w1280{backdrop}" if backdrop else PLACEHOLDER_BACKDROP
                })
            return processed
    except Exception:
        pass
    return []

# ---------------------------------------------------------
# 4. INITIALIZE BACKEND RECOMMENDER ENGINE
# ---------------------------------------------------------
@st.cache_resource(show_spinner=False)
def get_recommender():
    """Instantiate and cache the backend MovieRecommender."""
    return MovieRecommender(models_dir="models")

recommender = get_recommender()
movies = recommender.movies

# ---------------------------------------------------------
# 5. NETFLIX-INSPIRED DARK CINEMATIC CSS
# ---------------------------------------------------------
def inject_custom_css():
    st.markdown("""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;500;600;700;800;900&family=Inter:wght@300;400;500;600;700&display=swap');

        /* Global Theme */
        html, body, [class*="css"] {
            font-family: 'Poppins', 'Inter', sans-serif;
            background-color: #0B0B0E !important;
            color: #FFFFFF !important;
        }

        /* Clean Streamlit Chrome */
        header[data-testid="stHeader"] {
            background-color: rgba(11, 11, 14, 0.85) !important;
            backdrop-filter: blur(12px);
        }
        .main .block-container {
            padding-top: 1.5rem !important;
            padding-bottom: 4rem !important;
            max-width: 1380px !important;
        }

        /* Navigation Bar */
        .cinemind-navbar {
            display: flex;
            align-items: center;
            justify-content: space-between;
            background: linear-gradient(180deg, rgba(20,20,26,0.95) 0%, rgba(15,15,20,0.8) 100%);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 16px;
            padding: 14px 28px;
            margin-bottom: 25px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.4);
            backdrop-filter: blur(16px);
        }
        .cinemind-brand {
            display: flex;
            align-items: center;
            gap: 12px;
            font-size: 1.6rem;
            font-weight: 800;
            letter-spacing: -0.5px;
            color: #FFFFFF;
        }
        .brand-accent {
            color: #E50914;
            text-shadow: 0 0 16px rgba(229, 9, 20, 0.5);
        }
        .brand-tagline {
            color: #8E8E9F;
            font-size: 0.85rem;
            font-weight: 500;
        }

        /* Hero Banner */
        .hero-banner {
            position: relative;
            background-size: cover;
            background-position: center 25%;
            border-radius: 20px;
            min-height: 380px;
            display: flex;
            align-items: flex-end;
            padding: 40px;
            margin-bottom: 35px;
            overflow: hidden;
            box-shadow: 0 16px 40px rgba(0, 0, 0, 0.6);
            border: 1px solid rgba(255, 255, 255, 0.06);
        }
        .hero-overlay {
            position: absolute;
            inset: 0;
            background: linear-gradient(90deg, rgba(11,11,14,0.95) 0%, rgba(11,11,14,0.75) 55%, rgba(11,11,14,0.2) 100%),
                        linear-gradient(0deg, rgba(11,11,14,0.95) 0%, rgba(11,11,14,0) 60%);
        }
        .hero-content {
            position: relative;
            z-index: 2;
            max-width: 700px;
        }
        .hero-badge {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            background: #E50914;
            color: #FFFFFF;
            font-size: 0.75rem;
            font-weight: 700;
            padding: 5px 12px;
            border-radius: 6px;
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-bottom: 12px;
            box-shadow: 0 4px 14px rgba(229, 9, 20, 0.4);
        }
        .hero-title {
            font-size: 2.7rem;
            font-weight: 800;
            line-height: 1.15;
            margin-bottom: 10px;
            color: #FFFFFF;
            text-shadow: 0 2px 10px rgba(0,0,0,0.8);
        }
        .hero-subtitle {
            font-size: 1.05rem;
            color: #CCCCCC;
            line-height: 1.6;
            margin-bottom: 18px;
        }
        .hero-meta {
            display: flex;
            align-items: center;
            gap: 14px;
            font-size: 0.88rem;
            color: #E0E0E0;
        }
        .meta-pill {
            background: rgba(255, 255, 255, 0.12);
            padding: 4px 12px;
            border-radius: 6px;
            font-weight: 600;
            backdrop-filter: blur(4px);
        }

        /* Section Headings */
        .section-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-top: 25px;
            margin-bottom: 18px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.08);
            padding-bottom: 10px;
        }
        .section-title {
            font-size: 1.5rem;
            font-weight: 700;
            display: flex;
            align-items: center;
            gap: 10px;
            color: #FFFFFF;
        }
        .section-accent {
            width: 4px;
            height: 24px;
            background: #E50914;
            border-radius: 4px;
            display: inline-block;
            box-shadow: 0 0 10px #E50914;
        }
        .section-desc {
            color: #888899;
            font-size: 0.88rem;
            margin-top: 2px;
        }

        /* Movie Card Container */
        .movie-card {
            background: #15151D;
            border: 1px solid rgba(255, 255, 255, 0.06);
            border-radius: 14px;
            overflow: hidden;
            display: flex;
            flex-direction: column;
            transition: all 0.3s cubic-bezier(0.25, 0.8, 0.25, 1);
            position: relative;
            margin-bottom: 18px;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
        }
        .movie-card:hover {
            transform: translateY(-8px) scale(1.02);
            border-color: rgba(229, 9, 20, 0.45);
            box-shadow: 0 16px 36px rgba(229, 9, 20, 0.25);
        }
        .card-poster-wrapper {
            position: relative;
            width: 100%;
            padding-top: 145%;
            overflow: hidden;
            background: #111116;
        }
        .card-poster-img {
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            object-fit: cover;
            transition: transform 0.45s ease;
        }
        .movie-card:hover .card-poster-img {
            transform: scale(1.06);
        }
        .card-badge-rating {
            position: absolute;
            top: 10px;
            right: 10px;
            background: rgba(11, 11, 14, 0.85);
            border: 1px solid rgba(255, 215, 0, 0.3);
            color: #FFD700;
            font-size: 0.78rem;
            font-weight: 700;
            padding: 3px 8px;
            border-radius: 8px;
            backdrop-filter: blur(6px);
            z-index: 2;
        }
        .card-badge-year {
            position: absolute;
            top: 10px;
            left: 10px;
            background: rgba(11, 11, 14, 0.85);
            border: 1px solid rgba(255, 255, 255, 0.15);
            color: #FFFFFF;
            font-size: 0.75rem;
            font-weight: 600;
            padding: 3px 8px;
            border-radius: 8px;
            backdrop-filter: blur(6px);
            z-index: 2;
        }
        .card-badge-similarity {
            position: absolute;
            bottom: 10px;
            left: 10px;
            background: rgba(229, 9, 20, 0.9);
            color: #FFFFFF;
            font-size: 0.72rem;
            font-weight: 700;
            padding: 2px 7px;
            border-radius: 6px;
            z-index: 2;
            box-shadow: 0 2px 8px rgba(0,0,0,0.6);
        }
        .card-info {
            padding: 12px 10px;
            display: flex;
            flex-direction: column;
            gap: 4px;
            background: #15151D;
        }
        .card-title {
            font-size: 0.92rem;
            font-weight: 700;
            color: #FFFFFF;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            line-height: 1.3;
        }
        .card-genres {
            font-size: 0.74rem;
            color: #8E8E9F;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }

        /* Buttons */
        div.stButton > button {
            background: #E50914 !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
            border-radius: 10px !important;
            border: none !important;
            padding: 9px 24px !important;
            font-size: 0.92rem !important;
            transition: all 0.25s ease !important;
            box-shadow: 0 4px 14px rgba(229, 9, 20, 0.35) !important;
        }
        div.stButton > button:hover {
            background: #FF1E28 !important;
            transform: translateY(-2px) !important;
            box-shadow: 0 8px 22px rgba(229, 9, 20, 0.55) !important;
        }

        /* Full Details Page Specific CSS */
        .details-hero {
            position: relative;
            background-size: cover;
            background-position: center 20%;
            border-radius: 20px;
            min-height: 480px;
            display: flex;
            align-items: flex-end;
            padding: 45px;
            margin-bottom: 35px;
            overflow: hidden;
            border: 1px solid rgba(255, 255, 255, 0.08);
            box-shadow: 0 20px 50px rgba(0, 0, 0, 0.8);
        }
        .details-hero-overlay {
            position: absolute;
            inset: 0;
            background: linear-gradient(180deg, rgba(11,11,14,0.2) 0%, rgba(11,11,14,0.85) 70%, #0B0B0E 100%),
                        linear-gradient(90deg, rgba(11,11,14,0.95) 0%, rgba(11,11,14,0.6) 60%, rgba(11,11,14,0.1) 100%);
        }
        .details-hero-content {
            position: relative;
            z-index: 2;
            max-width: 850px;
        }
        .details-title {
            font-size: 3.2rem;
            font-weight: 900;
            line-height: 1.1;
            margin-bottom: 8px;
            color: #FFFFFF;
            text-shadow: 0 4px 20px rgba(0,0,0,0.9);
        }
        .details-tagline {
            font-size: 1.15rem;
            font-style: italic;
            color: #B5B5C8;
            margin-bottom: 16px;
        }
        .genre-badge {
            display: inline-block;
            background: rgba(229, 9, 20, 0.15);
            border: 1px solid rgba(229, 9, 20, 0.35);
            color: #FF5A65;
            font-size: 0.8rem;
            font-weight: 600;
            padding: 4px 12px;
            border-radius: 20px;
            margin-right: 8px;
            margin-bottom: 8px;
        }
        .spec-item {
            background: #14141B;
            border: 1px solid rgba(255, 255, 255, 0.06);
            border-radius: 12px;
            padding: 14px 16px;
            margin-bottom: 10px;
        }
        .spec-label {
            font-size: 0.78rem;
            color: #8E8E9F;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 4px;
        }
        .spec-val {
            font-size: 0.95rem;
            font-weight: 600;
            color: #FFFFFF;
        }

        /* Cast Card */
        .cast-card {
            background: #15151D;
            border: 1px solid rgba(255, 255, 255, 0.06);
            border-radius: 12px;
            overflow: hidden;
            text-align: center;
            box-shadow: 0 4px 14px rgba(0,0,0,0.3);
            margin-bottom: 12px;
        }
        .cast-photo-wrapper {
            width: 100%;
            height: 160px;
            overflow: hidden;
            background: #101015;
        }
        .cast-photo {
            width: 100%;
            height: 100%;
            object-fit: cover;
        }
        .cast-name {
            font-size: 0.85rem;
            font-weight: 700;
            color: #FFFFFF;
            padding: 8px 6px 2px 6px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .cast-char {
            font-size: 0.74rem;
            color: #8E8E9F;
            padding: 0 6px 10px 6px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }

        /* Footer */
        .cinemind-footer {
            margin-top: 50px;
            padding: 25px 20px;
            text-align: center;
            border-top: 1px solid rgba(255, 255, 255, 0.08);
            color: #7E7E8E;
            font-size: 0.85rem;
        }
    </style>
    """, unsafe_allow_html=True)

inject_custom_css()

# ---------------------------------------------------------
# 6. STREAMLIT SESSION STATE MANAGEMENT
# ---------------------------------------------------------
if "selected_movie_name" not in st.session_state:
    st.session_state["selected_movie_name"] = "Spider-Man 3"
if "has_recommended" not in st.session_state:
    st.session_state["has_recommended"] = False
if "recommendations" not in st.session_state:
    st.session_state["recommendations"] = []
if "rec_history" not in st.session_state:
    st.session_state["rec_history"] = []
if "selected_movie_id" not in st.session_state:
    st.session_state["selected_movie_id"] = None
if "selected_movie_title" not in st.session_state:
    st.session_state["selected_movie_title"] = None
if "selected_movie_source" not in st.session_state:
    st.session_state["selected_movie_source"] = "recommendation"
if "show_movie_details" not in st.session_state:
    st.session_state["show_movie_details"] = False

# Navigation callback helpers
def open_movie_details(movie_id, movie_title, source="recommendation"):
    """Opens the movie details screen for the given movie."""
    st.session_state["selected_movie_id"] = movie_id
    st.session_state["selected_movie_title"] = movie_title
    st.session_state["selected_movie_source"] = source
    st.session_state["show_movie_details"] = True

def close_movie_details():
    """Returns to the recommendation and catalog screen."""
    st.session_state["show_movie_details"] = False
    st.session_state["selected_movie_id"] = None
    st.session_state["selected_movie_title"] = None

def generate_recommendations(movie_name):
    """Computes top 10 recommendations and updates session state."""
    prev = st.session_state.get("selected_movie_name", "")
    if prev and prev != movie_name:
        history = st.session_state.get("rec_history", [])
        history.append(prev)
        st.session_state["rec_history"] = history[-10:]

    st.session_state["selected_movie_name"] = movie_name
    raw = recommender.recommend_content_based(movie_name, top_n=10)
    from concurrent.futures import ThreadPoolExecutor

    def _enrich_item(item):
        details = dict(fetch_movie_details(item["id"], fallback_title=item["title"]))
        details["similarity_score"] = item["similarity_score"]
        details["fallback_title"] = item["title"]
        return details

    with ThreadPoolExecutor(max_workers=8) as pool:
        recs = list(pool.map(_enrich_item, raw)) if raw else []

    st.session_state["recommendations"] = recs
    st.session_state["has_recommended"] = True

def explore_from_details(target_title):
    """Explores similar movies directly from within the details screen."""
    generate_recommendations(target_title)
    close_movie_details()

def revert_to_previous_recommendation():
    """Navigates back to the previous film in recommendation history."""
    history = st.session_state.get("rec_history", [])
    if history:
        prev_movie = history.pop()
        st.session_state["rec_history"] = history
        generate_recommendations(prev_movie)

# Pre-populate recommendations on startup if not yet computed
if not st.session_state.get("has_recommended"):
    generate_recommendations(st.session_state.get("selected_movie_name", "Spider-Man 3"))

# ---------------------------------------------------------
# 7. DEDICATED FULL-PAGE MOVIE DETAILS SCREEN (REUSED ACROSS ALL SECTIONS)
# ---------------------------------------------------------
def render_movie_details_page(movie_id, movie_title):
    """
    Renders the full-screen cinematic movie details page.
    This identical component is reused for Recommendations, Trending, Popular, and Search.
    """
    details = fetch_movie_details(movie_id, fallback_title=movie_title)

    # Top Navigation Back Button
    b_col1, b_col2 = st.columns([2, 5])
    with b_col1:
        st.button(
            "⬅️ Back to Recommendations",
            key="details_back_btn_top",
            on_click=close_movie_details,
            use_container_width=True
        )

    # A. Large Hero Section
    title = details.get("title", movie_title)
    original_title = details.get("original_title", title)
    tagline = details.get("tagline", "")
    backdrop_url = details.get("backdrop_url", PLACEHOLDER_BACKDROP)
    poster_url = details.get("poster_url", PLACEHOLDER_POSTER)
    rating = details.get("rating", 0.0)
    vote_count = details.get("vote_count", 0)
    year = details.get("year", "N/A")
    runtime = details.get("runtime", "N/A")
    genres = details.get("genres", [])
    director = details.get("director", "Not Available")
    cast = details.get("cast", [])
    trailer_key = details.get("trailer_key")
    language = details.get("language", "English")
    status = details.get("status", "Released")
    prod_companies = details.get("production_companies", "Independent")
    release_date = details.get("release_date", "N/A")
    overview = details.get("overview", "No storyline available.")

    genres_html = "".join([f'<span class="genre-badge">{g}</span>' for g in genres])

    st.markdown(f"""
    <div class="details-hero" style="background-image: url('{backdrop_url}');">
        <div class="details-hero-overlay"></div>
        <div class="details-hero-content">
            <span style="background: #E50914; color: #FFF; font-weight: 700; font-size: 0.72rem; padding: 4px 10px; border-radius: 4px; letter-spacing: 1px; text-transform: uppercase;">TMDB CERTIFIED</span>
            <h1 class="details-title">{title}</h1>
            {"<p class='details-tagline'>\"" + tagline + "\"</p>" if tagline else ""}
            <div style="margin-bottom: 14px;">{genres_html}</div>
            <div class="hero-meta">
                <span class="meta-pill" style="color: #FFD700;">★ {rating}/10 ({vote_count:,} TMDB votes)</span>
                <span class="meta-pill">📅 {year}</span>
                <span class="meta-pill">⏱️ {runtime}</span>
                <span class="meta-pill">🌐 {language}</span>
                <span class="meta-pill">🏷️ {status}</span>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # B. Movie Poster & Complete Information Grid
    p_col, i_col = st.columns([1, 2.2])

    with p_col:
        st.markdown("""
        <div style="border-radius: 16px; overflow: hidden; border: 1px solid rgba(255,255,255,0.08); box-shadow: 0 16px 36px rgba(0,0,0,0.6); margin-bottom: 20px;">
        """, unsafe_allow_html=True)
        st.image(poster_url, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

        if trailer_key:
            st.markdown(f"""
            <a href="https://www.youtube.com/watch?v={trailer_key}" target="_blank" style="text-decoration: none;">
                <div style="background: #E50914; color: #FFF; text-align: center; padding: 12px 18px; border-radius: 10px; font-weight: 700; font-size: 0.95rem; box-shadow: 0 4px 14px rgba(229,9,20,0.4); margin-bottom: 20px;">
                    ▶️ Watch Official Trailer
                </div>
            </a>
            """, unsafe_allow_html=True)

        if movies is not None and not movies[movies["title"] == title].empty:
            st.button(
                f"🎯 Find Similar Movies to '{title}'",
                key="details_rec_this",
                on_click=explore_from_details,
                args=(title,),
                use_container_width=True
            )

    with i_col:
        st.markdown("""
        <div class="section-header" style="margin-top: 0;">
            <div class="section-title">
                <span class="section-accent"></span>
                <span>Storyline & Synopsis</span>
            </div>
        </div>
        """, unsafe_allow_html=True)
        st.markdown(f"""
        <p style="color: #D6D6E6; font-size: 1.05rem; line-height: 1.7; margin-bottom: 24px;">
            {overview}
        </p>
        """, unsafe_allow_html=True)

        # Specifications Grid
        st.markdown("""
        <div class="section-header">
            <div class="section-title">
                <span class="section-accent"></span>
                <span>Movie Specifications</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

        spec_c1, spec_c2 = st.columns(2)
        with spec_c1:
            st.markdown(f"""
            <div class="spec-item">
                <div class="spec-label">Director</div>
                <div class="spec-val" style="color: #FF5A65;">{director}</div>
            </div>
            <div class="spec-item">
                <div class="spec-label">Release Date</div>
                <div class="spec-val">{release_date}</div>
            </div>
            <div class="spec-item">
                <div class="spec-label">Spoken Language</div>
                <div class="spec-val">{language}</div>
            </div>
            """, unsafe_allow_html=True)
        with spec_c2:
            st.markdown(f"""
            <div class="spec-item">
                <div class="spec-label">Original Title</div>
                <div class="spec-val">{original_title}</div>
            </div>
            <div class="spec-item">
                <div class="spec-label">Status</div>
                <div class="spec-val">{status}</div>
            </div>
            <div class="spec-item">
                <div class="spec-label">Production Companies</div>
                <div class="spec-val">{prod_companies}</div>
            </div>
            """, unsafe_allow_html=True)

    # C. Cast Section with Actual Photos
    if cast:
        st.markdown("""
        <div class="section-header" style="margin-top: 35px;">
            <div class="section-title">
                <span class="section-accent"></span>
                <span>🎭 Top Cast & Characters</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

        cast_cols = st.columns(min(8, len(cast)))
        for c_idx, actor in enumerate(cast[:8]):
            with cast_cols[c_idx]:
                photo_src = actor.get("photo") or PLACEHOLDER_AVATAR
                st.markdown(f"""
                <div class="cast-card">
                    <div class="cast-photo-wrapper">
                        <img class="cast-photo" src="{photo_src}" alt="{actor['name']}" loading="lazy"/>
                    </div>
                    <div class="cast-name" title="{actor['name']}">{actor['name']}</div>
                    <div class="cast-char" title="{actor['character']}">{actor['character']}</div>
                </div>
                """, unsafe_allow_html=True)

    # D. Official Trailer Embed
    if trailer_key:
        st.markdown("""
        <div class="section-header" style="margin-top: 35px;">
            <div class="section-title">
                <span class="section-accent"></span>
                <span>🎬 Official Trailer</span>
            </div>
        </div>
        """, unsafe_allow_html=True)
        st.video(f"https://www.youtube.com/watch?v={trailer_key}")
    else:
        st.markdown("""
        <div class="section-header" style="margin-top: 35px;">
            <div class="section-title">
                <span class="section-accent"></span>
                <span>🎬 Official Trailer</span>
            </div>
        </div>
        <p style="color: #8E8E9F; font-size: 0.9rem;">Official trailer is currently not available for this title.</p>
        """, unsafe_allow_html=True)

    # E. Similar Movies Section at the Bottom
    st.markdown(f"""
    <div class="section-header" style="margin-top: 40px;">
        <div>
            <div class="section-title">
                <span class="section-accent"></span>
                <span>🎯 More Movies Similar to '{title}'</span>
            </div>
            <div class="section-desc">Recommended by our machine learning model based on plot, genres, and themes.</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    sim_recs = recommender.recommend_content_based(title, top_n=5)
    if sim_recs:
        cols_sim = st.columns(min(5, len(sim_recs)))
        for s_idx, s_item in enumerate(sim_recs):
            with cols_sim[s_idx]:
                s_title = s_item.get("title")
                s_id = s_item.get("id")
                s_details = fetch_movie_details(s_id, fallback_title=s_title)
                s_poster = s_details.get("poster_url", PLACEHOLDER_POSTER)
                s_rating = s_details.get("rating", "N/A")
                s_year = s_details.get("year", "N/A")
                s_match = s_item.get("similarity_score", 0.0)
                s_genres = ", ".join(s_details.get("genres", [])[:2]) if s_details.get("genres") else "Feature"

                st.markdown(f"""
                <div class="movie-card">
                    <div class="card-poster-wrapper">
                        <span class="card-badge-rating">★ {s_rating}</span>
                        <span class="card-badge-year">{s_year}</span>
                        <span class="card-badge-similarity">{s_match}% Match</span>
                        <img class="card-poster-img" src="{s_poster}" alt="{s_title}" loading="lazy"/>
                    </div>
                    <div class="card-info">
                        <div class="card-title" title="{s_title}">{s_title}</div>
                        <div class="card-genres">{s_genres}</div>
                    </div>
                </div>
                """, unsafe_allow_html=True)

                st.button(
                    "🎬 View Details",
                    key=f"details_sim_{s_id}_{s_idx}",
                    on_click=open_movie_details,
                    args=(s_id, s_title, "similar"),
                    use_container_width=True
                )

    # Bottom Back Button
    st.markdown("<div style='height: 30px;'></div>", unsafe_allow_html=True)
    st.button(
        "⬅️ Back to Recommendations",
        key="details_back_btn_bottom",
        on_click=close_movie_details,
        use_container_width=True
    )

# ---------------------------------------------------------
# 8. ROUTING: DETAILS PAGE VS. MAIN HOME PAGE
# ---------------------------------------------------------
if st.session_state.get("show_movie_details") and st.session_state.get("selected_movie_id") is not None:
    # Render Dedicated Full-Screen Movie Details Page
    render_movie_details_page(
        st.session_state["selected_movie_id"],
        st.session_state.get("selected_movie_title", "Movie Details")
    )

else:
    # ---------------------------------------------------------
    # MAIN APPLICATION HOME SCREEN
    # ---------------------------------------------------------

    # Top Navbar
    st.markdown("""
    <div class="cinemind-navbar">
        <div class="cinemind-brand">
            <span>🎬</span>
            <span>CINE<span class="brand-accent">MIND</span></span>
        </div>
        <div class="brand-tagline">
            <span>Personalized Movie Recommendations</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Hero Banner
    hero_id = 557  # Spider-Man
    if movies is not None and not movies[movies["title"] == "Spider-Man 3"].empty:
        hero_id = int(movies[movies["title"] == "Spider-Man 3"].iloc[0]["id"])

    hero_details = fetch_movie_details(hero_id)

    st.markdown(f"""
    <div class="hero-banner" style="background-image: url('{hero_details['backdrop_url']}');">
        <div class="hero-overlay"></div>
        <div class="hero-content">
            <div class="hero-badge">🔥 FEATURED SHOWCASE</div>
            <h1 class="hero-title">Movie Recommendation System</h1>
            <p class="hero-subtitle">Discover Movies You'll Love. Select any film to receive personalized top recommendations with real-time posters, ratings, trailers, and cast details.</p>
            <div class="hero-meta">
                <span class="meta-pill" style="color: #FFD700;">★ {hero_details['rating']}/10</span>
                <span class="meta-pill">📅 {hero_details['year']}</span>
                <span class="meta-pill">⏱️ {hero_details['runtime']}</span>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Tabs
    tab_rec, tab_trending, tab_popular, tab_search = st.tabs([
        "🎯 Movie Recommendations",
        "🔥 Trending This Week",
        "⭐ All-Time Popular",
        "🔍 Search Movies"
    ])

    # =========================================================
    # TAB 1: MOVIE RECOMMENDATIONS (TOP 10)
    # =========================================================
    with tab_rec:
        st.markdown("""
        <div class="section-header">
            <div>
                <div class="section-title">
                    <span class="section-accent"></span>
                    <span>Get Instant Movie Recommendations</span>
                </div>
                <div class="section-desc">Select any film below to discover the Top 10 most relevant recommendations.</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        if movies is not None:
            movie_titles_list = list(movies["title"].values)
        else:
            movie_titles_list = ["Spider-Man 3"]

        current_movie = st.session_state.get("selected_movie_name", "Spider-Man 3")
        try:
            current_idx = movie_titles_list.index(current_movie)
        except ValueError:
            current_idx = 0

        col_select, col_btn = st.columns([4.2, 1.2])

        with col_select:
            selected_movie = st.selectbox(
                "Select or Search a Movie Title",
                options=movie_titles_list,
                index=current_idx,
                help="Type to find any movie title."
            )

        with col_btn:
            st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
            st.button(
                "✨ Recommend",
                key="btn_recommend_submit",
                on_click=generate_recommendations,
                args=(selected_movie,),
                use_container_width=True
            )

        # Render Recommendations from Persistent Session State
        if st.session_state.get("has_recommended") and st.session_state.get("recommendations"):
            recs = st.session_state["recommendations"]
            active_movie = st.session_state.get("selected_movie_name", selected_movie)

            # History Back Button
            history = st.session_state.get("rec_history", [])
            if history:
                b_col, _, _ = st.columns([1.5, 4, 1.5])
                with b_col:
                    st.button(
                        "⬅️ Back to Previous",
                        key="back_history_btn",
                        on_click=revert_to_previous_recommendation,
                        use_container_width=True
                    )

            st.markdown(f"""
            <div class="section-header" style="margin-top: 15px;">
                <div>
                    <div class="section-title">
                        <span class="section-accent"></span>
                        <span>Top 10 Recommendations for <span style="color: #E50914;">'{active_movie}'</span></span>
                    </div>
                    <div class="section-desc">Ranked by relevance. Click <b>🎬 View Details</b> on any card to open its complete cinematic details page.</div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            # Render Top 10 in two clean 5-card rows
            for row_start in range(0, len(recs), 5):
                row_slice = recs[row_start : row_start + 5]
                cols = st.columns(len(row_slice))

                for col_idx, movie_item in enumerate(row_slice):
                    with cols[col_idx]:
                        card_title = movie_item.get("fallback_title", movie_item.get("title", "Unknown"))
                        poster = movie_item.get("poster_url", PLACEHOLDER_POSTER)
                        rating = movie_item.get("rating", "N/A")
                        year = movie_item.get("year", "N/A")
                        sim_pct = movie_item.get("similarity_score", 0.0)
                        genres_str = ", ".join(movie_item.get("genres", [])[:2]) if movie_item.get("genres") else "Drama"

                        st.markdown(f"""
                        <div class="movie-card">
                            <div class="card-poster-wrapper">
                                <span class="card-badge-rating">★ {rating}</span>
                                <span class="card-badge-year">{year}</span>
                                <span class="card-badge-similarity">{sim_pct}% Match</span>
                                <img class="card-poster-img" src="{poster}" alt="{card_title}" loading="lazy"/>
                            </div>
                            <div class="card-info">
                                <div class="card-title" title="{card_title}">{card_title}</div>
                                <div class="card-genres">{genres_str}</div>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)

                        # SINGLE FULL-WIDTH VIEW DETAILS BUTTON (Uses Callback)
                        st.button(
                            "🎬 View Details",
                            key=f"view_rec_{movie_item['id']}_{row_start+col_idx}",
                            on_click=open_movie_details,
                            args=(movie_item["id"], card_title, "recommendation"),
                            use_container_width=True
                        )

        else:
            st.markdown("""
            <div style="background: rgba(21,21,29,0.7); border: 1px dashed rgba(255,255,255,0.12); border-radius: 14px; padding: 30px; text-align: center; margin-top: 25px;">
                <div style="font-size: 2.2rem; margin-bottom: 8px;">🎬</div>
                <h3 style="color: #FFFFFF; font-size: 1.25rem; font-weight: 700; margin-bottom: 6px;">Ready to Explore?</h3>
                <p style="color: #9999AA; max-width: 550px; margin: 0 auto 18px auto; font-size: 0.9rem;">
                    Select any film above and click <b>✨ Recommend</b> to view the top 10 personalized movie recommendations.
                </p>
            </div>
            """, unsafe_allow_html=True)

    # =========================================================
    # TAB 2: TRENDING THIS WEEK
    # =========================================================
    with tab_trending:
        st.markdown("""
        <div class="section-header">
            <div>
                <div class="section-title">
                    <span class="section-accent"></span>
                    <span>🔥 Trending Movies This Week</span>
                </div>
                <div class="section-desc">The most watched and trending releases globally right now.</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        trending_list = fetch_trending_movies()
        if trending_list:
            cols_trend = st.columns(4)
            for idx, m in enumerate(trending_list[:4]):
                with cols_trend[idx]:
                    st.markdown(f"""
                    <div class="movie-card">
                        <div class="card-poster-wrapper">
                            <span class="card-badge-rating">★ {m['rating']}</span>
                            <span class="card-badge-year">{m['year']}</span>
                            <img class="card-poster-img" src="{m['poster_url']}" alt="{m['title']}"/>
                        </div>
                        <div class="card-info">
                            <div class="card-title" title="{m['title']}">{m['title']}</div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    st.button(
                        "🎬 View Details",
                        key=f"trend_view_{m['id']}_{idx}",
                        on_click=open_movie_details,
                        args=(m["id"], m["title"], "trending"),
                        use_container_width=True
                    )

    # =========================================================
    # TAB 3: ALL-TIME POPULAR
    # =========================================================
    with tab_popular:
        st.markdown("""
        <div class="section-header">
            <div>
                <div class="section-title">
                    <span class="section-accent"></span>
                    <span>⭐ Popular Movies & All-Time Hits</span>
                </div>
                <div class="section-desc">Audience favorites with highest overall engagement.</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        popular_list = fetch_popular_movies()
        if popular_list:
            cols_pop = st.columns(4)
            for idx, m in enumerate(popular_list[:4]):
                with cols_pop[idx]:
                    st.markdown(f"""
                    <div class="movie-card">
                        <div class="card-poster-wrapper">
                            <span class="card-badge-rating">★ {m['rating']}</span>
                            <span class="card-badge-year">{m['year']}</span>
                            <img class="card-poster-img" src="{m['poster_url']}" alt="{m['title']}"/>
                        </div>
                        <div class="card-info">
                            <div class="card-title" title="{m['title']}">{m['title']}</div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    st.button(
                        "🎬 View Details",
                        key=f"pop_view_{m['id']}_{idx}",
                        on_click=open_movie_details,
                        args=(m["id"], m["title"], "popular"),
                        use_container_width=True
                    )

    # =========================================================
    # TAB 4: SEARCH FUNCTIONALITY
    # =========================================================
    with tab_search:
        st.markdown("""
        <div class="section-header">
            <div>
                <div class="section-title">
                    <span class="section-accent"></span>
                    <span>Search Movies by Title</span>
                </div>
                <div class="section-desc">Search through the library to explore any film or discover recommendations.</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        search_query = st.text_input(
            "Enter Movie Title",
            placeholder="e.g., Spider-Man, Inception, Batman, Avengers, Interstellar...",
            help="Type any movie title to search."
        )

        if search_query.strip():
            if movies is not None:
                filtered = movies[movies["title"].str.contains(search_query.strip(), case=False, na=False, regex=False)].head(8)
            else:
                filtered = pd.DataFrame()

            if not filtered.empty:
                st.markdown(f"<p style='color: #8E8E9F;'>Found <b>{len(filtered)}</b> matching titles:</p>", unsafe_allow_html=True)
                cols_search = st.columns(min(4, len(filtered)))
                for idx, (_, row) in enumerate(filtered.iterrows()):
                    col = cols_search[idx % min(4, len(filtered))]
                    with col:
                        m_id = row.get("id", idx)
                        m_title = row.get("title")
                        details = fetch_movie_details(m_id, fallback_title=m_title)

                        st.markdown(f"""
                        <div class="movie-card">
                            <div class="card-poster-wrapper">
                                <span class="card-badge-rating">★ {details['rating']}</span>
                                <span class="card-badge-year">{details['year']}</span>
                                <img class="card-poster-img" src="{details['poster_url']}" alt="{m_title}"/>
                            </div>
                            <div class="card-info">
                                <div class="card-title" title="{m_title}">{m_title}</div>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)

                        st.button(
                            "🎬 View Details",
                            key=f"search_view_{m_id}_{idx}",
                            on_click=open_movie_details,
                            args=(m_id, m_title, "search"),
                            use_container_width=True
                        )
            else:
                st.info(f"No movie matches '{search_query}'. Try searching for 'Spider-Man', 'Interstellar', or 'Avatar'.")

    # Footer
    st.markdown("""
    <div class="cinemind-footer">
        <p><b>🎬 CineMind | Movie Recommendation System</b></p>
        <p style="margin-top: 6px;">Designed for movie lovers. Discover your next favorite film.</p>
    </div>
    """, unsafe_allow_html=True)
