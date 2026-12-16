import './DetailsSkeleton.css';

export default function DetailsSkeleton({ onBack }) {
  return (
    <div className="details-page" aria-busy="true" aria-label="Loading movie details">
      {onBack && (
        <button type="button" className="back-btn" onClick={onBack}>
          ⬅️ Back to Recommendations
        </button>
      )}
      <div className="details-hero details-hero-skeleton">
        <div className="details-hero-overlay" />
        <div className="details-hero-content" style={{ width: '100%' }}>
          <div className="skeleton-pill" />
          <div className="skeleton-title-lg" />
          <div className="skeleton-subtitle" />
        </div>
      </div>
      <div className="details-body">
        <div className="poster-info-grid">
          <div className="skeleton-poster-lg" />
          <div>
            <div className="skeleton-line-md" />
            <div className="skeleton-line-md" />
            <div className="skeleton-line-md short" />
          </div>
        </div>
      </div>
    </div>
  );
}
