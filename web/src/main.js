import { items, setCatalog } from "./catalogo.js";
import { escapeText, head } from "./components/ui.js";
import { createStore } from "./state/shop.js";
import { request } from "./state/api.js";
import { home } from "./pages/home.js";
import { catalog, mountCatalog, productDetail } from "./pages/catalog.js";
import { cartPage, checkout, ordersPage, receipt } from "./pages/checkout.js";
import { adminPage } from "./pages/admin.js";
import { accessDenied, accessPage, accountPage, loginRequired, roleNames } from "./pages/account.js";
import { about, help } from "./pages/about.js";

const main = document.querySelector("main");
const count = document.querySelector("#count");
const status = document.querySelector("#status");
const sessionLabel = document.querySelector("#session-label");

let storage;
try {
  storage = window.localStorage;
} catch {
  // El carrito queda en memoria si el navegador bloquea el almacenamiento.
}

try {
  const catalogData = await request("catalog");
  setCatalog(catalogData.items);
} catch (error) {
  main.innerHTML = head("Catálogo / Servicio", "Catálogo temporalmente indisponible", "Comprueba que MySQL esté iniciado y que se haya aplicado la migración.");
  const retry = document.createElement("button");
  retry.className = "button primary";
  retry.textContent = "Volver a intentar";
  retry.addEventListener("click", () => location.reload());
  main.append(retry);
  throw error;
}
const store = createStore(storage);
let user = null;
let orders = [];
let ordersError = "";
let toastTimer;
let returnTo = "";
let routeVersion = 0;
let purchase;

const permissions = {
  cuenta: ["customer", "seller", "admin"],
  checkout: ["customer"],
  pedidos: ["customer"],
  comprobante: ["customer", "seller", "admin"],
  admin: ["admin"],
  vendedor: ["seller", "admin"]
};
const orderPages = new Set(["pedidos", "comprobante", "admin", "vendedor"]);

// Cada ruta devuelve el HTML de su vista; las rutas con identificador lo reciben como argumento.
const pages = {
  inicio: home,
  armas: () => catalog(),
  pieza: id => {
    const item = items.find(product => product.id === id);
    return item ? productDetail(item, user?.role === "admin") : null;
  },
  carrito: () => cartPage(store.cart),
  checkout: () => checkout(store.cart, user),
  pedidos: () => ordersPage(orders),
  comprobante: id => receipt(orders.find(order => order.id === id), user.role),
  admin: () => adminPage(orders),
  vendedor: () => adminPage(orders, true),
  login: () => user ? accountPage(user) : accessPage(false),
  registro: () => user ? accountPage(user) : accessPage(true),
  cuenta: () => accountPage(user),
  nosotros: about,
  ayuda: help
};

function generateUUID() {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, c => {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

function currentRoute() {
  const [page, id] = (location.hash.slice(1) || "inicio").split("/");
  if (page === "gta") return ["armas", "gta"];
  if (page === "catalogo") return ["armas", "valorant"];
  return [page, id];
}

function render(focus = false) {
  const [page, id] = currentRoute();
  const allowed = Object.hasOwn(permissions, page) ? permissions[page] : null;

  let html;

  if (allowed && !user) {
    returnTo = location.hash;
    html = loginRequired();
  } else if (allowed && !allowed.includes(user.role)) {
    html = accessDenied();
  } else if (orderPages.has(page) && ordersError) {
    html = head("Pedidos / Servicio", "No se pudieron cargar los pedidos", "Vuelve a abrir esta página para intentarlo otra vez.");
  } else {
    html = Object.hasOwn(pages, page) ? pages[page](id) : null;
  }

  main.innerHTML = html ??
    head("Navegación", "Página no encontrada", "Usa la navegación para continuar.") +
      '<a class="button primary" href="#inicio">Volver al inicio →</a>';
  count.textContent = store.count;
  sessionLabel.textContent = user ? `Sesión activa / ${roleNames[user.role]}` : "Estado / Visitante";

  for (const element of document.querySelectorAll("[data-guest]")) element.hidden = Boolean(user);
  for (const element of document.querySelectorAll("[data-signed]")) element.hidden = !user;
  for (const element of document.querySelectorAll("[data-role]")) {
    element.hidden = user?.role !== element.dataset.role;
  }

  const active = { pieza: "armas", checkout: "carrito" }[page] ?? page;
  for (const link of document.querySelectorAll("[data-nav]")) {
    if (link.dataset.nav === active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  mountCatalog(main, page === "armas" ? id : undefined);
  document.title = `Ammu-Nation · ${main.querySelector("h1").textContent.trim()}`;

  if (focus) {
    window.scrollTo(0, 0);
    main.focus({ preventScroll: true });
  }
}

// Descarta respuestas de páginas abandonadas y aplica los permisos antes de pedir datos.
async function openPage(focus = false) {
  const version = ++routeVersion;
  const [page, id] = currentRoute();
  ordersError = "";

  if (page === "comprobante" && id && user) {
    main.innerHTML = head("Pedidos / Servicio", "Cargando comprobante", "Consultando pedido…");
    try {
      const result = await request(`orders/${encodeURIComponent(id)}`);
      if (version !== routeVersion) return;
      // Si la factura no estaba en la lista local, la añadimos para renderizarla
      const existingIdx = orders.findIndex(o => o.id === result.order.id);
      if (existingIdx >= 0) {
        orders[existingIdx] = result.order;
      } else {
        orders.push(result.order);
      }
    } catch (error) {
      if (version !== routeVersion) return;
      if (error.status === 401) user = null;
      else ordersError = error.message;
    }
  } else if (orderPages.has(page) && user && permissions[page].includes(user.role)) {
    main.innerHTML = head("Pedidos / Servicio", "Cargando pedidos", "Consultando tu cuenta…");

    try {
      const result = await request("orders");
      if (version !== routeVersion) return;
      orders = result.orders;
    } catch (error) {
      if (version !== routeVersion) return;
      orders = [];
      if (error.status === 401) user = null;
      else ordersError = error.message;
    }
  }

  if (user && user.role !== "customer" && store.count > 0) {
    store.clear();
  }

  render(focus);

  if ((page === "admin" && user?.role === "admin") || (page === "vendedor" && user?.role === "seller")) {
    setupAdminWeaponForm();
    if (user?.role === "admin") {
      renderAdminWeaponsList();
    }
  }
}

function renderAdminWeaponsList() {
  const container = document.querySelector("#admin-weapons-list");
  if (!container) return;

  if (!items.length) {
    container.innerHTML = "<p>No hay armas registradas en el catálogo.</p>";
    return;
  }

  container.innerHTML = `
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Imagen</th>
            <th>Nombre</th>
            <th>Colección</th>
            <th>Tipo</th>
            <th>Precio</th>
            <th>Acción</th>
          </tr>
        </thead>
        <tbody>
          ${items.map(item => `
            <tr>
              <td><img src="${escapeText(item.image)}" alt="" style="height:36px; max-width:65px; object-fit:contain;"></td>
              <td><strong>${escapeText(item.name)}</strong></td>
              <td><span class="mono" style="font-size:0.75rem; color:${item.collection === 'gta' ? '#a1d995' : '#ff5e78'};">${item.collection === 'gta' ? 'Arma Real' : 'Valorant'}</span></td>
              <td>${escapeText(item.type)}</td>
              <td><strong>$${Number(item.price).toFixed(2)}</strong></td>
              <td>
                <button class="button danger-btn" type="button" data-delete-weapon="${escapeText(item.id)}" style="padding: 4px 10px; font-size: 0.78rem; background: #7a1b1b; color: #fff; border-color: #d95b53;">
                  🗑 Eliminar
                </button>
              </td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
  `;
}

let uploadedImageData = null;

async function setupAdminWeaponForm() {
  const fileInput = document.querySelector("#weapon-file-input");
  const select = document.querySelector("#weapon-image-select");
  const preview = document.querySelector("#preview-img");
  const label = document.querySelector("#preview-label");
  if (!preview) return;

  uploadedImageData = null;

  if (fileInput) {
    fileInput.addEventListener("change", () => {
      const file = fileInput.files?.[0];
      if (!file) return;

      if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
        alert("Formato no permitido. Usa únicamente imágenes PNG, JPG o WebP.");
        fileInput.value = "";
        return;
      }

      if (file.size > 4 * 1024 * 1024) {
        alert("La imagen seleccionada no debe superar los 4 MB.");
        fileInput.value = "";
        return;
      }

      const reader = new FileReader();
      reader.onload = (e) => {
        uploadedImageData = e.target.result;
        preview.src = uploadedImageData;
        preview.style.display = "block";
        label.textContent = `Archivo: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
        if (select) select.value = "";
      };
      reader.readAsDataURL(file);
    });
  }

  if (select) {
    try {
      const data = await request("admin/armas-disponibles");
      select.innerHTML = '<option value="">-- Elige una imagen del arsenal pre-cargado --</option>' +
        data.images.map(img => `<option value="${escapeText(img)}">${escapeText(img)}</option>`).join("");
      
      select.addEventListener("change", () => {
        const val = select.value;
        if (val) {
          uploadedImageData = null;
          if (fileInput) fileInput.value = "";
          preview.src = `/static/armas/${val}`;
          preview.style.display = "block";
          label.textContent = `Arsenal: ${val}`;
        } else if (!uploadedImageData) {
          preview.src = "/static/armas/placeholder.svg";
          label.textContent = "Selecciona un archivo o imagen para previsualizar";
        }
      });
    } catch (e) {
      select.innerHTML = '<option value="">Arsenal pre-cargado no disponible</option>';
    }
  }
}

function announce(message) {
  status.textContent = message;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    status.textContent = "";
  }, 3000);
}

function go(hash) {
  if (location.hash === hash) openPage(true);
  else location.hash = hash;
}

document.addEventListener("click", async event => {
  const button = event.target.closest("button");
  if (!button) return;

  const deleteWeaponId = button.dataset.deleteWeapon;
  if (deleteWeaponId) {
    if (!confirm("¿Seguro que deseas eliminar esta arma del catálogo de Ammu-Nation?")) return;
    button.disabled = true;
    try {
      await request(`admin/productos/${encodeURIComponent(deleteWeaponId)}`, "DELETE");
      announce("Arma eliminada del catálogo.");
      // Recargar catálogo actualizado
      const catalogData = await request("catalog");
      setCatalog(catalogData.items);
      openPage(true);
    } catch (err) {
      announce(err.message);
      button.disabled = false;
    }
    return;
  }

  const { add, change, id, logout } = button.dataset;

  if (logout !== undefined) {
    button.disabled = true;

    try {
      await request("logout", "POST");
      user = null;
      orders = [];
      returnTo = "";
      store.clear();
      count.textContent = 0;
      go("#inicio");
      announce("Sesión cerrada.");
    } catch (error) {
      announce(error.message);
    } finally {
      button.disabled = false;
    }
  } else if (add || change) {
    const updated = store.changeQuantity(add ?? id, add ? 1 : Number(change));
    count.textContent = store.count;

    if (change && updated) {
      render();
      (
        main.querySelector(`[data-change="${change}"][data-id="${id}"]`) ??
        main.querySelector("button, a") ??
        main
      ).focus();
    }

    announce(
      updated
        ? add
          ? "Artículo añadido al carrito."
          : "Carrito actualizado."
        : "La cantidad seleccionada no está disponible."
    );
  }
});

main.addEventListener("submit", async event => {
  const form = event.target;
  if (!form.matches("[data-auth], #checkout-form, [data-order], #add-weapon-form")) return;

  event.preventDefault();
  const button = form.querySelector('button[type="submit"]');
  if (button.disabled || !form.checkValidity()) return;

  button.disabled = true;
  const data = Object.fromEntries(new FormData(form));
  const errorMessage = form.querySelector(".form-error");

  if (errorMessage) errorMessage.textContent = "";

  try {
    if (form.id === "add-weapon-form") {
      if (uploadedImageData) {
        data.imagen_data = uploadedImageData;
      }
      if (!data.imagen && !data.imagen_data) {
        throw new Error("Debes subir una imagen desde tus documentos o seleccionar una del arsenal.");
      }
      const res = await request("admin/productos", "POST", data);
      announce("¡Arma agregada al catálogo con éxito!");
      form.reset();
      uploadedImageData = null;
      // Recargar catálogo actualizado
      const catalogData = await request("catalog");
      setCatalog(catalogData.items);
      go("#armas");
    } else if (form.dataset.auth) {
      user = (await request(form.dataset.auth, "POST", data)).user;
      if (user.role !== "customer") {
        store.clear();
        count.textContent = 0;
      }
      const destination = returnTo || "#cuenta";
      returnTo = "";
      go(destination);
      announce("Sesión iniciada.");
    } else if (form.id === "checkout-form") {
      const lines = store.cart.map(({ id, quantity }) => ({ id, quantity }));
      const fingerprint = JSON.stringify([user.id, lines]);

      // Reutiliza la clave si la confirmación falla después de llegar al servidor.
      if (purchase?.fingerprint !== fingerprint) purchase = { fingerprint, key: generateUUID() };
      const { order } = await request("orders", "POST", { lines, key: purchase.key });
      if (purchase?.fingerprint !== fingerprint) return;
      purchase = null;
      store.removePurchased(lines);
      go(`#comprobante/${order.id}`);
    } else {
      const id = form.dataset.order;
      const { order } = await request(`orders/${encodeURIComponent(id)}`, "PATCH", data);
      orders = orders.map(entry => entry.id === id ? order : entry);

      if (form.isConnected) {
        render();
        (main.querySelector(`[data-order="${id}"] button`) ?? main).focus();
      }

      announce("Estado del pedido actualizado.");
    }
  } catch (error) {
    if (error.status === 401 && !form.dataset.auth) {
      user = null;
      orders = [];
      openPage(true);
    }
    if (errorMessage?.isConnected) errorMessage.textContent = error.message;
    else announce(error.message);
  } finally {
    button.disabled = false;
  }
});

document.querySelector("#skip").addEventListener("click", event => {
  event.preventDefault();
  main.focus();
});

try {
  user = (await request("session")).user;
} catch (error) {
  announce(error.message);
}

window.addEventListener("hashchange", () => openPage(true));
openPage();
