import { catalog } from "./catalog.js";

export function home() {
  return `<section class="store-banner">
    <div>
      <span class="mono">SUCURSAL 01 / LOS SANTOS</span>
      <h1>Mostrador Ammu-Nation</h1>
      <p>Explora las armas reales y el catálogo de Valorant y reúne tus artículos en el mismo carrito.</p>
    </div>
    <a class="store-ticket" href="#armas">
      VER<br><strong>ARMAS ↗</strong>
    </a>
  </section>${catalog(true)}`;
}
