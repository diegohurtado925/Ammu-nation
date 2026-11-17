import { collections } from "../catalogo.js";
import { escapeText, head } from "../components/ui.js";
import { formatPrice, statuses, total } from "../state/shop.js";
import { orderDate } from "./checkout.js";

export function adminPage(orders, seller = false) {
  const activeOrders = orders.filter(order => order.status !== "Cancelado");
  const volume = total(activeOrders.flatMap(order => order.lines));

  const title = seller ? "Panel vendedor" : "Panel de administración";
  const intro = seller
    ? "Revisa la cola y marca los pedidos confirmados como completados."
    : "Consulta los pedidos digitales y actualiza su estado.";

  return head("Operaciones / Panel local", title, intro) +
    `<div class="grid admin-metrics">
      <div class="box">
        <span class="eyebrow">Valorant</span>
        <strong>${collections.valorant.items.length}</strong>
        <p>Artículos digitales</p>
      </div>
      <div class="box">
        <span class="eyebrow">${collections.gta.name}</span>
        <strong>${collections.gta.items.length}</strong>
        <p>Artículos digitales</p>
      </div>
      <div class="box">
        <span class="eyebrow">Actividad</span>
        <strong>${orders.length}</strong>
        <p>Pedidos · ${formatPrice(volume)} activos</p>
      </div>
    </div>
    <section class="box section">
      <h2>Pedidos digitales</h2>
      <p>Pedidos registrados por los clientes del sitio.</p>
      ${
        orders.length
          ? `<div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Pedido</th>
                    <th scope="col">Total</th>
                    <th scope="col">Estado</th>
                  </tr>
                </thead>
                <tbody>
                  ${orders.map(order => `<tr>
                    <td><a class="text-link" href="#comprobante/${escapeText(order.id)}">${escapeText(order.id)}</a><br>${orderDate(order)}</td>
                    <td>${formatPrice(total(order.lines))}</td>
                    <td>
                      ${
                        seller && order.status !== "Confirmado"
                          ? `<span class="badge">${escapeText(order.status)}</span>`
                          : `<form class="admin-form" data-order="${escapeText(order.id)}">
                              <select name="status" aria-label="Estado de ${escapeText(order.id)}">
                                ${(seller ? ["Completado"] : statuses)
                                  .map(status => `<option${status === order.status ? " selected" : ""}>${escapeText(status)}</option>`)
                                  .join("")}
                              </select>
                              <button class="button" type="submit">Guardar</button>
                            </form>`
                      }
                    </td>
                  </tr>`).join("")}
                </tbody>
              </table>
            </div>`
          : '<p>Todavía no hay pedidos. Los pedidos confirmados en el checkout aparecerán aquí.</p>'
      }
    </section>
    <section class="box section">
      <h2>Agregar Nueva Arma al Catálogo</h2>
      <p>${seller ? "Panel de Vendedor: Registra nuevos productos en el catálogo con imagen y stock." : "Panel de Administrador: Registra nuevas piezas en el arsenal activo."}</p>
      <form class="admin-form add-weapon-form" id="add-weapon-form" style="display: flex; flex-direction: column; gap: 14px; max-width: 600px; margin-top: 15px;">
        <label>Título / Nombre del arma:
          <input type="text" name="nombre" placeholder="Ej: Colt M1911 Clásica" required minlength="2" maxlength="100">
        </label>
        <label>Descripción detallada:
          <textarea name="descripcion" rows="3" maxlength="1000" placeholder="Descripción táctica, calibre o especificaciones..." style="width:100%; padding:8px; background:#1e1e1e; color:#fff; border:1px solid #444; border-radius:4px; font-family:inherit;"></textarea>
        </label>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px;">
          <label>Procedencia / Colección:
            <select name="clasificacion" required style="font-weight: bold;">
              <option value="gta">★ Armas Reales (Ammu-Nation)</option>
              <option value="valorant">◆ Valorant (Colección Digital)</option>
            </select>
          </label>
          <label>Categoría / Tipo:
            <select name="tipo">
              <option value="Armas cortas">Armas cortas (Pistolas/Revólveres)</option>
              <option value="Rifles">Rifles de Asalto / Carabinas</option>
              <option value="Francotiradores">Francotiradores</option>
              <option value="Escopetas">Escopetas</option>
              <option value="Ametralladoras">Ametralladoras</option>
              <option value="Pesadas">Armas Pesadas / Lanzacohetes</option>
              <option value="Explosivos">Granadas y Explosivos</option>
            </select>
          </label>
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px;">
          <label>Precio ($ USD):
            <input type="number" step="0.01" min="1" name="precio" placeholder="450.00" required>
          </label>
          <label>Stock disponible:
            <input type="number" step="1" min="1" max="9999" name="stock" value="10" required>
          </label>
        </div>
        <label>Subir imagen desde tus documentos (PNG, JPG o WebP):
          <input type="file" id="weapon-file-input" accept="image/png, image/jpeg, image/webp" style="padding: 6px; background: #222; border: 1px solid #555; border-radius: 4px; width: 100%;">
        </label>
        <label>O si prefieres, selecciona del arsenal pre-cargado:
          <select name="imagen" id="weapon-image-select">
            <option value="">-- Elige una imagen del arsenal --</option>
          </select>
        </label>
        <div id="weapon-image-preview" style="display: flex; align-items: center; gap: 15px; margin-top: 5px;">
          <img id="preview-img" src="/static/armas/placeholder.svg" alt="Vista previa" style="height: 70px; max-width: 140px; object-fit: contain; background: rgba(0,0,0,0.3); padding: 5px; border-radius: 4px; border: 1px dashed #666;">
          <span class="mono" id="preview-label" style="font-size: 0.8rem; color: #aaa;">Selecciona un archivo o imagen para previsualizar</span>
        </div>
        <p class="form-error" id="add-weapon-error" role="alert" style="color: #ff6b6b; font-weight: bold;"></p>
        <button class="button primary" type="submit" style="align-self: flex-start; margin-top: 10px;">★ Guardar Arma en Catálogo</button>
      </form>
    </section>` +
    (!seller
      ? `<section class="box section">
          <h2>Gestión de Armas en Catálogo</h2>
          <p>Visualiza y elimina armas directamente del arsenal activo.</p>
          <div id="admin-weapons-list" class="admin-weapons-table-wrap">
            <p>Cargando lista de armas…</p>
          </div>
        </section>`
      : "");
}
