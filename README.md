# 📚 Book Recommendation System

A content-based book recommendation web app built with Flask, TF-IDF + cosine similarity, and live book covers fetched from the Open Library API.

## Features
- Search-as-you-type autocomplete for book titles
- Top 8 similar book recommendations (content-based filtering on tags/genres/description)
- Real book cover images pulled live from Open Library
- Dark themed, responsive UI

## Project Structure
```
book_recommender/
├── app.py                  # Flask backend
├── requirements.txt
├── model/
│   ├── df.pkl               # Book dataframe
│   ├── indices.pkl          # Title -> index mapping
│   ├── tfidf.pkl            # Fitted TfidfVectorizer
│   └── tfidf_matrix.pkl     # TF-IDF matrix
├── templates/
│   └── index.html
└── static/
    ├── css/style.css
    └── js/script.js
```

## Setup & Run

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Run the app:
```bash
python app.py
```

3. Open your browser at:
```
http://127.0.0.1:5000
```

## How it works
- `tfidf_matrix.pkl` holds the precomputed TF-IDF vectors for every book's tags.
- When you pick a book, cosine similarity is computed between that book's vector and all others to find the most similar titles.
- Book covers come from **Goodreads**: `model/goodreads_map.pkl` maps each book title to its Goodreads page URL (built from your `coverpage.csv`, matched against ~95% of the 9,923 books in `df.pkl`). When a cover is needed, the app fetches that Goodreads page live and pulls the cover image straight out of its `og:image` meta tag — no API key needed.
- For the ~5% of books with no Goodreads match, it falls back to Open Library's search API. If that also fails, a placeholder image is shown.
- Covers are cached in memory per book so each one is only fetched once per server run.

## Notes
- The first cover lookup per book may take a moment since it's a live page fetch; results are cached after that.
- Goodreads doesn't offer a public cover API, so this relies on scraping a meta tag from their book pages. If Goodreads changes their page structure or starts blocking requests at scale, covers will silently fall back to Open Library (or the placeholder). If you notice covers breaking site-wide, that's the most likely cause.
