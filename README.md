# 🎬 CineMind – Machine Learning Movie Recommendation System

> A production-grade **ML-powered movie discovery and recommendation platform** built with Python, FastAPI, React, TMDB API, and deployed on Render + Vercel.

[![Backend](https://img.shields.io/badge/Backend-FastAPI-009688?style=flat&logo=fastapi)](https://fastapi.tiangolo.com/)
[![Frontend](https://img.shields.io/badge/Frontend-React-61DAFB?style=flat&logo=react)](https://reactjs.org/)
[![ML](https://img.shields.io/badge/ML-TF--IDF%20%2B%20Cosine%20Similarity-orange?style=flat)](https://scikit-learn.org/)
[![API](https://img.shields.io/badge/API-TMDB-01B4E4?style=flat)](https://www.themoviedb.org/)

---

## 🌐 Live Demo

| Service | URL |
|---|---|
| **Frontend (Vercel)** | *To be added after deployment* |
| **Backend API (Render)** | *To be added after deployment* |

---

## 📌 Features

- 🤖 **ML Content-Based Recommendations** — TF-IDF vectorization + Cosine Similarity over 4,797 movies
- 🎯 **Top 10 Personalized Movie Suggestions** ranked by similarity score
- 🔥 **Trending This Week** — Live TMDB data
- ⭐ **All-Time Popular** — Live TMDB data
- 🔍 **Search Movies** — Dataset-backed full-text title search
- 🎬 **Full Movie Details Page** — Backdrop, poster, cast photos, YouTube trailer, synopsis, specs
- 🌐 **TMDB API Integration** — Real-time movie posters, ratings, trailers, cast
- 📱 **Responsive Design** — Mobile, tablet, desktop
- 🔴 **Netflix-inspired Dark Cinematic UI**

---

## 🏗️ Project Architecture

```
movie-recommendation-system/
│
├── backend/                    ← Python FastAPI ML Backend (deploy on Render)
│   ├── main.py                 ← FastAPI app with all API endpoints
│   ├── recommendation.py       ← ML engine: TF-IDF + Cosine Similarity
│   ├── preprocessing.py        ← Dataset preprocessing & feature extraction
│   ├── train_model.py          ← Model training script
│   ├── model_evaluation.py     ← Offline evaluation metrics
│   ├── requirements.txt        ← Python dependencies
│   ├── Procfile                ← Render start command
│   ├── .env.example            ← Environment variable template
│   └── models/                 ← Trained ML model artifacts
│       ├── movies_runtime.pkl  ← Lightweight runtime catalog (~2.2 MB)
│       ├── top_k_neighbors.npz ← Precomputed Top-50 neighbors (~1.4 MB)
│       ├── movies_df.pkl       ← Full processed movie dataset (4,797 movies)
│       ├── tfidf_vectorizer.pkl
│       ├── similarity.pkl      ← Cosine similarity matrix (~90 MB, Git LFS / training)
│       ├── kmeans_model.pkl
│       └── training_metadata.json
│
├── frontend/                   ← React + Vite Frontend (deploy on Vercel)
│   ├── src/
│   │   ├── App.jsx
│   │   ├── pages/
│   │   │   ├── HomePage.jsx    ← Main catalog: Recs, Trending, Popular, Search
│   │   │   └── MovieDetailsPage.jsx ← Full cinematic movie details screen
│   │   ├── components/
│   │   │   └── MovieCard.jsx   ← Reusable movie card component
│   │   └── utils/
│   │       └── api.js          ← API client (reads VITE_API_URL)
│   ├── package.json
│   ├── vite.config.js
│   ├── vercel.json
│   └── .env.example
│
├── app.py                      ← Streamlit app (local dev / Streamlit Cloud)
├── tmdb_5000_movies.csv        ← TMDB dataset
├── tmdb_5000_credits.csv       ← TMDB credits dataset
└── README.md
```

---

## 🤖 ML Algorithm

### Pipeline

```
CSV Dataset (4,797 movies)
       ↓
Data Preprocessing (preprocessing.py)
  - Genre, keywords, cast, director extraction
  - Text normalization + Porter Stemming
       ↓
Feature Extraction
  - TF-IDF Vectorization (5,000 dimensions)
       ↓
Cosine Similarity Matrix (4,797 × 4,797)
       ↓
Recommendation API (/api/recommend)
  - Input: movie title
  - Output: Top N similar movies ranked by similarity score
```

### Models

| Model | Purpose |
|---|---|
| TF-IDF Vectorizer | Convert movie text features to numerical vectors |
| Cosine Similarity Matrix | Compute pairwise movie similarities |
| K-Means Clustering | Group movies into thematic clusters |
| SVD (2D projection) | Dimensionality reduction for visualization |

---

## 🚀 Quick Start (Local Development)

### Backend

```bash
cd backend
pip install -r requirements.txt
# Train models if models/ folder is missing
python train_model.py
# Start API server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

API will be live at: http://localhost:8000
Interactive docs: http://localhost:8000/docs

### Frontend

```bash
cd frontend
npm install
# Create .env.local with your backend URL
echo "VITE_API_URL=http://localhost:8000" > .env.local
npm run dev
```

Frontend will be live at: http://localhost:3000

### Streamlit App (Alternative)

```bash
pip install -r requirements.txt
streamlit run app.py
```

---

## 🌐 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Backend health check |
| `GET` | `/api/movies/titles` | All 4,797 movie titles |
| `GET` | `/api/movies/search?q=Batman` | Search movies by title |
| `GET` | `/api/movies/trending` | Trending movies (TMDB) |
| `GET` | `/api/movies/popular` | Popular movies (TMDB) |
| `GET` | `/api/movies/{id}` | Full movie details + cast + trailer |
| `GET` | `/api/movies/{id}/similar` | ML similar movies |
| `POST` | `/api/recommend` | Top N recommendations for a title |

---

## ☁️ Deployment

### Backend – Render

1. Push project to GitHub
2. Go to [Render.com](https://render.com) → New Web Service
3. Connect your `movie-recommendation-system` repository
4. Set:
   - **Root Directory:** `backend`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Add Environment Variable: `TMDB_API_KEY=your_key_here`
6. Deploy → copy the Render URL

### Frontend – Vercel

1. Go to [Vercel.com](https://vercel.com) → New Project
2. Import `movie-recommendation-system` GitHub repo
3. Set:
   - **Framework Preset:** Vite
   - **Root Directory:** `frontend`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
4. Add Environment Variable: `VITE_API_URL=https://your-render-url.onrender.com`
5. Deploy → your site is live!

---

## 🔑 Environment Variables

### Backend (`backend/.env`)
```
TMDB_API_KEY=your_tmdb_api_key
ALLOWED_ORIGINS=https://movie-recommendation-system-1-z3rb.onrender.com
RATE_LIMIT_PER_MIN=180
```

### Frontend (`frontend/.env.local`)
```
VITE_API_URL=http://localhost:8000
```

### Frontend Production (`Vercel Dashboard`)
```
VITE_API_URL=https://your-render-backend.onrender.com
```

---

## 📊 Model Evaluation

| Metric | Score |
|---|---|
| Precision@5 | 76.4% |
| NDCG@5 | 0.851 |
| Diversity | 0.890 |
| Catalog Coverage | 14.18% |

---

## 📁 Dataset

- **TMDB 5000 Movies Dataset** (Kaggle)
- 4,797 movies with genres, keywords, cast, crew, and overview
- Files: `tmdb_5000_movies.csv`, `tmdb_5000_credits.csv`

> **Note:** `similarity.pkl` (~92 MB) is tracked via Git LFS or regenerated locally by running `python backend/train_model.py`.

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| ML & Backend | Python, FastAPI, Scikit-learn, Pandas, NLTK, Uvicorn |
| Frontend | React 18, Vite, CSS Modules |
| Movie Data API | TMDB (The Movie Database) |
| Deployment | Render (Backend) + Vercel (Frontend) |
| Local Dev | Streamlit |

---

## 👩‍💻 Author

**Devanshi** · devanshiis20051211@gmail.com

---

*Built with ❤️ for portfolio demonstration. Movie data provided by TMDB API.*
