import './MovieCard.css';

const PLACEHOLDER_POSTER =
  'https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=500&auto=format&fit=crop&q=60';

export default function MovieCard({ movie, onViewDetails, matchScore }) {
  const poster = movie.poster_url || PLACEHOLDER_POSTER;
  const year = movie.year || 'N/A';
  const rating = movie.rating ?? 'N/A';
  const title = movie.fallback_title || movie.title || 'Unknown';
  const genreStr = Array.isArray(movie.genres)
    ? movie.genres.slice(0, 2).join(', ')
    : (movie.genres || 'Feature Film');

  return (
    <div className="movie-card">
      <div className="card-poster-wrapper">
        <span className="badge badge-rating">★ {rating}</span>
        <span className="badge badge-year">{year}</span>
        {matchScore != null && (
          <span className="badge badge-match">{matchScore}% Match</span>
        )}
        <img
          className="card-poster-img"
          src={poster}
          alt={title}
          loading="lazy"
          onError={(e) => { e.target.src = PLACEHOLDER_POSTER; }}
        />
      </div>
      <div className="card-info">
        <div className="card-title" title={title}>{title}</div>
        <div className="card-genres">{genreStr}</div>
      </div>
      <button
        className="btn-view-details"
        onClick={() => onViewDetails(movie)}
      >
        🎬 View Details
      </button>
    </div>
  );
}
