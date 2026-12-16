// Inline dark-cinematic SVG placeholders (0ms load, offline-safe, zero CDN dependency)
export const PLACEHOLDER_POSTER =
  "data:image/svg+xml;utf8," +
  "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 342 513'>" +
  "<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'>" +
  "<stop offset='0%25' stop-color='%2315151D'/><stop offset='100%25' stop-color='%230B0B0E'/>" +
  "</linearGradient></defs>" +
  "<rect width='342' height='513' fill='url(%23g)'/>" +
  "<circle cx='171' cy='220' r='44' fill='%23E50914' fill-opacity='0.18' stroke='%23E50914' stroke-opacity='0.5' stroke-width='2'/>" +
  "<polygon points='159,202 159,238 191,220' fill='%23E50914'/>" +
  "<text x='171' y='305' text-anchor='middle' fill='%238E8E9F' font-family='sans-serif' font-size='16' font-weight='600'>CineMind</text>" +
  "<text x='171' y='328' text-anchor='middle' fill='%235E5E6E' font-family='sans-serif' font-size='12'>Poster Unavailable</text>" +
  "</svg>";

export const PLACEHOLDER_BACKDROP =
  "data:image/svg+xml;utf8," +
  "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1280 720'>" +
  "<defs><linearGradient id='bg' x1='0' y1='0' x2='1' y2='1'>" +
  "<stop offset='0%25' stop-color='%23181822'/><stop offset='60%25' stop-color='%230F0F15'/><stop offset='100%25' stop-color='%230B0B0E'/>" +
  "</linearGradient></defs>" +
  "<rect width='1280' height='720' fill='url(%23bg)'/>" +
  "</svg>";

export const PLACEHOLDER_AVATAR =
  "data:image/svg+xml;utf8," +
  "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 185 240'>" +
  "<rect width='185' height='240' fill='%2315151D'/>" +
  "<circle cx='92' cy='88' r='34' fill='%23252533'/>" +
  "<path d='M36 210c0-34 25-56 56-56s56 22 56 56' fill='%23252533'/>" +
  "</svg>";

export function applyImageFallback(event, fallbackSrc) {
  const img = event?.currentTarget;
  if (!img || img.dataset.fallbackApplied === '1') return;
  img.dataset.fallbackApplied = '1';
  img.src = fallbackSrc;
}
