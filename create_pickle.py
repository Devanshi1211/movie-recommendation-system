import pandas as pd
import pickle

# Load csv
movies = pd.read_csv('tmdb_5000_movies.csv')

# Keep required columns
movies = movies[['title', 'overview']]

# Save as pickle
with open('movies.pkl', 'wb') as file:
    pickle.dump(movies.to_dict(), file)

print("movies.pkl created successfully")
