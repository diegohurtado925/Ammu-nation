import { items } from "../catalogo.js";

const storageKey = "ammu-nation:v1";
const maxQuantity = 9;

export const statuses = ["Confirmado", "Completado", "Cancelado"];

const dollars = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
export function formatPrice(value) {
  return dollars.format(value);
}

export function total(lines) {
  return lines.reduce(
    (sum, line) => sum + Math.round(line.price * 100) * line.quantity,
    0
  ) / 100;
}

function cleanLines(lines, products) {
  if (!Array.isArray(lines)) return [];

  return lines.flatMap(line => {
    const item = products.get(line?.id);
    if (
      !item ||
      !Number.isInteger(line.quantity) ||
      line.quantity < 1 ||
      line.quantity > maxQuantity
    ) {
      return [];
    }

    return [{ ...item, quantity: line.quantity }];
  });
}

// El carrito vive en el navegador. Las cuentas y los pedidos se guardan en la API.
export function createStore(storage) {
  const products = new Map(items.map(item => [item.id, item]));
  let saved;

  try {
    saved = JSON.parse(storage?.getItem(storageKey));
  } catch {
    saved = null;
  }

  let cart = cleanLines(saved?.cart, products);

  function persist() {
    try {
      if (!cart.length) {
        storage?.removeItem(storageKey);
      } else {
        const lines = cart.map(({ id, quantity }) => ({ id, quantity }));
        storage?.setItem(storageKey, JSON.stringify({ cart: lines }));
      }
    } catch {
      // La demo sigue operativa en memoria si el navegador bloquea el almacenamiento.
    }
  }

  return {
    get cart() { return cart; },
    get count() {
      return cart.reduce((sum, line) => sum + line.quantity, 0);
    },
    clear() {
      cart = [];
      persist();
    },
    changeQuantity(id, delta) {
      const item = products.get(id) ?? items.find(entry => entry.id === id);
      if (!item || ![-1, 1].includes(delta)) return false;

      const current = cart.find(line => line.id === id)?.quantity ?? 0;
      const quantity = current + delta;
      if (quantity < 0 || quantity > maxQuantity) return false;

      if (current === 0) cart = [...cart, { ...item, quantity }];
      else {
        cart = cart
          .map(line => line.id === id ? { ...line, quantity } : line)
          .filter(line => line.quantity);
      }

      persist();
      return true;
    },
    removePurchased(lines) {
      cart = cart.map(item => {
        const bought = lines.find(line => line.id === item.id)?.quantity ?? 0;
        return { ...item, quantity: Math.max(0, item.quantity - bought) };
      }).filter(item => item.quantity > 0);
      persist();
    }
  };
}
