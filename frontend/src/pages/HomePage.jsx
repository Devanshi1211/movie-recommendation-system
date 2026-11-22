import { useState, useEffect, useCallback } from 'react';
import { api } from '../utils/api';
import MovieCard from '../components/MovieCard';
import MovieDetailsPage from './MovieDetailsPage';
import './HomePage.css';

const PLACEHOLDER_BACKDROP =
  'https://images.unsplash.com/photo-1517604931442-7e0c8ed2963c?w=1280&auto=format&fit=crop&q=60';

export default function HomePage() {
  const [activeTab, setActiveTab] = useState('recommendations');
  const [selectedMovie, setSelectedMovie] = useState(null);

  // Movie Titles
  const [allTitles, setAllTitles] = useState([]);
  const [selectedTitle, setSelectedTitle] = useState('Avatar');
  const [recommendations, setRecommendations] = useState([]);
  const [recLoading, setRecLoading] = useState(false);
  const [recHistory, setRecHistory] = useState([]);
  const [hasRecommended, setHasRecommended] = useState(false);

  // Trending & Popular
  const [trending, setTrending] = useState([]);
  const [popular, setPopular] = useState([]);
  const [trendLoading, setTrendLoading] = useState(false);
  const [popLoading, setPopLoading] = useState(false);

  // Search
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState([]);
  const [searchLoading, setSearchLoading] = useState(false);

  // Hero
  const [heroDetails, setHeroDetails] = useState(null);

  // Load titles on mount
  useEffect(() => {
    api.titles().then(res => {
      setAllTitles(res.titles || []);
    }).catch(() => {});
  }, []);

  // Load hero once
  useEffect(() => {
    api.movieById(557, 'Spider-Man').then(setHeroDetails).catch(() => {});
  }, []);

  // Listen for "explore similar" event from details page
  useEffect(() => {
    const handler = (e) => {
      const title = e.detail?.title;
      if (title) {
        setActiveTab('recommendations');
        setSelectedTitle(title);
        triggerRecommend(title);
      }
    };
    window.addEventListener('cinemind:explore', handler);
    return () => window.removeEventListener('cinemind:explore', handler);
  }, []);

  const triggerRecommend = useCallback((title) => {
    if (!title) return;
    setRecLoading(true);
    setHasRecommended(true);
    api.recommend(title, 10)
      .then(res => setRecommendations(res.recommendations || []))
      .catch(() => setRecommendations([]))
      .finally(() => setRecLoading(false));
  }, []);

  const handleRecommend = () => {
    if (!selectedTitle) return;
    setRecHistory(h => {
      const updated = [...h, selectedTitle].slice(-10);
      return updated;
    });
    triggerRecommend(selectedTitle);
  };

  const handleBack = () => {
    if (recHistory.length > 0) {
      const prev = recHistory[recHistory.length - 1];
      setRecHistory(h => h.slice(0, -1));
      setSelectedTitle(prev);
      triggerRecommend(prev);
    }
  };

  // Trending tab: load on first open
  useEffect(() => {
    if (activeTab === 'trending' && trending.length === 0) {
      setTrendLoading(true);
      api.trending()
        .then(res => setTrending(res.results || []))
        .finally(() => setTrendLoading(false));
    }
  }, [activeTab]);

  // Popular tab: load on first open
  useEffect(() => {
    if (activeTab === 'popular' && popular.length === 0) {
      setPopLoading(true);
      api.popular()
        .then(res => setPopular(res.results || []))
        .finally(() => setPopLoading(false));
    }
  }, [activeTab]);

  // Search debounce
  useEffect(() => {
    if (!searchQuery.trim()) { setSearchResults([]); return; }
    const timer = setTimeout(() => {
      setSearchLoading(true);
      api.search(searchQuery.trim())
        .then(res => setSearchResults(res.results || []))
        .catch(() => setSearchResults([]))
        .finally(() => setSearchLoading(false));
    }, 450);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  if (selectedMovie) {
    return (
      <MovieDetailsPage
        movie={selectedMovie}
        onBack={() => setSelectedMovie(null)}
        onViewDetails={setSelectedMovie}
      />
    );
  }

  const tabs = [
    { id: 'recommendations', label: '🎯 Movie Recommendations' },
    { id: 'trending', label: '🔥 Trending This Week' },
    { id: 'popular', label: '⭐ All-Time Popular' },
    { id: 'search', label: '🔍 Search Movies' },
  ];

  return (
    <div className="home-page">
      {/* Navbar */}
      <nav className="navbar">
        <div className="brand">
          <span>🎬</span>
          <span>CINE<span className="brand-accent">MIND</span></span>
        </div>
        <div className="brand-tagline">Personalized Movie Recommendations</div>
      </nav>

      {/* Hero Banner */}
      <div
        className="hero-banner"
        style={{ backgroundImage: `url('${heroDetails?.backdrop_url || PLACEHOLDER_BACKDROP}')` }}
      >
        <div className="hero-overlay" />
        <div className="hero-content">
          <div className="hero-badge">🔥 FEATURED SHOWCASE</div>
          <h1 className="hero-title">Movie Recommendation System</h1>
          <p className="hero-subtitle">
            Discover Movies You'll Love. Select any film to receive personalized top
            recommendations with real-time posters, ratings, trailers, and cast details.
          </p>
          <div className="meta-row-hero">
            {heroDetails && (
              <>
                <span className="hero-meta-pill hero-meta-gold">★ {heroDetails.rating}/10</span>
                <span className="hero-meta-pill">📅 {heroDetails.year}</span>
                <span className="hero-meta-pill">⏱️ {heroDetails.runtime}</span>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="tabs-container">
        <div className="tabs-nav">
          {tabs.map(tab => (
            <button
              key={tab.id}
              className={`tab-btn ${activeTab === tab.id ? 'tab-btn-active' : ''}`}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* ───── RECOMMENDATIONS TAB ───── */}
        {activeTab === 'recommendations' && (
          <div className="tab-content">
            <SectionHeader
              title="Get Instant Movie Recommendations"
              desc="Select any film below to discover the Top 10 most relevant recommendations."
            />
            <div className="rec-controls">
              <select
                className="movie-select"
                value={selectedTitle}
                onChange={e => setSelectedTitle(e.target.value)}
              >
                {allTitles.length > 0
                  ? allTitles.map(t => <option key={t} value={t}>{t}</option>)
                  : <option value="Avatar">Avatar</option>
                }
              </select>
              <button className="btn-primary" onClick={handleRecommend} disabled={recLoading}>
                {recLoading ? '⏳ Finding…' : '✨ Recommend'}
              </button>
            </div>

            {recLoading && <LoadingGrid count={5} />}

            {!recLoading && hasRecommended && recommendations.length > 0 && (
              <>
                <div className="rec-title-row">
                  <SectionHeader
                    title={`Top 10 Recommendations for '${selectedTitle}'`}
                    desc="Ranked by relevance. Click View Details on any card."
                  />
                  {recHistory.length > 1 && (
                    <button className="btn-back-history" onClick={handleBack}>
                      ⬅️ Back to Previous
                    </button>
                  )}
                </div>
                <div className="movies-grid">
                  {recommendations.map((m, i) => (
                    <MovieCard
                      key={m.id || i}
                      movie={m}
                      matchScore={m.similarity_score}
                      onViewDetails={setSelectedMovie}
                    />
                  ))}
                </div>
              </>
            )}

            {!recLoading && !hasRecommended && (
              <div className="empty-state">
                <div className="empty-icon">🎬</div>
                <h3>Ready to Explore?</h3>
                <p>Select any film above and click <b>✨ Recommend</b> to view the top 10 personalized movie recommendations.</p>
              </div>
            )}
          </div>
        )}

        {/* ───── TRENDING TAB ───── */}
        {activeTab === 'trending' && (
          <div className="tab-content">
            <SectionHeader
              title="🔥 Trending Movies This Week"
              desc="The most watched and trending releases globally right now."
            />
            {trendLoading && <LoadingGrid count={4} />}
            {!trendLoading && trending.length > 0 && (
              <div className="movies-grid">
                {trending.map((m, i) => (
                  <MovieCard key={m.id || i} movie={m} onViewDetails={setSelectedMovie} />
                ))}
              </div>
            )}
          </div>
        )}

        {/* ───── POPULAR TAB ───── */}
        {activeTab === 'popular' && (
          <div className="tab-content">
            <SectionHeader
              title="⭐ Popular Movies & All-Time Hits"
              desc="Audience favorites with highest overall engagement."
            />
            {popLoading && <LoadingGrid count={4} />}
            {!popLoading && popular.length > 0 && (
              <div className="movies-grid">
                {popular.map((m, i) => (
                  <MovieCard key={m.id || i} movie={m} onViewDetails={setSelectedMovie} />
                ))}
              </div>
            )}
          </div>
        )}

        {/* ───── SEARCH TAB ───── */}
        {activeTab === 'search' && (
          <div className="tab-content">
            <SectionHeader
              title="Search Movies by Title"
              desc="Search through the library to explore any film or discover recommendations."
            />
            <input
              type="text"
              className="search-input"
              placeholder="e.g., Spider-Man, Inception, Batman, Avengers..."
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
            />
            {searchLoading && <LoadingGrid count={4} />}
            {!searchLoading && searchResults.length > 0 && (
              <>
                <p className="search-count">Found <b>{searchResults.length}</b> matching titles:</p>
                <div className="movies-grid">
                  {searchResults.map((m, i) => (
                    <MovieCard key={m.id || i} movie={m} onViewDetails={setSelectedMovie} />
                  ))}
                </div>
              </>
            )}
            {!searchLoading && searchQuery && searchResults.length === 0 && (
              <p className="no-results">No results for "{searchQuery}". Try "Spider-Man", "Inception", or "Avatar".</p>
            )}
          </div>
        )}
      </div>

      {/* Footer */}
      <footer className="footer">
        <p>🎬 <b>CineMind | Movie Recommendation System</b></p>
        <p>Machine Learning powered. Discover your next favorite film.</p>
      </footer>
    </div>
  );
}

function SectionHeader({ title, desc }) {
  return (
    <div className="section-header-home">
      <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
        <div className="section-accent-home" />
        <div>
          <div className="section-title-home">{title}</div>
          {desc && <div className="section-desc-home">{desc}</div>}
        </div>
      </div>
    </div>
  );
}

function LoadingGrid({ count = 5 }) {
  return (
    <div className="movies-grid">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="skeleton-card">
          <div className="skeleton-poster" />
          <div className="skeleton-info">
            <div className="skeleton-line" />
            <div className="skeleton-line short" />
          </div>
        </div>
      ))}
    </div>
  );
}
