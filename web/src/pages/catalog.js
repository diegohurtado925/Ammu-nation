import { collections, items } from "../catalogo.js";
import { art, escapeText } from "../components/ui.js";
import { formatPrice } from "../state/shop.js";

const selection = { type: "", collection: "", query: "" };

function productCard(item) {
  const isReal = item.collection === "gta";
  const badgeClass = isReal ? "badge-real" : "badge-valorant";
  const badgeLabel = isReal ? "★ ARMA REAL" : "◆ VALORANT";

  return `<article class="card product-card ${isReal ? "card-real" : "card-valorant"}">
    <div class="card-rail mono">
      <span>${escapeText(item.type)}</span>
      <span class="collection-tag ${badgeClass}">${badgeLabel}</span>
    </div>
    ${art(item)}
    <div class="card-body">
      <h3>${escapeText(item.name)}</h3>
      <p>${escapeText(item.description)}</p>
      <div class="card-foot">
        <span class="price">${formatPrice(item.price)}</span>
        <a class="button primary" href="#pieza/${escapeText(item.id)}" aria-label="Ver ${escapeText(item.name)}">Ver ficha</a>
      </div>
    </div>
  </article>`;
}

export function catalog(embedded = false) {
  const types = [...new Set(items.map(item => item.type))];
  const heading = embedded ? "h2" : "h1";
  return `<section class="catalog-section" data-catalog>
    <div class="catalog-bar">
      <${heading}>Armas</${heading}>
      <div class="filters" role="group" aria-label="Buscar y filtrar armas">
        <input id="search" type="search" aria-label="Buscar armas por nombre" placeholder="Buscar por nombre…">
        <select id="category" aria-label="Tipo de arma"><option value="">Todos los tipos</option>${types.map(type => `<option>${escapeText(type)}</option>`).join("")}</select>
        <select id="collection" aria-label="Procedencia"><option value="">Todas las procedencias</option>${Object.entries(collections).map(([key, entry]) => `<option value="${key}">${entry.name}</option>`).join("")}</select>
      </div>
    </div>
    <p id="results" class="results" role="status"></p>
    <div class="grid product-grid" id="products"></div>
  </section>`;
}

function normalize(value) {
  return value.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLocaleLowerCase("es");
}

function filterItems({ type, collection, query }) {
  const term = normalize(query.trim());
  return items.filter(item =>
    (!type || item.type === type) &&
    (!collection || item.collection === collection) &&
    normalize(item.name).includes(term)
  );
}

// El catálogo de inicio y el de Armas comparten la selección de filtros.
export function mountCatalog(root, collection) {
  const section = root.querySelector("[data-catalog]");
  if (!section) return;

  if (Object.hasOwn(collections, collection)) selection.collection = collection;

  const search = section.querySelector("#search");
  const type = section.querySelector("#category");
  const origin = section.querySelector("#collection");
  const results = section.querySelector("#results");
  const list = section.querySelector("#products");

  function refresh() {
    const matching = filterItems(selection);
    results.textContent =
      matching.length === 1 ? "1 resultado" : `${matching.length} resultados`;
    list.innerHTML = matching.length
      ? matching.map(productCard).join("")
      : "<p>Sin coincidencias. Cambia los filtros o prueba otro nombre.</p>";
  }

  search.value = selection.query;
  type.value = selection.type;
  origin.value = selection.collection;
  search.addEventListener("input", () => {
    selection.query = search.value;
    refresh();
  });
  type.addEventListener("change", () => {
    selection.type = type.value;
    refresh();
  });
  origin.addEventListener("change", () => {
    selection.collection = origin.value;
    refresh();
  });
  refresh();
}

export function productDetail(item, isAdmin = false) {
  const isReal = item.collection === "gta";
  const badgeLabel = isReal ? "★ ARMA REAL (ARSENAL AMMU-NATION)" : "◆ COLECCIÓN DIGITAL VALORANT";
  const badgeColor = isReal ? "#a1d995" : "#4ee1a0";

  return `<a class="text-link" href="#armas">← Volver a Armas</a>
    <section class="section split">${art(item, true)}
      <div class="box detail">
        <span class="eyebrow" style="color: ${badgeColor}; font-weight: bold;">${badgeLabel} · ${escapeText(item.type)}</span>
        <h1>${escapeText(item.name)}</h1>
        <p>${escapeText(item.description)}</p>
        <p class="price">${formatPrice(item.price)}</p>
        <p class="mono" style="color: ${isReal ? '#f5b942' : '#00e5ff'}; letter-spacing: 0.1em;">
          ${isReal ? "★ EQUIPAMIENTO REAL MILITAR Y DEFENSA" : "◆ EDICIÓN DIGITAL DE VIDEOJUEGO"}
        </p>
        <div class="actions">
          <button class="button primary" type="button" data-add="${escapeText(item.id)}">Añadir al carrito</button>
          <a class="button" href="#carrito">Ver carrito</a>
          ${
            isAdmin
              ? `<button class="button danger-btn" type="button" data-delete-weapon="${escapeText(item.id)}" style="background: #7a1b1b; color: #fff; border-color: #d95b53; margin-left: auto;">🗑 Eliminar arma</button>`
              : ""
          }
        </div>
      </div>
    </section>`;
}
