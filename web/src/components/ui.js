export function escapeText(value) {
  const entities = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  };

  return String(value).replace(/[&<>"']/g, char => entities[char]);
}

export function art(item, large = false) {
  return `<div class="art ${large ? "detail-art" : ""}"><img src="${escapeText(item.image)}" alt="" width="360" height="260"></div>`;
}

export function head(label, title, intro) {
  return `<div class="page-head"><span class="eyebrow">${escapeText(label)}</span><h1>${escapeText(title)}</h1><p>${escapeText(intro)}</p></div>`;
}

