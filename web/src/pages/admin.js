import { collections } from "../catalogo.js";
import { head } from "../components/ui.js";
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
                    <td><a class="text-link" href="#comprobante/${order.id}">${order.id}</a><br>${orderDate(order)}</td>
                    <td>${formatPrice(total(order.lines))}</td>
                    <td>
                      ${
                        seller && order.status !== "Confirmado"
                          ? `<span class="badge">${order.status}</span>`
                          : `<form class="admin-form" data-order="${order.id}">
                              <select name="status" aria-label="Estado de ${order.id}">
                                ${(seller ? ["Completado"] : statuses)
                                  .map(status => `<option${status === order.status ? " selected" : ""}>${status}</option>`)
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
    </section>`;
}
