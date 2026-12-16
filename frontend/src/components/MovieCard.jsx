import { memo, useEffect, useState } from 'react';
import { PLACEHOLDER_POSTER, applyImageFallback } from '../utils/placeholders';
import './MovieCard.css';

function MovieCard({ movie, onViewDetails, matchScore, priority = false }) {
  const poster = movie.poster_url || PLACEHOLDER_POSTER;
  const year = movie.year || 'N/A';
  const rating = movie.rating ?? 'N/A';
  const title = movie.fallback_title || movie.title || 'Unknown';
  const genreStr = Array.isArray(movie.genres)
    ? movie.genres.slice(0, 2).join(', ')
    : (movie.genres || 'Feature Film');

  const [imgLoaded, setImgLoaded] = useState(poster.startsWith('data:'));

  useEffect(() => {
    setImgLoaded(poster.startsWith('data:'));
  }, [poster]);

  return (
    <div className="movie-card">
      <div className="card-poster-wrapper">
        {!imgLoaded && <div className="poster-shimmer" aria-hidden="true" />}
        <span className="badge badge-rating">★ {rating}</span>
        <span className="badge badge-year">{year}</span>
        {matchScore != null && (
          <span className="badge badge-match">{matchScore}% Match</span>
        )}
        <img
          className={`card-poster-img ${imgLoaded ? 'is-loaded' : 'is-loading'}`}
          src={poster}
          alt={`${title} movie poster`}
          width={342}
          height={513}
          loading={priority ? 'eager' : 'lazy'}
          decoding="async"
          fetchPriority={priority ? 'high' : 'auto'}
          onLoad={() => setImgLoaded(true)}
          onError={(e) => {
            applyImageFallback(e, PLACEHOLDER_POSTER);
            setImgLoaded(true);
          }}
        />
      </div>
      <div className="card-info">
        <div className="card-title" title={title}>{title}</div>
        <div className="card-genres">{genreStr}</div>
      </div>
      <button
        type="button"
        className="btn-view-details"
        aria-label={`View details for ${title}`}
        onClick={() => onViewDetails(movie)}
      >
        🎬 View Details
      </button>
    </div>
  );
}

export default memo(MovieCard);
