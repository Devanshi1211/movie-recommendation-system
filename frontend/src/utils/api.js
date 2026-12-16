// API utility – reads backend URL from env var (set in Render / Vercel dashboard)
const BASE_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '');

const TITLES_STORAGE_KEY = 'cinemind_titles_v1';
const TITLES_TTL_MS = 24 * 60 * 60 * 1000;

// In-memory TTL cache & in-flight deduplication
const _memoryCache = new Map();
const _inflight = new Map();

function getCached(key) {
  const entry = _memoryCache.get(key);
  if (!entry) return null;
  if (Date.now() > entry.expiresAt) {
    _memoryCache.delete(key);
    return null;
  }
  return entry.data;
}

function setCached(key, data, ttlMs) {
  if (_memoryCache.size > 250) {
    const firstKey = _memoryCache.keys().next().value;
    if (firstKey) _memoryCache.delete(firstKey);
  }
  _memoryCache.set(key, { data, expiresAt: Date.now() + ttlMs });
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function fetchWithTimeout(url, options = {}, timeoutMs = 20000) {
  const controller = new AbortController();
  const externalSignal = options.signal;

  const onExternalAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort();
    } else {
      externalSignal.addEventListener('abort', onExternalAbort, { once: true });
    }
  }

  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const { signal: _ignored, ...rest } = options;
    return await fetch(url, { ...rest, signal: controller.signal });
  } finally {
    clearTimeout(timer);
    if (externalSignal) {
      externalSignal.removeEventListener('abort', onExternalAbort);
    }
  }
}

async function apiFetch(path, options = {}, config = {}) {
  const {
    timeoutMs = 25000,
    retries = 1,
    cacheTtlMs = 0,
    cacheKey = null,
    dedupe = true,
  } = config;

  const method = (options.method || 'GET').toUpperCase();
  const effectiveKey = cacheKey || `${method}:${path}`;

  if (cacheTtlMs > 0) {
    const cached = getCached(effectiveKey);
    if (cached !== null) return cached;
  }

  if (dedupe && !options.signal && _inflight.has(effectiveKey)) {
    return _inflight.get(effectiveKey);
  }

  const url = `${BASE_URL}${path}`;

  const exec = (async () => {
    let lastError;
    for (let attempt = 0; attempt <= retries; attempt++) {
      try {
        const res = await fetchWithTimeout(url, options, timeoutMs);
        if (!res.ok) {
          const isTransient = res.status >= 502 && res.status <= 504;
          if (isTransient && attempt < retries) {
            await sleep(700 * (attempt + 1));
            continue;
          }
          throw new Error(`API error ${res.status}: ${path}`);
        }
        const data = await res.json();
        if (cacheTtlMs > 0) setCached(effectiveKey, data, cacheTtlMs);
        return data;
      } catch (err) {
        if (err?.name === 'AbortError' && options.signal?.aborted) {
          throw err;
        }
        lastError = err;
        if (attempt < retries) {
          await sleep(700 * (attempt + 1));
          continue;
        }
      }
    }
    throw lastError;
  })();

  if (dedupe && !options.signal) {
    _inflight.set(effectiveKey, exec);
    exec.finally(() => _inflight.delete(effectiveKey)).catch(() => {});
  }

  return exec;
}

export const api = {
  baseUrl: BASE_URL,

  health: () =>
    apiFetch('/api/health', {}, { timeoutMs: 65000, retries: 1, dedupe: true }),

  titles: async () => {
    try {
      const raw = localStorage.getItem(TITLES_STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed?.expiresAt > Date.now() && Array.isArray(parsed.titles) && parsed.titles.length > 0) {
          return { count: parsed.titles.length, titles: parsed.titles };
        }
      }
    } catch {
      // Ignore storage errors
    }

    const res = await apiFetch(
      '/api/movies/titles',
      {},
      { timeoutMs: 65000, retries: 1, cacheTtlMs: TITLES_TTL_MS }
    );

    try {
      if (Array.isArray(res?.titles) && res.titles.length > 0) {
        localStorage.setItem(
          TITLES_STORAGE_KEY,
          JSON.stringify({ titles: res.titles, expiresAt: Date.now() + TITLES_TTL_MS })
        );
      }
    } catch {
      // Ignore quota errors
    }
    return res;
  },

  search: (q, page = 1, limit = 8, signal) =>
    apiFetch(
      `/api/movies/search?q=${encodeURIComponent(q)}&page=${page}&limit=${limit}`,
      { signal },
      { timeoutMs: 20000, retries: 1, cacheTtlMs: 5 * 60 * 1000, dedupe: !signal }
    ),

  trending: (page = 1, limit = 8) =>
    apiFetch(
      `/api/movies/trending?page=${page}&limit=${limit}`,
      {},
      { timeoutMs: 25000, retries: 1, cacheTtlMs: 15 * 60 * 1000 }
    ),

  popular: (page = 1, limit = 8) =>
    apiFetch(
      `/api/movies/popular?page=${page}&limit=${limit}`,
      {},
      { timeoutMs: 25000, retries: 1, cacheTtlMs: 15 * 60 * 1000 }
    ),

  movieById: (id, title, signal) => {
    const qs = title ? `?title=${encodeURIComponent(title)}` : '';
    return apiFetch(
      `/api/movies/${id}${qs}`,
      { signal },
      { timeoutMs: 30000, retries: 1, cacheTtlMs: 30 * 60 * 1000, dedupe: !signal }
    );
  },

  similar: (id, title, signal) => {
    const qs = title ? `?title=${encodeURIComponent(title)}` : '';
    return apiFetch(
      `/api/movies/${id}/similar${qs}`,
      { signal },
      { timeoutMs: 30000, retries: 1, cacheTtlMs: 30 * 60 * 1000, dedupe: !signal }
    );
  },

  recommend: (movieTitle, topN = 10) => {
    const clean = String(movieTitle || '').trim();
    return apiFetch(
      '/api/recommend',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ movie_title: clean, top_n: topN }),
      },
      {
        timeoutMs: 45000,
        retries: 1,
        cacheTtlMs: 30 * 60 * 1000,
        cacheKey: `POST:/api/recommend:${clean.toLowerCase()}:${topN}`,
      }
    );
  },
};
