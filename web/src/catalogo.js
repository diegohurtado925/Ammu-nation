export const collections = {
  gta: { name: "Reales", items: [] },
  valorant: { name: "Valorant", items: [] }
};

export const items = [];

// La API es la fuente del catálogo. El carrito y los filtros comparten sus identificadores.
export function setCatalog(products) {
  items.splice(0, items.length, ...products);
  for (const [key, collection] of Object.entries(collections)) {
    collection.items = items.filter(item => item.collection === key);
  }
}
