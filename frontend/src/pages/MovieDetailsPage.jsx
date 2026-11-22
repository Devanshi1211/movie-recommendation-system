import { useEffect, useState } from 'react';
import { api } from '../utils/api';
import MovieCard from '../components/MovieCard';
import './MovieDetailsPage.css';

const PLACEHOLDER_BACKDROP =
  'https://images.unsplash.com/photo-1517604931442-7e0c8ed2963c?w=1280&auto=format&fit=crop&q=60';
const PLACEHOLDER_POSTER =
  'https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=500&auto=format&fit=crop&q=60';
const PLACEHOLDER_AVATAR =
  'https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=200&auto=format&fit=crop&q=60';

export default function MovieDetailsPage({ movie: initialMovie, onBack, onViewDetails }) {
  const [details, setDetails] = useState(null);
  const [similar, setSimilar] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    setDetails(null);
    setSimilar([]);

    const id = initialMovie.id;
    const title = initialMovie.fallback_title || initialMovie.title;

    Promise.all([
      api.movieById(id, title),
      api.similar(id, title),
    ])
      .then(([det, simRes]) => {
        setDetails(det);
        setSimilar(simRes.similar || []);
      })
      .catch(() => setDetails(initialMovie))
      .finally(() => setLoading(false));
  }, [initialMovie.id]);

  if (loading) return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '60vh' }}>
      <div style={{ textAlign: 'center', color: '#8E8E9F' }}>
        <div style={{ fontSize: '3rem', marginBottom: '12px' }}>🎬</div>
        <p>Loading movie details…</p>
      </div>
    </div>
  );

  const d = details || initialMovie;
  const backdrop = d.backdrop_url || PLACEHOLDER_BACKDROP;
  const poster = d.poster_url || PLACEHOLDER_POSTER;
  const genres = Array.isArray(d.genres) ? d.genres : [];
  const cast = Array.isArray(d.cast) ? d.cast : [];
  const voteCount = typeof d.vote_count === 'number' ? d.vote_count.toLocaleString() : '0';

  return (
    <div className="details-page">
      {/* Back Button */}
      <button className="back-btn" onClick={onBack}>
        ⬅️ Back to Recommendations
      </button>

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
            {genres.map(g => (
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
                alt={d.title}
                onError={e => { e.target.src = PLACEHOLDER_POSTER; }}
              />
            </div>
            {d.trailer_key && (
              <a
                href={`https://www.youtube.com/watch?v=${d.trailer_key}`}
                target="_blank"
                rel="noreferrer"
                className="trailer-btn"
              >
                ▶️ Watch Official Trailer
              </a>
            )}
            <button
              className="explore-btn"
              onClick={() => {
                onBack();
                // signal parent to trigger recommendations for this title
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
                <div key={i} className="cast-card">
                  <div className="cast-photo-wrapper">
                    <img
                      className="cast-photo"
                      src={actor.photo || PLACEHOLDER_AVATAR}
                      alt={actor.name}
                      loading="lazy"
                      onError={e => { e.target.src = PLACEHOLDER_AVATAR; }}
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
        {d.trailer_key && (
          <>
            <div className="section-header">
              <div className="section-accent" />
              <span className="section-title-text">🎬 Official Trailer</span>
            </div>
            <div className="trailer-iframe-wrapper">
              <iframe
                src={`https://www.youtube.com/embed/${d.trailer_key}`}
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                allowFullScreen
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
          <button className="back-btn" onClick={onBack}>
            ⬅️ Back to Recommendations
          </button>
        </div>
      </div>
    </div>
  );
}
