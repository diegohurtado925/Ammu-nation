const storefront = "/static/src/fachada.svg";
import { head } from "../components/ui.js";

export function about() {
  const intro =
    "Bienvenido a Ammu-Nation, la tienda de Los Santos en Grand Theft Auto V. En nuestro mostrador web encontrarás los catálogos de armas reales y Valorant.";

  return head("Sucursal 01 / Los Santos", "Sobre nosotros", intro) +
    `<div class="grid">
      <section class="box">
        <span class="eyebrow">01 / Colección</span>
        <h2>Valorant</h2>
        <p>Vitrina digital con fichas ilustradas del arsenal y un mostrador digital para tramitar pedidos simulados en dólares.</p>
        <a class="text-link" href="#armas/valorant">Explorar Valorant ↗</a>
      </section>
      <section class="box">
        <span class="eyebrow">02 / Colección</span>
        <h2>Armas reales</h2>
        <p>Armas reales con fichas ilustradas y precios simulados en dólares.</p>
        <a class="text-link" href="#armas/gta">Explorar armas reales ↗</a>
      </section>
      <section class="box">
        <span class="eyebrow">03 / Identidad</span>
        <h2>La fachada</h2>
        <p>El rótulo rojo, el concreto y la entrada metálica recrean la sucursal de Ammu-Nation con campo de tiro que aparece en GTA V.</p>
        <img class="about-facade" src="${storefront}" alt="Fachada de Ammu-Nation en Los Santos" width="760" height="490">
      </section>
    </div>`;
}

export function help() {
  return head("Atención / Preguntas frecuentes", "Centro de ayuda", "Información sobre precios, comprobantes y acceso a los catálogos.") +
    `<div class="stack faq">
      <details class="box">
        <summary>¿Cómo funciona el checkout?</summary>
        <p>Añade armas reales o artículos de Valorant, revisa el carrito y confirma el pago simulado en dólares. El pedido se registra en tu cuenta.</p>
      </details>
      <details class="box">
        <summary>¿Dónde veo mi comprobante?</summary>
        <p>Entra a <a class="text-link" href="#pedidos">Mis pedidos</a> y abre el comprobante correspondiente.</p>
      </details>
      <details class="box">
        <summary>¿Puedo combinar las dos colecciones?</summary>
        <p>Sí. Puedes incluir armas reales y artículos de Valorant en el mismo pedido.</p>
      </details>
      <details class="box">
        <summary>¿Qué se guarda al recargar?</summary>
        <p>El carrito se guarda en el navegador y tus pedidos se conservan en tu cuenta.</p>
      </details>
    </div>`;
}
