// API utility – reads backend URL from env var (set in Vercel dashboard)
const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

async function apiFetch(path, options = {}) {
  const url = `${BASE_URL}${path}`;
  const res = await fetch(url, { ...options });
  if (!res.ok) throw new Error(`API error ${res.status}: ${path}`);
  return res.json();
}

export const api = {
  health: () => apiFetch('/api/health'),

  titles: () => apiFetch('/api/movies/titles'),

  search: (q) => apiFetch(`/api/movies/search?q=${encodeURIComponent(q)}`),

  trending: () => apiFetch('/api/movies/trending'),

  popular: () => apiFetch('/api/movies/popular'),

  movieById: (id, title) => {
    const qs = title ? `?title=${encodeURIComponent(title)}` : '';
    return apiFetch(`/api/movies/${id}${qs}`);
  },

  similar: (id, title) => {
    const qs = title ? `?title=${encodeURIComponent(title)}` : '';
    return apiFetch(`/api/movies/${id}/similar${qs}`);
  },

  recommend: (movieTitle, topN = 10) =>
    apiFetch('/api/recommend', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ movie_title: movieTitle, top_n: topN }),
    }),
};
