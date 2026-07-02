const bookInput = document.getElementById('bookInput');
const suggestionsBox = document.getElementById('suggestions');
const recommendBtn = document.getElementById('recommendBtn');
const loader = document.getElementById('loader');
const errorBox = document.getElementById('errorBox');
const selectedSection = document.getElementById('selectedSection');
const selectedBookDiv = document.getElementById('selectedBook');
const resultsSection = document.getElementById('resultsSection');
const resultsGrid = document.getElementById('resultsGrid');

let debounceTimer;
let highlightedIndex = -1;

bookInput.addEventListener('input', () => {
  clearTimeout(debounceTimer);
  const query = bookInput.value.trim();
  highlightedIndex = -1;

  if (query.length < 2) {
    suggestionsBox.classList.remove('active');
    suggestionsBox.innerHTML = '';
    return;
  }

  debounceTimer = setTimeout(() => {
    fetch(`/search?q=${encodeURIComponent(query)}`)
      .then(res => res.json())
      .then(data => renderSuggestions(data))
      .catch(() => {});
  }, 250);
});

function renderSuggestions(items) {
  if (!items.length) {
    suggestionsBox.classList.remove('active');
    suggestionsBox.innerHTML = '';
    return;
  }
  suggestionsBox.innerHTML = items.map((item, i) =>
    `<div class="suggestion-item" data-index="${i}">${item}</div>`
  ).join('');
  suggestionsBox.classList.add('active');

  document.querySelectorAll('.suggestion-item').forEach(el => {
    el.addEventListener('click', () => {
      bookInput.value = el.textContent;
      suggestionsBox.classList.remove('active');
      getRecommendations();
    });
  });
}

bookInput.addEventListener('keydown', (e) => {
  const items = document.querySelectorAll('.suggestion-item');
  if (e.key === 'ArrowDown') {
    e.preventDefault();
    highlightedIndex = Math.min(highlightedIndex + 1, items.length - 1);
    updateHighlight(items);
  } else if (e.key === 'ArrowUp') {
    e.preventDefault();
    highlightedIndex = Math.max(highlightedIndex - 1, 0);
    updateHighlight(items);
  } else if (e.key === 'Enter') {
    if (highlightedIndex >= 0 && items[highlightedIndex]) {
      bookInput.value = items[highlightedIndex].textContent;
    }
    suggestionsBox.classList.remove('active');
    getRecommendations();
  }
});

function updateHighlight(items) {
  items.forEach(el => el.classList.remove('highlighted'));
  if (items[highlightedIndex]) {
    items[highlightedIndex].classList.add('highlighted');
    items[highlightedIndex].scrollIntoView({ block: 'nearest' });
  }
}

document.addEventListener('click', (e) => {
  if (!e.target.closest('.autocomplete-wrapper')) {
    suggestionsBox.classList.remove('active');
  }
});

recommendBtn.addEventListener('click', getRecommendations);

function getRecommendations() {
  const book = bookInput.value.trim();
  if (!book) return;

  suggestionsBox.classList.remove('active');
  errorBox.classList.add('hidden');
  selectedSection.classList.add('hidden');
  resultsSection.classList.add('hidden');
  loader.classList.remove('hidden');

  fetch('/recommend', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ book })
  })
    .then(res => res.json().then(data => ({ ok: res.ok, data })))
    .then(({ ok, data }) => {
      loader.classList.add('hidden');
      if (!ok) {
        errorBox.textContent = data.error || 'Something went wrong.';
        errorBox.classList.remove('hidden');
        return;
      }
      renderSelected(data.selected);
      renderResults(data.recommendations);
    })
    .catch(() => {
      loader.classList.add('hidden');
      errorBox.textContent = 'Could not reach the server. Please try again.';
      errorBox.classList.remove('hidden');
    });
}

function renderSelected(book) {
  selectedBookDiv.innerHTML = `
    <img src="${book.cover}" alt="${escapeHtml(book.title)}" onerror="this.src='https://via.placeholder.com/300x450.png?text=No+Cover'">
    <div class="selected-info">
      <h3>${escapeHtml(book.title)}</h3>
      <div class="author">by ${escapeHtml(book.author)}</div>
      <div class="desc">${escapeHtml(book.description || '')}</div>
      <div class="badge-row">
        <span class="badge rating-badge">⭐ ${book.rating}</span>
        ${(book.genres || '').split(' ').slice(0, 4).join(' ') ? `<span class="badge">${escapeHtml(book.genres).split(' ').slice(0,4).join(' ')}</span>` : ''}
      </div>
    </div>
  `;
  selectedSection.classList.remove('hidden');
}

function renderResults(books) {
  resultsGrid.innerHTML = books.map(book => `
    <div class="book-card" onclick="selectBook('${escapeJs(book.title)}')">
      <img src="${book.cover}" alt="${escapeHtml(book.title)}" onerror="this.src='https://via.placeholder.com/300x450.png?text=No+Cover'">
      <div class="book-card-body">
        <h4>${escapeHtml(book.title)}</h4>
        <div class="author">${escapeHtml(book.author)}</div>
        <div class="desc">${escapeHtml(book.description || '')}</div>
        <div class="meta">
          <span>⭐ ${book.rating}</span>
          <span>${formatNum(book.num_ratings)} ratings</span>
        </div>
      </div>
    </div>
  `).join('');
  resultsSection.classList.remove('hidden');
}

function selectBook(title) {
  bookInput.value = title;
  window.scrollTo({ top: 0, behavior: 'smooth' });
  getRecommendations();
}

function formatNum(n) {
  if (!n || isNaN(n)) return n;
  if (n >= 1000000) return (n / 1000000).toFixed(1) + 'M';
  if (n >= 1000) return (n / 1000).toFixed(1) + 'K';
  return n;
}

function escapeHtml(str) {
  if (!str) return '';
  return str.toString()
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function escapeJs(str) {
  return str.replace(/'/g, "\\'");
}
