import { useEffect, useState } from 'react';
import { api } from '../utils/api';
import {
  PLACEHOLDER_AVATAR,
  PLACEHOLDER_BACKDROP,
  PLACEHOLDER_POSTER,
  applyImageFallback,
} from '../utils/placeholders';
import MovieCard from '../components/MovieCard';
import DetailsSkeleton from '../components/DetailsSkeleton';
import './MovieDetailsPage.css';

const VALID_TRAILER_RE = /^[A-Za-z0-9_-]{6,20}$/;

export default function MovieDetailsPage({ movie: initialMovie, onBack, onViewDetails }) {
  const [details, setDetails] = useState(null);
  const [similar, setSimilar] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const movieId = initialMovie?.id;
  const movieTitle = initialMovie?.fallback_title || initialMovie?.title;

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setDetails(null);
    setSimilar([]);

    Promise.all([
      api.movieById(movieId, movieTitle, controller.signal),
      api.similar(movieId, movieTitle, controller.signal).catch(() => ({ similar: [] })),
    ])
      .then(([det, simRes]) => {
        if (controller.signal.aborted) return;
        setDetails(det);
        setSimilar(simRes?.similar || []);
      })
      .catch((err) => {
        if (controller.signal.aborted || err?.name === 'AbortError') return;
        setDetails(initialMovie);
        setError('Could not load full TMDB details right now. Showing available movie information.');
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [movieId, movieTitle]);

  if (loading) return <DetailsSkeleton onBack={onBack} />;

  const d = details || initialMovie;
  const isMobile = typeof window !== 'undefined' && window.innerWidth <= 768;
  const backdrop = (isMobile ? d.backdrop_mobile_url : null) || d.backdrop_url || PLACEHOLDER_BACKDROP;
  const poster = d.poster_url || PLACEHOLDER_POSTER;
  const genres = Array.isArray(d.genres) ? d.genres : [];
  const cast = Array.isArray(d.cast) ? d.cast : [];
  const voteCount = typeof d.vote_count === 'number' ? d.vote_count.toLocaleString() : '0';
  const safeTrailerKey =
    typeof d.trailer_key === 'string' && VALID_TRAILER_RE.test(d.trailer_key)
      ? d.trailer_key
      : null;

  return (
    <div className="details-page">
      {/* Back Button */}
      <button type="button" className="back-btn" onClick={onBack}>
        ⬅️ Back to Recommendations
      </button>

      {error && (
        <div className="details-notice" role="status">
          {error}
        </div>
      )}

      {/* Hero */}
      <div className="details-hero" style={{ backgroundImage: `url('${backdrop}')` }}>
        <div className="details-hero-overlay" />
        <div className="details-hero-content">
          <div className="tmdb-badge">TMDB CERTIFIED</div>
          <h1 className="details-title">{d.title}</h1>
          {d.tagline && (
            <p className="details-tagline">"{d.tagline}"</p>
          )}
          <div className="genre-badges">
            {genres.map((g) => (
              <span key={g} className="genre-badge">{g}</span>
            ))}
          </div>
          <div className="meta-row">
            <span className="meta-pill meta-pill-gold">★ {d.rating}/10 ({voteCount} votes)</span>
            <span className="meta-pill">📅 {d.year}</span>
            <span className="meta-pill">⏱️ {d.runtime}</span>
            <span className="meta-pill">🌐 {d.language}</span>
            <span className="meta-pill">🏷️ {d.status}</span>
          </div>
        </div>
      </div>

      {/* Body */}
      <div className="details-body">
        <div className="poster-info-grid">
          {/* Left: Poster + Actions */}
          <div>
            <div className="poster-frame">
              <img
                src={poster}
                alt={`${d.title} poster`}
                width={500}
                height={750}
                decoding="async"
                onError={(e) => applyImageFallback(e, PLACEHOLDER_POSTER)}
              />
            </div>
            {safeTrailerKey && (
              <a
                href={`https://www.youtube.com/watch?v=${safeTrailerKey}`}
                target="_blank"
                rel="noopener noreferrer"
                className="trailer-btn"
              >
                ▶️ Watch Official Trailer
              </a>
            )}
            <button
              type="button"
              className="explore-btn"
              onClick={() => {
                onBack();
                window.dispatchEvent(new CustomEvent('cinemind:explore', { detail: { title: d.title } }));
              }}
            >
              🎯 Find Similar Movies
            </button>
          </div>

          {/* Right: Overview + Specs */}
          <div>
            <div className="section-header" style={{ marginTop: 0 }}>
              <div className="section-accent" />
              <span className="section-title-text">Storyline & Synopsis</span>
            </div>
            <p className="overview-text">{d.overview}</p>

            <div className="section-header">
              <div className="section-accent" />
              <span className="section-title-text">Movie Specifications</span>
            </div>
            <div className="specs-grid">
              <div className="spec-card">
                <div className="spec-label">Director</div>
                <div className="spec-val spec-val-accent">{d.director}</div>
              </div>
              <div className="spec-card">
                <div className="spec-label">Original Title</div>
                <div className="spec-val">{d.original_title || d.title}</div>
              </div>
              <div className="spec-card">
                <div className="spec-label">Release Date</div>
                <div className="spec-val">{d.release_date}</div>
              </div>
              <div className="spec-card">
                <div className="spec-label">Status</div>
                <div className="spec-val">{d.status}</div>
              </div>
              <div className="spec-card">
                <div className="spec-label">Language</div>
                <div className="spec-val">{d.language}</div>
              </div>
              <div className="spec-card">
                <div className="spec-label">Production Companies</div>
                <div className="spec-val">{d.production_companies || 'Independent'}</div>
              </div>
            </div>
          </div>
        </div>

        {/* Cast */}
        {cast.length > 0 && (
          <>
            <div className="section-header">
              <div className="section-accent" />
              <span className="section-title-text">🎭 Top Cast & Characters</span>
            </div>
            <div className="cast-grid">
              {cast.map((actor, i) => (
                <div key={`${actor.name}-${i}`} className="cast-card">
                  <div className="cast-photo-wrapper">
                    <img
                      className="cast-photo"
                      src={actor.photo || PLACEHOLDER_AVATAR}
                      alt={actor.name}
                      loading="lazy"
                      decoding="async"
                      onError={(e) => applyImageFallback(e, PLACEHOLDER_AVATAR)}
                    />
                  </div>
                  <div className="cast-name">{actor.name}</div>
                  <div className="cast-char">{actor.character}</div>
                </div>
              ))}
            </div>
          </>
        )}

        {/* Trailer Embed */}
        {safeTrailerKey && (
          <>
            <div className="section-header">
              <div className="section-accent" />
              <span className="section-title-text">🎬 Official Trailer</span>
            </div>
            <div className="trailer-iframe-wrapper">
              <iframe
                src={`https://www.youtube.com/embed/${safeTrailerKey}`}
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                allowFullScreen
                loading="lazy"
                title="Official Trailer"
              />
            </div>
          </>
        )}

        {/* Similar Movies */}
        {similar.length > 0 && (
          <>
            <div className="section-header">
              <div className="section-accent" />
              <span className="section-title-text">🎯 More Movies Similar to '{d.title}'</span>
            </div>
            <p style={{ color: 'var(--text-muted)', fontSize: '0.86rem', marginBottom: '14px' }}>
              Recommended by our ML model based on plot, genres, and themes.
            </p>
            <div className="similar-grid">
              {similar.map((m, i) => (
                <MovieCard
                  key={m.id || i}
                  movie={m}
                  matchScore={m.similarity_score}
                  onViewDetails={onViewDetails}
                />
              ))}
            </div>
          </>
        )}

        {/* Bottom Back Button */}
        <div style={{ marginTop: '40px' }}>
          <button type="button" className="back-btn" onClick={onBack}>
            ⬅️ Back to Recommendations
          </button>
        </div>
      </div>
    </div>
  );
}
