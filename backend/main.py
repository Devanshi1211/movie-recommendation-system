"""
=============================================================================
FastAPI Backend: main.py
Project: Cinematic Movie Recommendation System (CineMind)
Description:
    Production REST API serving Machine Learning Recommendations,
    TMDB metadata enrichment, trending/popular discovery, and movie details.
    Optimized for low memory usage, fast cold starts, pooled TMDB calls,
    bounded TTL caching, GZip compression, and resilient error handling.
=============================================================================
"""

import logging
import os
import re
import threading
import time
from collections import OrderedDict, deque
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

import requests
from fastapi import FastAPI, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from requests.adapters import HTTPAdapter

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    from backend.recommendation import MovieRecommender
except ImportError:
    from recommendation import MovieRecommender

# ---------------------------------------------------------
# LOGGING CONFIGURATION (never logs API keys or secrets)
# ---------------------------------------------------------
logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("cinemind.api")

# ---------------------------------------------------------
# INITIALIZE FASTAPI APP
# ---------------------------------------------------------
app = FastAPI(
    title="Cinematic Movie Recommendation Engine API",
    description="REST API for ML Content-Based Filtering & TMDB Movie Discovery",
    version="2.1.0",
)

# GZip compression for JSON responses (/api/movies/titles, /api/recommend, etc.)
app.add_middleware(GZipMiddleware, minimum_size=500)

# Configure CORS for Frontend (Render Static Site / Vercel) and Local Development
_raw_origins = os.environ.get("ALLOWED_ORIGINS") or os.environ.get("FRONTEND_URL") or ""
_cors_origins = [o.strip().rstrip("/") for o in _raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins if _cors_origins else ["*"],
    allow_credentials=bool(_cors_origins),
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

# ---------------------------------------------------------
# IN-MEMORY RATE LIMITER & SECURITY HEADERS MIDDLEWARE
# ---------------------------------------------------------
_RATE_LIMIT_WINDOW = 60.0
_RATE_LIMIT_MAX_REQUESTS = int(os.environ.get("RATE_LIMIT_PER_MIN", "180"))
_rate_buckets: dict[str, deque] = {}
_rate_lock = threading.Lock()


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    path = request.url.path
    # Skip rate limiting for lightweight root/health checks and CORS preflight
    if request.method != "OPTIONS" and path not in ("/", "/api/health"):
        client_ip = (
            request.headers.get("x-forwarded-for", "").split(",")[0].strip()
            or (request.client.host if request.client else "unknown")
        )
        now = time.monotonic()
        with _rate_lock:
            bucket = _rate_buckets.get(client_ip)
            if bucket is None:
                # Prevent unbounded memory growth from unique IPs
                if len(_rate_buckets) > 2000:
                    _rate_buckets.clear()
                bucket = deque()
                _rate_buckets[client_ip] = bucket
            while bucket and (now - bucket[0]) > _RATE_LIMIT_WINDOW:
                bucket.popleft()
            if len(bucket) >= _RATE_LIMIT_MAX_REQUESTS:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests. Please try again shortly."},
                )
            bucket.append(now)

    t0 = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")

    if path.startswith("/api/"):
        logger.info("%s %s -> %s (%.1fms)", request.method, path, response.status_code, elapsed_ms)

    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled error on %s %s: %s", request.method, request.url.path, type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred. Please try again."},
    )


# ---------------------------------------------------------
# LOAD LIGHTWEIGHT ML RECOMMENDER ONCE AT STARTUP
# ---------------------------------------------------------
_base_dir = os.path.dirname(os.path.abspath(__file__))
_local_models_dir = os.path.join(_base_dir, "models")
_parent_models_dir = os.path.abspath(os.path.join(_base_dir, "..", "models"))
models_dir = _local_models_dir if os.path.isdir(_local_models_dir) else _parent_models_dir
recommender = MovieRecommender(models_dir=models_dir)

# Inline SVG placeholders (zero external network latency, immune to CDN failures)
PLACEHOLDER_POSTER = (
    "data:image/svg+xml;utf8,"
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 342 513'>"
    "<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'>"
    "<stop offset='0%25' stop-color='%2315151D'/><stop offset='100%25' stop-color='%230B0B0E'/>"
    "</linearGradient></defs>"
    "<rect width='342' height='513' fill='url(%23g)'/>"
    "<circle cx='171' cy='220' r='44' fill='%23E50914' fill-opacity='0.18' stroke='%23E50914' stroke-opacity='0.5' stroke-width='2'/>"
    "<polygon points='159,202 159,238 191,220' fill='%23E50914'/>"
    "<text x='171' y='305' text-anchor='middle' fill='%238E8E9F' font-family='sans-serif' font-size='16' font-weight='600'>CineMind</text>"
    "<text x='171' y='328' text-anchor='middle' fill='%235E5E6E' font-family='sans-serif' font-size='12'>Poster Unavailable</text>"
    "</svg>"
)
PLACEHOLDER_BACKDROP = (
    "data:image/svg+xml;utf8,"
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1280 720'>"
    "<defs><linearGradient id='bg' x1='0' y1='0' x2='1' y2='1'>"
    "<stop offset='0%25' stop-color='%23181822'/><stop offset='60%25' stop-color='%230F0F15'/><stop offset='100%25' stop-color='%230B0B0E'/>"
    "</linearGradient></defs>"
    "<rect width='1280' height='720' fill='url(%23bg)'/>"
    "</svg>"
)

_TRAILER_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")


def get_api_key() -> str:
    return os.environ.get("TMDB_API_KEY", "").strip()


# ---------------------------------------------------------
# BOUNDED THREAD-SAFE TTL + LRU CACHE
# ---------------------------------------------------------
class TTLCache:
    def __init__(self, maxsize: int = 500, ttl_seconds: float = 3600.0):
        self.maxsize = maxsize
        self.ttl = ttl_seconds
        self._data: OrderedDict = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key):
        now = time.monotonic()
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if now > expires_at:
                del self._data[key]
                return None
            self._data.move_to_end(key)
            return value

    def set(self, key, value):
        now = time.monotonic()
        with self._lock:
            if key in self._data:
                del self._data[key]
            elif len(self._data) >= self.maxsize:
                self._data.popitem(last=False)
            self._data[key] = (now + self.ttl, value)

    def __len__(self):
        with self._lock:
            return len(self._data)


_card_cache = TTLCache(maxsize=2500, ttl_seconds=86400)
_details_cache = TTLCache(maxsize=500, ttl_seconds=86400)
_tmdb_id_cache = TTLCache(maxsize=1500, ttl_seconds=86400)
_trending_cache = TTLCache(maxsize=10, ttl_seconds=1800)
_popular_cache = TTLCache(maxsize=10, ttl_seconds=1800)
_recommend_cache = TTLCache(maxsize=400, ttl_seconds=3600)
_search_cache = TTLCache(maxsize=400, ttl_seconds=1800)

# Shared HTTP connection pool and worker pool
_http_session = requests.Session()
_http_adapter = HTTPAdapter(pool_connections=32, pool_maxsize=32)
_http_session.mount("https://", _http_adapter)
_http_session.mount("http://", _http_adapter)
_http_session.headers.update({"Accept": "application/json", "User-Agent": "CineMind-API/2.1"})

_tmdb_pool = ThreadPoolExecutor(max_workers=10)
_tmdb_auth_warned = False


def _tmdb_get_json(url: str, timeout=(2.5, 4.0), retries: int = 2) -> Optional[dict]:
    """Performs a resilient pooled GET to TMDB with bounded retries and safe logging."""
    global _tmdb_auth_warned
    for attempt in range(retries + 1):
        try:
            res = _http_session.get(url, timeout=timeout)
            if res.status_code == 200:
                return res.json()
            if res.status_code in (401, 403):
                if not _tmdb_auth_warned:
                    logger.warning("TMDB API returned HTTP %s (check TMDB_API_KEY configuration).", res.status_code)
                    _tmdb_auth_warned = True
                return None
            if res.status_code == 404:
                return None
            if res.status_code == 429:
                retry_after = min(float(res.headers.get("Retry-After", "0.5") or 0.5), 1.5)
                if attempt < retries:
                    time.sleep(retry_after)
                    continue
                return None
            if res.status_code in (500, 502, 503, 504) and attempt < retries:
                time.sleep(0.25 * (2 ** attempt))
                continue
            return None
        except requests.RequestException:
            if attempt < retries:
                time.sleep(0.2 * (2 ** attempt))
                continue
            return None
    return None


def search_tmdb_movie_id(title: str) -> Optional[int]:
    """Search TMDB API by title and return matching ID (cached)."""
    api_key = get_api_key()
    clean_title = str(title or "").strip()
    if not clean_title or not api_key:
        return None

    cache_key = clean_title.lower()
    cached = _tmdb_id_cache.get(cache_key)
    if cached is not None:
        return cached if cached > 0 else None

    url = (
        f"https://api.themoviedb.org/3/search/movie"
        f"?api_key={api_key}&query={requests.utils.quote(clean_title)}&language=en-US&page=1"
    )
    payload = _tmdb_get_json(url)
    if payload:
        results = payload.get("results", [])
        if results:
            chosen_id = results[0].get("id")
            for r in results:
                if (
                    r.get("title", "").strip().lower() == cache_key
                    or r.get("original_title", "").strip().lower() == cache_key
                ):
                    chosen_id = r.get("id")
                    break
            if chosen_id:
                _tmdb_id_cache.set(cache_key, int(chosen_id))
                return int(chosen_id)
    _tmdb_id_cache.set(cache_key, -1)
    return None


def _build_local_fallback(movie_id, fallback_title=None):
    """Builds a rich metadata response from the local dataset when TMDB is unavailable."""
    local_row = recommender.get_movie_row_by_id(movie_id)
    if local_row is None and fallback_title:
        local_row = recommender.get_movie_row(fallback_title)

    if local_row is not None:
        raw_genres = local_row.get("genres", [])
        genres = list(raw_genres) if isinstance(raw_genres, (list, tuple)) else ["Feature Film"]
        raw_cast = local_row.get("cast", [])
        cast = [
            {"name": name, "character": "Cast", "photo": None}
            for name in (raw_cast if isinstance(raw_cast, (list, tuple)) else [])
        ]
        runtime_val = local_row.get("runtime", 0)
        try:
            runtime_str = f"{int(float(runtime_val))} mins" if runtime_val and float(runtime_val) > 0 else "N/A"
        except (TypeError, ValueError):
            runtime_str = "N/A"

        return {
            "id": int(local_row.get("id", movie_id or 0)),
            "title": str(local_row.get("title") or fallback_title or "Movie Details"),
            "original_title": str(local_row.get("title") or fallback_title or "N/A"),
            "tagline": "",
            "overview": str(local_row.get("overview") or "Synopsis unavailable."),
            "rating": round(float(local_row.get("vote_average", 7.0) or 7.0), 1),
            "vote_count": int(local_row.get("vote_count", 0) or 0),
            "release_date": str(local_row.get("release_date", "N/A") or "N/A"),
            "year": str(local_row.get("release_year", "N/A") or "N/A"),
            "genres": genres or ["Feature Film"],
            "runtime": runtime_str,
            "status": "Released",
            "production_companies": "Dataset Catalog",
            "poster_url": PLACEHOLDER_POSTER,
            "backdrop_url": PLACEHOLDER_BACKDROP,
            "director": str(local_row.get("director") or "Not Available"),
            "cast": cast,
            "trailer_key": None,
            "language": "English",
            "status_code": "fallback",
        }

    return {
        "id": movie_id,
        "title": fallback_title or "Movie Details",
        "original_title": fallback_title or "N/A",
        "tagline": "",
        "overview": "Live TMDB synopsis is currently unavailable.",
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
        "status_code": "fallback",
    }


def fetch_movie_card(movie_id, fallback_title=None) -> dict:
    """
    Lightweight TMDB lookup for movie cards (uses w342 poster & omits credits/videos).
    Reuses cached full details if already present to avoid redundant TMDB calls.
    """
    cache_key = f"{movie_id}_{fallback_title}"
    cached_details = _details_cache.get(cache_key)
    if cached_details is not None:
        return {
            "id": cached_details["id"],
            "title": cached_details["title"],
            "rating": cached_details["rating"],
            "year": cached_details["year"],
            "genres": cached_details["genres"],
            "poster_url": cached_details["poster_url"].replace("/t/p/w500", "/t/p/w342"),
            "status_code": cached_details["status_code"],
        }

    cached_card = _card_cache.get(cache_key)
    if cached_card is not None:
        return cached_card

    api_key = get_api_key()
    try:
        valid_id = int(movie_id)
    except (ValueError, TypeError):
        valid_id = None

    data = None
    if api_key and valid_id and valid_id > 0:
        url = f"https://api.themoviedb.org/3/movie/{valid_id}?api_key={api_key}&language=en-US"
        data = _tmdb_get_json(url)

    if api_key and not data and fallback_title:
        searched_id = search_tmdb_movie_id(fallback_title)
        if searched_id and searched_id != valid_id:
            url = f"https://api.themoviedb.org/3/movie/{searched_id}?api_key={api_key}&language=en-US"
            data = _tmdb_get_json(url)

    if data:
        poster_path = data.get("poster_path")
        raw_date = data.get("release_date", "N/A")
        card = {
            "id": data.get("id", movie_id),
            "title": data.get("title", fallback_title or "Unknown Title"),
            "rating": round(float(data.get("vote_average", 0.0) or 0.0), 1),
            "year": raw_date[:4] if raw_date and raw_date != "N/A" else "N/A",
            "genres": [g["name"] for g in data.get("genres", []) if g.get("name")],
            "poster_url": f"https://image.tmdb.org/t/p/w342{poster_path}" if poster_path else PLACEHOLDER_POSTER,
            "status_code": "success",
        }
        _card_cache.set(cache_key, card)
        return card

    fallback = _build_local_fallback(movie_id, fallback_title)
    card = {
        "id": fallback["id"],
        "title": fallback["title"],
        "rating": fallback["rating"],
        "year": fallback["year"],
        "genres": fallback["genres"],
        "poster_url": fallback["poster_url"],
        "status_code": "fallback",
    }
    if api_key:
        _card_cache.set(cache_key, card)
    return card


def fetch_movie_details(movie_id, fallback_title=None) -> dict:
    """Fetch complete movie details with credits and videos (cached)."""
    cache_key = f"{movie_id}_{fallback_title}"
    cached = _details_cache.get(cache_key)
    if cached is not None:
        return cached

    api_key = get_api_key()
    try:
        valid_id = int(movie_id)
    except (ValueError, TypeError):
        valid_id = None

    data = None
    if api_key and valid_id and valid_id > 0:
        url = f"https://api.themoviedb.org/3/movie/{valid_id}?api_key={api_key}&language=en-US&append_to_response=credits,videos"
        data = _tmdb_get_json(url)

    if api_key and not data and fallback_title:
        searched_id = search_tmdb_movie_id(fallback_title)
        if searched_id and searched_id != valid_id:
            url = f"https://api.themoviedb.org/3/movie/{searched_id}?api_key={api_key}&language=en-US&append_to_response=credits,videos"
            data = _tmdb_get_json(url)

    if data:
        poster_path = data.get("poster_path")
        backdrop_path = data.get("backdrop_path")
        crew = data.get("credits", {}).get("crew", [])
        directors = [c["name"] for c in crew if c.get("job") == "Director" and c.get("name")]

        cast_list = data.get("credits", {}).get("cast", [])
        cast = []
        for c in cast_list[:8]:
            photo_path = c.get("profile_path")
            cast.append({
                "name": c.get("name", "Unknown Actor"),
                "character": c.get("character", "Role"),
                "photo": f"https://image.tmdb.org/t/p/w185{photo_path}" if photo_path else None,
            })

        videos = data.get("videos", {}).get("results", [])
        trailer_key = None
        for vid in videos:
            key_candidate = vid.get("key")
            if (
                vid.get("site") == "YouTube"
                and vid.get("type") in ("Trailer", "Teaser")
                and isinstance(key_candidate, str)
                and _TRAILER_KEY_RE.match(key_candidate)
            ):
                trailer_key = key_candidate
                break

        languages = [
            lang.get("english_name", lang.get("name", ""))
            for lang in data.get("spoken_languages", [])
            if lang.get("english_name") or lang.get("name")
        ]
        raw_date = data.get("release_date", "N/A")
        prod_companies = [pc.get("name") for pc in data.get("production_companies", []) if pc.get("name")]

        result = {
            "id": data.get("id", movie_id),
            "title": data.get("title", fallback_title or "Unknown Title"),
            "original_title": data.get("original_title", data.get("title", "N/A")),
            "tagline": data.get("tagline", ""),
            "overview": data.get("overview") or "No synopsis available.",
            "rating": round(float(data.get("vote_average", 0.0) or 0.0), 1),
            "vote_count": int(data.get("vote_count", 0) or 0),
            "release_date": raw_date or "N/A",
            "year": raw_date[:4] if raw_date and raw_date != "N/A" else "N/A",
            "genres": [g["name"] for g in data.get("genres", []) if g.get("name")],
            "runtime": f"{data.get('runtime', 0)} mins" if data.get("runtime") else "N/A",
            "status": data.get("status", "Released"),
            "production_companies": ", ".join(prod_companies[:4]) if prod_companies else "Independent",
            "poster_url": f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else PLACEHOLDER_POSTER,
            "backdrop_url": f"https://image.tmdb.org/t/p/w1280{backdrop_path}" if backdrop_path else PLACEHOLDER_BACKDROP,
            "backdrop_mobile_url": f"https://image.tmdb.org/t/p/w780{backdrop_path}" if backdrop_path else PLACEHOLDER_BACKDROP,
            "director": ", ".join(directors) if directors else "Not Available",
            "cast": cast,
            "trailer_key": trailer_key,
            "language": ", ".join(languages) if languages else (data.get("original_language", "en").upper()),
            "status_code": "success",
        }
        _details_cache.set(cache_key, result)
        return result

    fallback_result = _build_local_fallback(movie_id, fallback_title)
    if api_key:
        _details_cache.set(cache_key, fallback_result)
    return fallback_result


def _format_tmdb_list_item(m: dict) -> dict:
    poster = m.get("poster_path")
    backdrop = m.get("backdrop_path")
    raw_date = m.get("release_date") or "N/A"
    return {
        "id": m.get("id"),
        "title": m.get("title"),
        "overview": m.get("overview") or "No synopsis.",
        "rating": round(float(m.get("vote_average", 0.0) or 0.0), 1),
        "year": raw_date[:4] if raw_date != "N/A" else "N/A",
        "poster_url": f"https://image.tmdb.org/t/p/w342{poster}" if poster else PLACEHOLDER_POSTER,
        "backdrop_url": f"https://image.tmdb.org/t/p/w1280{backdrop}" if backdrop else PLACEHOLDER_BACKDROP,
    }


# ---------------------------------------------------------
# PYDANTIC SCHEMAS
# ---------------------------------------------------------
class RecommendRequest(BaseModel):
    movie_title: str = Field(..., min_length=1, max_length=200)
    top_n: int = Field(default=10, ge=1, le=30)


# ---------------------------------------------------------
# API ROUTES
# ---------------------------------------------------------
@app.get("/")
def read_root():
    return {
        "message": "CineMind ML Movie Recommendation Engine API is running",
        "version": "2.1.0",
        "documentation": "/docs",
    }


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "movies_loaded": len(recommender.movies) if recommender.movies is not None else 0,
        "similarity_matrix_loaded": recommender.is_ready(),
    }


@app.get("/api/movies/titles")
def get_movie_titles(response: Response):
    """Returns list of all available movie titles in dataset."""
    response.headers["Cache-Control"] = "public, max-age=86400"
    titles = recommender.get_all_titles()
    return {"count": len(titles), "titles": titles}


@app.get("/api/movies/search")
def search_movies(
    q: str = Query(..., min_length=1, max_length=120),
    page: int = Query(1, ge=1, le=20),
    limit: int = Query(8, ge=1, le=20),
):
    """Search movies safely (non-regex) in local dataset and enrich with TMDB cards in parallel."""
    if recommender.movies is None:
        return {"query": q, "count": 0, "total": 0, "page": page, "has_more": False, "results": []}

    clean_q = q.strip()
    if not clean_q:
        return {"query": q, "count": 0, "total": 0, "page": page, "has_more": False, "results": []}

    cache_key = f"{clean_q.lower()}::{page}::{limit}"
    cached = _search_cache.get(cache_key)
    if cached is not None:
        return cached

    offset = (page - 1) * limit
    items, total = recommender.search_titles(clean_q, limit=limit, offset=offset)
    results = list(_tmdb_pool.map(lambda p: fetch_movie_card(p[0], fallback_title=p[1]), items))

    payload = {
        "query": clean_q,
        "count": len(results),
        "total": total,
        "page": page,
        "limit": limit,
        "has_more": (offset + len(results)) < total,
        "results": results,
    }
    _search_cache.set(cache_key, payload)
    return payload


def _fetch_tmdb_collection(cache: TTLCache, endpoint_template: str, page: int, limit: int) -> dict:
    """Shared handler for paginated TMDB Trending & Popular feeds."""
    api_key = get_api_key()
    if not api_key:
        return {"results": [], "page": page, "has_more": False, "message": "TMDB_API_KEY is not configured."}

    tmdb_page = ((page - 1) * limit) // 20 + 1
    in_page_offset = ((page - 1) * limit) % 20

    raw_list = cache.get(tmdb_page)
    if raw_list is None:
        url = endpoint_template.format(api_key=api_key, tmdb_page=tmdb_page)
        data = _tmdb_get_json(url, timeout=(2.5, 5.0))
        if not data:
            return {"results": [], "page": page, "has_more": False}
        raw_list = [_format_tmdb_list_item(m) for m in data.get("results", [])]
        if raw_list:
            cache.set(tmdb_page, raw_list)

    sliced = raw_list[in_page_offset : in_page_offset + limit]
    has_more = (in_page_offset + len(sliced)) < len(raw_list) or tmdb_page < 5
    return {
        "results": sliced,
        "page": page,
        "limit": limit,
        "count": len(sliced),
        "has_more": has_more and len(sliced) > 0,
    }


@app.get("/api/movies/trending")
def get_trending_movies(
    response: Response,
    page: int = Query(1, ge=1, le=10),
    limit: int = Query(8, ge=1, le=20),
):
    """Fetch weekly trending movies from TMDB with TTL caching and pagination."""
    response.headers["Cache-Control"] = "public, max-age=1800"
    return _fetch_tmdb_collection(
        _trending_cache,
        "https://api.themoviedb.org/3/trending/movie/week?api_key={api_key}&page={tmdb_page}",
        page,
        limit,
    )


@app.get("/api/movies/popular")
def get_popular_movies(
    response: Response,
    page: int = Query(1, ge=1, le=10),
    limit: int = Query(8, ge=1, le=20),
):
    """Fetch popular movies from TMDB with TTL caching and pagination."""
    response.headers["Cache-Control"] = "public, max-age=1800"
    return _fetch_tmdb_collection(
        _popular_cache,
        "https://api.themoviedb.org/3/movie/popular?api_key={api_key}&language=en-US&page={tmdb_page}",
        page,
        limit,
    )


@app.get("/api/movies/{movie_id}")
def get_movie_by_id(movie_id: int, response: Response, title: Optional[str] = None):
    """Returns complete cinematic movie details by ID with title fallback."""
    if movie_id < 0:
        return JSONResponse(status_code=400, content={"detail": "Invalid movie ID."})
    response.headers["Cache-Control"] = "public, max-age=3600"
    return fetch_movie_details(movie_id, fallback_title=title)


@app.get("/api/movies/{movie_id}/similar")
def get_similar_movies(movie_id: int, response: Response, title: Optional[str] = None):
    """Returns 5 similar movies using ML Content-Based Cosine Similarity."""
    if movie_id < 0:
        return JSONResponse(status_code=400, content={"detail": "Invalid movie ID."})

    response.headers["Cache-Control"] = "public, max-age=3600"

    # Prefer local dataset match by ID first so TMDB localized titles don't break ML lookup
    target_title = None
    matched_row = recommender.get_movie_row_by_id(movie_id)
    if matched_row is not None:
        target_title = matched_row["title"]
    elif title:
        target_title = recommender.resolve_title(title) or title

    if not target_title:
        details = fetch_movie_details(movie_id)
        target_title = details.get("title")

    if not target_title:
        return {"movie_id": movie_id, "similar": []}

    raw = recommender.recommend_content_based(target_title, top_n=5)
    if not raw:
        resolved = recommender.resolve_title(target_title)
        if resolved:
            target_title = resolved
            raw = recommender.recommend_content_based(target_title, top_n=5)

    def _enrich(item):
        card = dict(fetch_movie_card(item["id"], fallback_title=item["title"]))
        card["similarity_score"] = item["similarity_score"]
        card["fallback_title"] = item["title"]
        return card

    similar_movies = list(_tmdb_pool.map(_enrich, raw)) if raw else []
    return {"movie_id": movie_id, "target_title": target_title, "similar": similar_movies}


@app.post("/api/recommend")
def recommend_movies(payload: RecommendRequest):
    """
    Main ML Recommendation Endpoint:
    Returns Top N similar movies ranked by cosine similarity score.
    """
    movie_title = payload.movie_title.strip()
    top_n = payload.top_n

    cache_key = f"{movie_title.lower()}::{top_n}"
    cached = _recommend_cache.get(cache_key)
    if cached is not None:
        return cached

    raw = recommender.recommend_content_based(movie_title, top_n=top_n)
    resolved_title = movie_title
    if not raw:
        candidate = recommender.resolve_title(movie_title)
        if candidate:
            resolved_title = candidate
            raw = recommender.recommend_content_based(resolved_title, top_n=top_n)

    if not raw:
        return {
            "movie_title": payload.movie_title,
            "count": 0,
            "recommendations": [],
            "message": f"No recommendations found for '{payload.movie_title}'.",
        }

    def _enrich(item):
        card = dict(fetch_movie_card(item["id"], fallback_title=item["title"]))
        card["similarity_score"] = item["similarity_score"]
        card["fallback_title"] = item["title"]
        return card

    enriched = list(_tmdb_pool.map(_enrich, raw))
    result = {
        "movie_title": resolved_title,
        "count": len(enriched),
        "recommendations": enriched,
    }
    _recommend_cache.set(cache_key, result)
    return result


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port, reload=False)
