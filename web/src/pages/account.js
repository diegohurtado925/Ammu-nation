import { escapeText, head } from "../components/ui.js";

export const roleNames = { customer: "Cliente", seller: "Vendedor", admin: "Administrador" };

export function accessPage(register) {
  const title = register ? "Crear cuenta" : "Iniciar sesión";
  const description = register
    ? "Abre una cuenta de cliente y consulta tus pedidos desde tu perfil."
    : "Accede con tu cuenta de cliente, vendedor o administrador.";

  return head("Cuentas / Ammu-Nation", title, description) +
    `<form class="box account-form" data-auth="${register ? "register" : "login"}">
      ${register ? '<label>Nombre<input name="name" autocomplete="name" minlength="2" maxlength="50" required></label>' : ""}
      ${register
        ? '<label>Correo electrónico<input type="email" name="email" autocomplete="email" maxlength="100" required></label>'
        : '<label>Nombre de usuario<input name="username" autocomplete="username" maxlength="50" required></label>'}
      <label>Contraseña<input type="password" name="password" autocomplete="${register ? "new-password" : "current-password"}" ${register ? 'minlength="8"' : ""} maxlength="128" required></label>
      <p class="form-error" role="alert"></p>
      <button class="button primary" type="submit">${title} →</button>
      <a class="text-link block-link" href="#${register ? "login" : "registro"}">${register ? "Ya tengo cuenta" : "Crear una cuenta de cliente"}</a>
    </form>`;
}

export function accountPage(user) {
  return head("Cuenta / Perfil", "Mi cuenta", "Gestiona tu sesión y accede al área que corresponde a tu cuenta.") +
    `<section class="box account-form">
      <h2>${escapeText(user.name)}</h2>
      <p>${escapeText(user.email)}</p>
      <span class="badge">${roleNames[user.role]}</span>
      <div class="actions">
        <a class="button primary" href="#${user.role === "admin" ? "admin" : user.role === "seller" ? "vendedor" : "pedidos"}">
          ${user.role === "customer" ? "Mis pedidos" : "Abrir panel"} →
        </a>
        <button class="button" type="button" data-logout>Cerrar sesión</button>
      </div>
    </section>`;
}

export function loginRequired() {
  return head("Cuenta / Acceso", "Inicia sesión para continuar", "Ingresa con tu cuenta para acceder a esta sección.") +
    `<div class="actions">
      <a class="button primary" href="#login">Iniciar sesión →</a>
      <a class="button" href="#registro">Crear cuenta</a>
    </div>`;
}

export function accessDenied() {
  return head("Cuenta / Permisos", "Acceso restringido", "Tu cuenta no tiene permisos para acceder a esta sección.") +
    '<a class="button" href="#cuenta">Ir a mi cuenta</a>';
}

