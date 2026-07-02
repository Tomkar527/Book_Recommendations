import re
import pickle
import requests
from flask import Flask, render_template, request, jsonify
from sklearn.metrics.pairwise import cosine_similarity

app = Flask(__name__)

# Mimic a real browser so Goodreads doesn't block the request
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

# ---------------- Load model files ----------------
df = pickle.load(open('model/df.pkl', 'rb'))
indices = pickle.load(open('model/indices.pkl', 'rb'))
tfidf = pickle.load(open('model/tfidf.pkl', 'rb'))
tfidf_matrix = pickle.load(open('model/tfidf_matrix.pkl', 'rb'))

# Maps raw 'Book' title (as it appears in df) -> Goodreads book page URL.
# Built offline from coverpage.csv via build_goodreads_map.py
try:
    goodreads_map = pickle.load(open('model/goodreads_map.pkl', 'rb'))
except FileNotFoundError:
    goodreads_map = {}

OPEN_LIBRARY_COVER_URL = "https://covers.openlibrary.org/b/isbn/{}-M.jpg"
OPEN_LIBRARY_SEARCH_URL = "https://openlibrary.org/search.json"

OG_IMAGE_RE = re.compile(
    r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
    re.IGNORECASE
)


def clean_title(title):
    """
    Many titles in the dataset have series/part info appended using
    multiple-space separators, e.g.:
      'Harry Potter and the Philosopher's Stone   Harry Potter  Part 1 '
    This strips that suffix so the real title is used for display and search.
    """
    if not isinstance(title, str):
        return title
    # Split on 2+ consecutive spaces and keep the first chunk (the real title)
    parts = re.split(r'\s{2,}', title.strip())
    return parts[0].strip()


# Map cleaned, lowercased titles -> raw index-key title (for robust lookups)
clean_to_raw = {}
for raw_title in indices.index:
    key = clean_title(raw_title).lower()
    if key not in clean_to_raw:
        clean_to_raw[key] = raw_title

# Simple in-memory cache so we don't hit Open Library repeatedly for the same book
cover_cache = {}


def get_cover_from_goodreads(goodreads_url):
    """Scrape the og:image meta tag from a Goodreads book page."""
    try:
        resp = requests.get(goodreads_url, headers=HEADERS, timeout=8)
        if resp.status_code == 200:
            match = OG_IMAGE_RE.search(resp.text)
            if match:
                return match.group(1)
    except requests.RequestException:
        pass
    return None


def get_cover_from_open_library(book_title, author=""):
    """Fallback: search Open Library by title/author."""
    try:
        params = {"title": book_title, "limit": 1}
        if author:
            params["author"] = author

        resp = requests.get(OPEN_LIBRARY_SEARCH_URL, params=params, headers=HEADERS, timeout=6)
        if resp.status_code == 200:
            docs = resp.json().get("docs", [])
            if not docs and author:
                resp2 = requests.get(OPEN_LIBRARY_SEARCH_URL, params={"title": book_title, "limit": 1}, headers=HEADERS, timeout=6)
                if resp2.status_code == 200:
                    docs = resp2.json().get("docs", [])
            if docs:
                doc = docs[0]
                cover_id = doc.get("cover_i")
                if cover_id:
                    return f"https://covers.openlibrary.org/b/id/{cover_id}-M.jpg"
                isbn_list = doc.get("isbn")
                if isbn_list:
                    return OPEN_LIBRARY_COVER_URL.format(isbn_list[0])
    except requests.RequestException:
        pass
    return None


def get_cover_url(raw_title, author=""):
    """
    Get a book cover image. Tries, in order:
      1. Goodreads (scraped via the og:image tag, using the URL mapping
         built from coverpage.csv)
      2. Open Library search API (fallback for books with no Goodreads match)
      3. Placeholder image
    Results are cached in memory so each book is only fetched once.
    """
    cache_key = raw_title
    if cache_key in cover_cache:
        return cover_cache[cache_key]

    cover_url = None

    goodreads_url = goodreads_map.get(raw_title)
    if goodreads_url:
        cover_url = get_cover_from_goodreads(goodreads_url)

    if not cover_url:
        cover_url = get_cover_from_open_library(clean_title(raw_title), author)

    if not cover_url:
        cover_url = "https://via.placeholder.com/300x450.png?text=No+Cover"

    cover_cache[cache_key] = cover_url
    return cover_url


def recommend(book_title, top_n=8):
    """Return top_n recommendations similar to the given book title."""
    if book_title not in indices:
        return None

    idx = indices[book_title]
    # indices may map a title to multiple rows (duplicate titles) -> take first
    if hasattr(idx, "__iter__"):
        idx = idx.iloc[0] if hasattr(idx, "iloc") else idx[0]

    sim_scores = cosine_similarity(tfidf_matrix[idx], tfidf_matrix).flatten()
    sim_indices = sim_scores.argsort()[::-1]

    # Skip the book itself, then take top_n
    sim_indices = [i for i in sim_indices if i != idx][:top_n]

    results = []
    for i in sim_indices:
        row = df.iloc[i]
        results.append({
            "title": clean_title(row["Book"]),
            "author": row["Author"],
            "description": (row["Description"][:220] + "...") if isinstance(row["Description"], str) and len(row["Description"]) > 220 else row["Description"],
            "genres": row["Genres"],
            "rating": row["Avg_Rating"],
            "num_ratings": int(row["Num_Ratings"]) if str(row["Num_Ratings"]).isdigit() else row["Num_Ratings"],
            "cover": get_cover_url(row["Book"], row["Author"])
        })
    return results


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/search")
def search():
    """Autocomplete endpoint - returns matching book titles."""
    query = request.args.get("q", "").strip().lower()
    if not query:
        return jsonify([])

    matches = [title for title in indices.index if query in title.lower()][:10]
    return jsonify([clean_title(t) for t in matches])


@app.route("/recommend", methods=["POST"])
def get_recommendations():
    data = request.get_json()
    book_title = data.get("book", "").strip()

    if not book_title:
        return jsonify({"error": "Please provide a book title."}), 400

    if book_title not in indices:
        # try resolving via cleaned-title lookup map first
        resolved = clean_to_raw.get(book_title.lower())
        if resolved:
            book_title = resolved
        else:
            # fallback: case-insensitive partial match
            matches = [t for t in indices.index if book_title.lower() in t.lower()]
            if not matches:
                return jsonify({"error": f"'{book_title}' not found in our database."}), 404
            book_title = matches[0]

    recs = recommend(book_title)
    if recs is None:
        return jsonify({"error": "Could not generate recommendations."}), 404

    idx = indices[book_title]
    if hasattr(idx, "__iter__"):
        idx = idx.iloc[0] if hasattr(idx, "iloc") else idx[0]
    selected_row = df.iloc[idx]
    selected_book = {
        "title": clean_title(selected_row["Book"]),
        "author": selected_row["Author"],
        "description": selected_row["Description"],
        "genres": selected_row["Genres"],
        "rating": selected_row["Avg_Rating"],
        "cover": get_cover_url(selected_row["Book"], selected_row["Author"])
    }

    return jsonify({"selected": selected_book, "recommendations": recs})


if __name__ == "__main__":
    app.run(debug=True)
