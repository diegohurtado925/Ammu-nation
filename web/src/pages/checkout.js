import { escapeText, head } from "../components/ui.js";
import { formatPrice, total } from "../state/shop.js";

function summary(lines) {
  const entries = lines
    .map(line => `<li>
      <span>${line.quantity} × ${escapeText(line.name)}</span>
      <strong>${formatPrice(line.quantity * line.price)}</strong>
    </li>`)
    .join("");

  return `<ul class="summary-list">${entries}</ul>
    <div class="summary-total">
      <strong>Total</strong>
      <strong class="price">${formatPrice(total(lines))}</strong>
    </div>`;
}

export function cartPage(lines) {
  return head("Compra / 01", "Tu carrito", "Revisa las piezas digitales y ajusta la cantidad antes de continuar.") +
    (lines.length
      ? `<div class="split">
          <section class="box">
            <h2>Tu selección</h2>
            ${lines.map(line => `<div class="cart-row">
              <div>
                <a class="text-link" href="#pieza/${escapeText(line.id)}">${escapeText(line.name)}</a>
                <p>${formatPrice(line.price)} por unidad</p>
              </div>
              <div class="qty">
                <button class="button" type="button" data-change="-1" data-id="${escapeText(line.id)}" aria-label="Restar una unidad de ${escapeText(line.name)}">−</button>
                <span>${line.quantity}</span>
                <button class="button" type="button" data-change="1" data-id="${escapeText(line.id)}" aria-label="Sumar una unidad de ${escapeText(line.name)}">+</button>
              </div>
              <strong class="price">${formatPrice(line.price * line.quantity)}</strong>
            </div>`).join("")}
            <a class="text-link" href="#armas">← Seguir explorando</a>
          </section>
          <aside class="box">
            <h2>Resumen</h2>
            ${summary(lines)}
            <a class="button primary" href="#checkout">Continuar al checkout →</a>
          </aside>
        </div>`
      : `<div class="box">
          <h2>El carrito está vacío</h2>
          <p>Explora las armas reales o Valorant para añadir un artículo digital.</p>
          <a class="button primary" href="#armas">Explorar Armas →</a>
        </div>`);
}

export function checkout(lines, user) {
  if (!lines.length) return cartPage(lines);

  return head("Compra / 02", "Finalizar pedido", "Verifica tu selección y confirma el pedido digital.") +
    `<div class="split">
      <div class="stack">
        <section class="box">
          <h2>Datos del pedido</h2>
          <dl class="key-values">
            <div><dt>Perfil</dt><dd>${user ? escapeText(user.name) : "Cliente"}</dd></div>
            <div><dt>Entrega</dt><dd>Digital simulada</dd></div>
          </dl>
        </section>
        <section class="box">
          <h2>Método de pago</h2>
          <p><span class="badge">USD</span> Pago simulado en dólares</p>
          <p>Esta compra es simulada. No habrá cargos ni se entregarán artículos en el juego.</p>
        </section>
      </div>
      <form class="box" id="checkout-form">
        <h2>Resumen del pedido</h2>${summary(lines)}
        <label class="checkbox"><input type="checkbox" required> Entiendo que este pedido es una simulación.</label>
        <p class="form-error" role="alert"></p>
        <button class="button primary" type="submit">Confirmar pedido →</button>
        <a class="text-link block-link" href="#carrito">← Volver al carrito</a>
      </form>
    </div>`;
}

export function orderDate(order) {
  return new Intl.DateTimeFormat("es-SV", { dateStyle: "medium", timeStyle: "short" }).format(order.date);
}

export function receipt(order, role = "customer") {
  if (!order) {
    return head(
      "Pedidos",
      "Pedido no disponible",
      "El pedido no existe o no está disponible para tu cuenta."
    ) + '<a class="button primary" href="#pedidos">Ver mis pedidos</a>';
  }

  return head("Compra / 03", "Comprobante de pedido", "Consulta el estado y el detalle de tu pedido.") +
    `<section class="box receipt">
      <div class="section-head">
        <h2>${escapeText(order.id)}</h2>
        <span class="badge">${escapeText(order.status)}</span>
      </div>
      <p>${orderDate(order)}</p>
      ${summary(order.lines)}
      <div class="actions">
        <a class="button primary" href="#${role === "admin" ? "admin" : role === "seller" ? "vendedor" : "pedidos"}">
          ${role === "customer" ? "Mis pedidos" : "Volver al panel"} →
        </a>
        <a class="button" href="#inicio">Volver a la tienda</a>
      </div>
    </section>`;
}

export function ordersPage(orders) {
  return head("Cuenta / Actividad", "Mis pedidos", "Consulta los pedidos digitales asociados a tu cuenta.") +
    (orders.length
      ? `<div class="stack">
          ${orders.map(order => `<article class="box order-row">
            <div>
              <h3>${escapeText(order.id)}</h3>
              <p>${orderDate(order)}</p>
            </div>
            <span class="badge">${escapeText(order.status)}</span>
            <strong class="price">${formatPrice(total(order.lines))}</strong>
            <a class="button" href="#comprobante/${escapeText(order.id)}">Ver comprobante</a>
          </article>`).join("")}
        </div>`
      : `<div class="box">
          <h2>Todavía no hay pedidos</h2>
          <p>Cuando confirmes un pedido, aparecerá aquí.</p>
          <a class="button primary" href="#armas">Explorar Armas</a>
        </div>`);
}
