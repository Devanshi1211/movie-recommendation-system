import { lazy, memo, Suspense, useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../utils/api';
import { PLACEHOLDER_BACKDROP } from '../utils/placeholders';
import MovieCard from '../components/MovieCard';
import DetailsSkeleton from '../components/DetailsSkeleton';
import './HomePage.css';

const MovieDetailsPage = lazy(() => import('./MovieDetailsPage'));

const MovieSelect = memo(function MovieSelect({ titles, value, onChange }) {
  return (
    <select
      className="movie-select"
      aria-label="Select a movie title for recommendations"
      value={value}
      onChange={(e) => onChange(e.target.value)}
    >
      {titles.length > 0 ? (
        titles.map((t) => (
          <option key={t} value={t}>
            {t}
          </option>
        ))
      ) : (
        <option value="Avatar">Avatar</option>
      )}
    </select>
  );
});

export default function HomePage() {
  const [activeTab, setActiveTab] = useState('recommendations');
  const [selectedMovie, setSelectedMovie] = useState(null);

  // Server wake-up / connectivity state (helpful for Render free-tier cold starts)
  const [serverWaking, setServerWaking] = useState(false);
  const [backendError, setBackendError] = useState(null);

  // Movie Titles & Recommendations
  const [allTitles, setAllTitles] = useState([]);
  const [selectedTitle, setSelectedTitle] = useState('Avatar');
  const [activeRecTitle, setActiveRecTitle] = useState('Avatar');
  const [recommendations, setRecommendations] = useState([]);
  const [recLoading, setRecLoading] = useState(false);
  const [recError, setRecError] = useState(null);
  const [recHistory, setRecHistory] = useState([]);
  const [hasRecommended, setHasRecommended] = useState(false);

  // Trending & Popular (with pagination)
  const [trending, setTrending] = useState([]);
  const [trendPage, setTrendPage] = useState(1);
  const [trendHasMore, setTrendHasMore] = useState(false);
  const [trendLoading, setTrendLoading] = useState(false);
  const [trendLoadingMore, setTrendLoadingMore] = useState(false);
  const [trendError, setTrendError] = useState(null);

  const [popular, setPopular] = useState([]);
  const [popPage, setPopPage] = useState(1);
  const [popHasMore, setPopHasMore] = useState(false);
  const [popLoading, setPopLoading] = useState(false);
  const [popLoadingMore, setPopLoadingMore] = useState(false);
  const [popError, setPopError] = useState(null);

  // Search (with AbortController & pagination)
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState([]);
  const [searchPage, setSearchPage] = useState(1);
  const [searchTotal, setSearchTotal] = useState(0);
  const [searchHasMore, setSearchHasMore] = useState(false);
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchLoadingMore, setSearchLoadingMore] = useState(false);
  const [searchError, setSearchError] = useState(null);

  // Hero
  const [heroDetails, setHeroDetails] = useState(null);

  const bootstrapBackend = useCallback(() => {
    setBackendError(null);
    let settled = false;
    const wakeTimer = setTimeout(() => {
      if (!settled) setServerWaking(true);
    }, 2200);

    Promise.allSettled([
      api.titles().then((res) => {
        if (Array.isArray(res?.titles) && res.titles.length > 0) {
          setAllTitles(res.titles);
        }
      }),
      api.movieById(557, 'Spider-Man').then((det) => {
        if (det) setHeroDetails(det);
      }),
    ]).then((results) => {
      settled = true;
      clearTimeout(wakeTimer);
      setServerWaking(false);
      const bothFailed = results.every((r) => r.status === 'rejected');
      if (bothFailed) {
        setBackendError('Unable to reach the ML backend right now. Please retry in a moment.');
      }
    });

    return () => clearTimeout(wakeTimer);
  }, []);

  useEffect(() => {
    return bootstrapBackend();
  }, [bootstrapBackend]);

  const triggerRecommend = useCallback((title) => {
    if (!title || recLoadingRef.current) return;
    setRecLoading(true);
    setRecError(null);
    setHasRecommended(true);
    setActiveRecTitle(title);

    api
      .recommend(title, 10)
      .then((res) => {
        setRecommendations(res.recommendations || []);
        if (res.movie_title) setActiveRecTitle(res.movie_title);
      })
      .catch(() => {
        setRecommendations([]);
        setRecError('Failed to fetch recommendations. The server may still be waking up—please try again.');
      })
      .finally(() => setRecLoading(false));
  }, []);

  const recLoadingRef = useRef(false);
  recLoadingRef.current = recLoading;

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
  }, [triggerRecommend]);

  const handleRecommend = () => {
    if (!selectedTitle || recLoading) return;
    if (hasRecommended && activeRecTitle && activeRecTitle !== selectedTitle) {
      setRecHistory((h) => [...h, activeRecTitle].slice(-10));
    }
    triggerRecommend(selectedTitle);
  };

  const handleBack = () => {
    if (recHistory.length > 0 && !recLoading) {
      const prev = recHistory[recHistory.length - 1];
      setRecHistory((h) => h.slice(0, -1));
      setSelectedTitle(prev);
      triggerRecommend(prev);
    }
  };

  const loadTrendingPage = useCallback((pageToLoad, append = false) => {
    if (append) setTrendLoadingMore(true);
    else setTrendLoading(true);
    setTrendError(null);

    api
      .trending(pageToLoad, 8)
      .then((res) => {
        const items = res.results || [];
        setTrending((prev) => (append ? [...prev, ...items] : items));
        setTrendPage(pageToLoad);
        setTrendHasMore(Boolean(res.has_more));
      })
      .catch(() => {
        setTrendError('Could not load trending movies. Please try again.');
      })
      .finally(() => {
        setTrendLoading(false);
        setTrendLoadingMore(false);
      });
  }, []);

  const loadPopularPage = useCallback((pageToLoad, append = false) => {
    if (append) setPopLoadingMore(true);
    else setPopLoading(true);
    setPopError(null);

    api
      .popular(pageToLoad, 8)
      .then((res) => {
        const items = res.results || [];
        setPopular((prev) => (append ? [...prev, ...items] : items));
        setPopPage(pageToLoad);
        setPopHasMore(Boolean(res.has_more));
      })
      .catch(() => {
        setPopError('Could not load popular movies. Please try again.');
      })
      .finally(() => {
        setPopLoading(false);
        setPopLoadingMore(false);
      });
  }, []);

  // Trending tab: load on first open
  useEffect(() => {
    if (activeTab === 'trending' && trending.length === 0 && !trendLoading && !trendError) {
      loadTrendingPage(1, false);
    }
  }, [activeTab, trending.length, trendLoading, trendError, loadTrendingPage]);

  // Popular tab: load on first open
  useEffect(() => {
    if (activeTab === 'popular' && popular.length === 0 && !popLoading && !popError) {
      loadPopularPage(1, false);
    }
  }, [activeTab, popular.length, popLoading, popError, loadPopularPage]);

  // Search debounce with AbortController
  useEffect(() => {
    const trimmed = searchQuery.trim();
    if (!trimmed) {
      setSearchResults([]);
      setSearchTotal(0);
      setSearchHasMore(false);
      setSearchError(null);
      setSearchLoading(false);
      return;
    }

    const controller = new AbortController();
    const timer = setTimeout(() => {
      setSearchLoading(true);
      setSearchError(null);
      api
        .search(trimmed, 1, 8, controller.signal)
        .then((res) => {
          if (controller.signal.aborted) return;
          setSearchResults(res.results || []);
          setSearchTotal(res.total ?? (res.results?.length || 0));
          setSearchPage(1);
          setSearchHasMore(Boolean(res.has_more));
        })
        .catch((err) => {
          if (controller.signal.aborted || err?.name === 'AbortError') return;
          setSearchResults([]);
          setSearchError('Search request failed. Please try again.');
        })
        .finally(() => {
          if (!controller.signal.aborted) setSearchLoading(false);
        });
    }, 350);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [searchQuery]);

  const loadMoreSearch = () => {
    const trimmed = searchQuery.trim();
    if (!trimmed || searchLoadingMore || !searchHasMore) return;
    const nextPage = searchPage + 1;
    setSearchLoadingMore(true);
    api
      .search(trimmed, nextPage, 8)
      .then((res) => {
        setSearchResults((prev) => [...prev, ...(res.results || [])]);
        setSearchPage(nextPage);
        setSearchHasMore(Boolean(res.has_more));
      })
      .catch(() => setSearchError('Could not load additional results.'))
      .finally(() => setSearchLoadingMore(false));
  };

  if (selectedMovie) {
    return (
      <Suspense fallback={<DetailsSkeleton onBack={() => setSelectedMovie(null)} />}>
        <MovieDetailsPage
          movie={selectedMovie}
          onBack={() => setSelectedMovie(null)}
          onViewDetails={setSelectedMovie}
        />
      </Suspense>
    );
  }

  const tabs = [
    { id: 'recommendations', label: '🎯 Movie Recommendations' },
    { id: 'trending', label: '🔥 Trending This Week' },
    { id: 'popular', label: '⭐ All-Time Popular' },
    { id: 'search', label: '🔍 Search Movies' },
  ];

  const isMobile = typeof window !== 'undefined' && window.innerWidth <= 768;
  const heroBackdrop =
    (isMobile ? heroDetails?.backdrop_mobile_url : null) ||
    heroDetails?.backdrop_url ||
    PLACEHOLDER_BACKDROP;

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

      {/* Cold-start / connectivity status banner */}
      {serverWaking && (
        <div className="status-banner" role="status">
          ⏳ Waking up CineMind ML server (Render free-tier cold start can take 20–40s on first visit)…
        </div>
      )}
      {backendError && (
        <div className="status-banner status-banner-error" role="alert">
          <span>{backendError}</span>
          <button type="button" className="btn-retry-inline" onClick={bootstrapBackend}>
            Retry
          </button>
        </div>
      )}

      {/* Hero Banner */}
      <div
        className="hero-banner"
        style={{ backgroundImage: `url('${heroBackdrop}')` }}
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
        <div className="tabs-nav" role="tablist" aria-label="Movie discovery sections">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={activeTab === tab.id}
              className={`tab-btn ${activeTab === tab.id ? 'tab-btn-active' : ''}`}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* ───── RECOMMENDATIONS TAB ───── */}
        {activeTab === 'recommendations' && (
          <div className="tab-content" role="tabpanel">
            <SectionHeader
              title="Get Instant Movie Recommendations"
              desc="Select any film below to discover the Top 10 most relevant recommendations."
            />
            <div className="rec-controls">
              <MovieSelect
                titles={allTitles}
                value={selectedTitle}
                onChange={setSelectedTitle}
              />
              <button
                type="button"
                className="btn-primary"
                onClick={handleRecommend}
                disabled={recLoading}
              >
                {recLoading ? '⏳ Finding…' : '✨ Recommend'}
              </button>
            </div>

            {recLoading && <LoadingGrid count={5} />}

            {!recLoading && recError && (
              <div className="error-state" role="alert">
                <p>{recError}</p>
                <button type="button" className="btn-back-history" onClick={() => triggerRecommend(selectedTitle)}>
                  🔄 Try Again
                </button>
              </div>
            )}

            {!recLoading && !recError && hasRecommended && recommendations.length > 0 && (
              <>
                <div className="rec-title-row">
                  <SectionHeader
                    title={`Top ${recommendations.length} Recommendations for '${activeRecTitle}'`}
                    desc="Ranked by relevance. Click View Details on any card."
                  />
                  {recHistory.length > 0 && (
                    <button type="button" className="btn-back-history" onClick={handleBack}>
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
                      priority={i < 5}
                      onViewDetails={setSelectedMovie}
                    />
                  ))}
                </div>
              </>
            )}

            {!recLoading && !recError && hasRecommended && recommendations.length === 0 && (
              <p className="no-results">No recommendations found for "{activeRecTitle}". Try another title.</p>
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
          <div className="tab-content" role="tabpanel">
            <SectionHeader
              title="🔥 Trending Movies This Week"
              desc="The most watched and trending releases globally right now."
            />
            {trendLoading && <LoadingGrid count={4} />}
            {!trendLoading && trendError && (
              <div className="error-state" role="alert">
                <p>{trendError}</p>
                <button type="button" className="btn-back-history" onClick={() => loadTrendingPage(1, false)}>
                  🔄 Retry
                </button>
              </div>
            )}
            {!trendLoading && !trendError && trending.length > 0 && (
              <>
                <div className="movies-grid">
                  {trending.map((m, i) => (
                    <MovieCard
                      key={`${m.id}-${i}`}
                      movie={m}
                      priority={i < 4}
                      onViewDetails={setSelectedMovie}
                    />
                  ))}
                </div>
                {trendHasMore && (
                  <div className="load-more-row">
                    <button
                      type="button"
                      className="btn-back-history"
                      disabled={trendLoadingMore}
                      onClick={() => loadTrendingPage(trendPage + 1, true)}
                    >
                      {trendLoadingMore ? '⏳ Loading more…' : 'Load More Trending'}
                    </button>
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {/* ───── POPULAR TAB ───── */}
        {activeTab === 'popular' && (
          <div className="tab-content" role="tabpanel">
            <SectionHeader
              title="⭐ Popular Movies & All-Time Hits"
              desc="Audience favorites with highest overall engagement."
            />
            {popLoading && <LoadingGrid count={4} />}
            {!popLoading && popError && (
              <div className="error-state" role="alert">
                <p>{popError}</p>
                <button type="button" className="btn-back-history" onClick={() => loadPopularPage(1, false)}>
                  🔄 Retry
                </button>
              </div>
            )}
            {!popLoading && !popError && popular.length > 0 && (
              <>
                <div className="movies-grid">
                  {popular.map((m, i) => (
                    <MovieCard
                      key={`${m.id}-${i}`}
                      movie={m}
                      priority={i < 4}
                      onViewDetails={setSelectedMovie}
                    />
                  ))}
                </div>
                {popHasMore && (
                  <div className="load-more-row">
                    <button
                      type="button"
                      className="btn-back-history"
                      disabled={popLoadingMore}
                      onClick={() => loadPopularPage(popPage + 1, true)}
                    >
                      {popLoadingMore ? '⏳ Loading more…' : 'Load More Popular'}
                    </button>
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {/* ───── SEARCH TAB ───── */}
        {activeTab === 'search' && (
          <div className="tab-content" role="tabpanel">
            <SectionHeader
              title="Search Movies by Title"
              desc="Search through the library to explore any film or discover recommendations."
            />
            <input
              type="search"
              className="search-input"
              aria-label="Search movies by title"
              placeholder="e.g., Spider-Man, Inception, Batman, Avengers..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
            {searchLoading && <LoadingGrid count={4} />}
            {!searchLoading && searchError && (
              <div className="error-state" role="alert">
                <p>{searchError}</p>
              </div>
            )}
            {!searchLoading && !searchError && searchResults.length > 0 && (
              <>
                <p className="search-count">
                  Showing <b>{searchResults.length}</b> of <b>{searchTotal}</b> matching titles:
                </p>
                <div className="movies-grid">
                  {searchResults.map((m, i) => (
                    <MovieCard
                      key={`${m.id}-${i}`}
                      movie={m}
                      priority={i < 4}
                      onViewDetails={setSelectedMovie}
                    />
                  ))}
                </div>
                {searchHasMore && (
                  <div className="load-more-row">
                    <button
                      type="button"
                      className="btn-back-history"
                      disabled={searchLoadingMore}
                      onClick={loadMoreSearch}
                    >
                      {searchLoadingMore ? '⏳ Loading more…' : 'Load More Results'}
                    </button>
                  </div>
                )}
              </>
            )}
            {!searchLoading && !searchError && searchQuery.trim() && searchResults.length === 0 && (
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
