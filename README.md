# Ammu-Nation

Aplicación web de comercio electrónico simulado orientada a la venta de armas reales/temáticas y artículos de **Valorant**, desarrollada **con fines académicos** para demostrar el despliegue seguro de una aplicación en servidor Linux y la implementación de vulnerabilidades controladas para auditoría y pruebas de penetración.

---

## Tabla de contenidos

1. [Descripción del proyecto y roles del sistema](#1-descripción-del-proyecto-y-roles-del-sistema)
2. [Arquitectura completa](#2-arquitectura-completa)
3. [Guía de instalación y despliegue paso a paso](#3-guía-de-instalación-y-despliegue-paso-a-paso)
4. [Configuración local (entorno de desarrollo)](#4-configuración-local-entorno-de-desarrollo)
5. [Usuarios y credenciales de prueba](#5-usuarios-y-credenciales-de-prueba)
6. [Vulnerabilidades implementadas](#6-vulnerabilidades-implementadas)
7. [Flujo de trabajo en GitHub utilizado](#7-flujo-de-trabajo-en-github-utilizado)
8. [Pruebas y comportamiento del sistema](#8-pruebas-y-comportamiento-del-sistema)

---

## 1. Descripción del proyecto y roles del sistema

**Ammu-Nation** simula una tienda en línea con catálogo de armas reales y colección de **Valorant**. El frontend está construido con HTML, CSS y JavaScript nativo, servido en el mismo origen que la API REST desarrollada en **Flask**. Los datos de usuarios, catálogo de productos y facturación simulada se almacenan en **MariaDB / MySQL**.

### Roles del sistema

| Rol en BD (`usuarios.rol`) | Rol en API | Permisos y capacidades |
| :--- | :--- | :--- |
| `comprador` | `customer` | Explorar el catálogo (`GET /api/catalog`), gestionar el carrito, confirmar pedidos simulados (`POST /api/orders`), consultar sus propias facturas (`GET /api/orders`) y registrarse libremente (`POST /api/register`). |
| `vendedor` | `seller` | Consultar todos los pedidos (`GET /api/orders`), cambiar el estado de pedidos `Confirmado` a `Completado` (`PATCH /api/orders/<number>`), listar imágenes disponibles (`GET /api/admin/armas-disponibles`) y agregar nuevas armas al catálogo (`POST /api/admin/productos`). |
| `administrador` | `admin` | Todos los permisos de vendedor, además de poder cambiar pedidos a cualquier estado (`Confirmado`, `Completado`, `Cancelado`) y eliminar armas del catálogo (`DELETE /api/admin/productos/<codigo>`). |

---

## 2. Arquitectura completa

### Tecnologías utilizadas
- **Frontend:** HTML5, CSS3 y JavaScript nativo (ES Modules en `web/src/`).
- **Backend:** Python 3.12+, **Flask 3.1.0**, **Gunicorn** (1 worker, 4 threads), **PyMySQL 1.1.1** (driver/conector Python hacia MySQL/MariaDB), **Werkzeug** (`pbkdf2:sha256` para hash de contraseñas), `python-dotenv 1.0.1` y `cryptography 44.0.0`.
- **Base de datos:** **MySQL 8.4** ejecutándose en contenedor Docker (`compose.yaml`) con volumen persistente y puerto enlazado únicamente a `127.0.0.1`, tanto en el despliegue sobre Ubuntu Server como en desarrollo local.
- **Servidor web, red y servicios:** **Nginx** como proxy inverso con TLS/HTTPS autofirmado, cabeceras de seguridad y *rate limiting* (`limit_req_zone`), **Systemd** (`ammunation.service`), **UFW** (firewall) y **vsftpd** (servicio FTP).

### Base de datos (`ammunation_db`)
Definida en `db/schema.sql` sobre el motor `InnoDB` (`utf8mb4_unicode_ci`):
1. **`usuarios`**: Cuentas de usuario (`id`, `username`, `email`, `password_hash`, `rol`, `creado_en`).
2. **`productos`**: Catálogo de armas (`id`, `vendedor_id`, `catalogo_codigo`, `nombre`, `descripcion`, `precio`, `stock`, `imagen`, `clasificacion`, `tipo`, `creado_en`).
3. **`facturas`**: Cabecera de pedidos (`id`, `comprador_id`, `numero_factura`, `total`, `direccion_envio`, `estado`, `clave_checkout`, `fecha_emision`).
4. **`detalle_facturas`**: Líneas de detalle por factura (`id`, `factura_id`, `producto_id`, `cantidad`, `precio_unitario`, `subtotal`).

### Estructura de carpetas

```text
Ammu-nation/
├── app.py                  # Servidor Flask, endpoints REST, autenticación, validación y lógica de negocio
├── config.py               # Configuración de Flask, cookies de sesión y conexión a BD
├── deploy.sh               # Script de despliegue automatizado para Ubuntu Server 22.04/24.04 LTS
├── compose.yaml            # Contenedor MySQL 8.4 para entorno local
├── requirements.txt        # Dependencias Python
├── db/
│   ├── schema.sql          # Creación de tablas y datos semilla (usuarios, productos, facturas)
│   ├── migrate.py          # Migración idempotente del catálogo desde catalogo.json
│   ├── catalogo.json       # Definición inicial de armas reales y Valorant
│   ├── connection.py       # Factoría de conexión PyMySQL
│   └── reset_password.py   # Utilidad CLI para restablecer contraseñas
├── tests/
│   └── test_api.py         # Pruebas unitarias de API, permisos y facturación
└── web/
    ├── index.html          # Punto de entrada SPA
    ├── Assets/             # Recursos gráficos generales (logo oficial)
    ├── armas/              # Imágenes SVG/PNG/JPG del catálogo
    └── src/
        ├── main.js         # Enrutamiento y ciclo de vida del frontend
        ├── components/     # Componentes reutilizables (ui.js)
        ├── pages/          # Vistas (home, catalog, checkout, account, admin, about)
        └── state/          # Estado del carrito (shop.js) y cliente HTTP (api.js)
```

### Diagrama de arquitectura

```mermaid
flowchart LR
    Cliente["Cliente / Navegador<br/>(HTML, CSS, JS Nativo)"] -->|"HTTPS 443/tcp<br/>HTTP 80/tcp -> 301 HTTPS"| Nginx["Nginx Proxy Inverso<br/>TLS Autofirmado + Rate Limit + Headers"]
    Cliente -.->|"FTP 2121/tcp + PASV 40000-40010<br/>(Vulnerabilidad de Servidor)"| vsftpd["vsftpd<br/>/var/ftp/suministros/boveda"]
    Nginx -->|"HTTP 127.0.0.1:5000"| Gunicorn["Gunicorn + Flask (app.py)<br/>Systemd: ammunation.service"]
    Gunicorn -->|"TCP 127.0.0.1:3306<br/>PyMySQL"| MySQL[("Docker: MySQL 8.4<br/>ammunation_db")]
```

---

## 3. Guía de instalación y despliegue paso a paso

### Paso 1: Creación de la Máquina Virtual
1. Crear una máquina virtual con **Ubuntu Server 22.04 LTS** o **24.04 LTS** (recomendado: 2 vCPU, 2 GB RAM, 20 GB de almacenamiento).
2. Configurar el adaptador de red en modo **Puente (Bridged)** o **Host-Only** para permitir la comunicación desde el navegador o herramientas de auditoría en la red del laboratorio.

### Paso 2: Despliegue automatizado en el servidor
Clonar el repositorio dentro de la VM y ejecutar `deploy.sh` con privilegios de administrador:

```bash
git clone <URL_DEL_REPOSITORIO>
cd Ammu-nation
chmod +x deploy.sh
sudo ./deploy.sh
```

### Paso 3: Desglose de la instalación y configuración que realiza el servidor

1. **Instalación de paquetes del sistema:**
   ```bash
   sudo apt-get update -y
   sudo apt-get install -y git python3 python3-pip python3-venv docker.io docker-compose-v2 nginx vsftpd openssl curl ufw
   sudo systemctl enable --now docker
   ```

2. **Entorno virtual Python y variables de entorno:**
   - Se crea `.venv` y se instalan `requirements.txt` junto con `gunicorn`.
   - Se genera `.env` (permisos `600`) con credenciales de BD, `SECRET_KEY` aleatoria (`secrets.token_hex(32)`) y `SESSION_COOKIE_SECURE=1`.

3. **Base de datos MySQL 8.4 en Docker (solo local) y migración:**
   - Se levanta el contenedor `ammunation-mysql` mediante `compose.yaml`, exponiendo el puerto `3306` únicamente en `127.0.0.1` (sin exposición externa), con volumen persistente `ammunation_mysql` e inicialización automática de `db/schema.sql`:
     ```bash
     docker compose --env-file .env up -d --wait
     ```
   - Se ejecuta la migración del catálogo:
     ```bash
     .venv/bin/python -c "from db.migrate import migrate; migrate()"
     ```

4. **Servicio Systemd (`ammunation.service`):**
   - Se crea `/etc/systemd/system/ammunation.service` ejecutando Gunicorn ligado únicamente a loopback (`127.0.0.1:5000`) con 1 worker y 4 hilos (`--workers 1 --threads 4`) para compartir el estado del *rate limiting* en memoria.

5. **Servicio FTP (`vsftpd`):**
   - Configurado en el puerto `2121/tcp` (modo pasivo `40000:40010/tcp`), enjaulado (`chroot_local_user=YES`) en `/var/ftp/suministros/boveda`.
   - Cuenta dedicada `suministros` con shell restringido `/usr/local/bin/ftponly` y bloqueada en SSH (`DenyUsers suministros`).

6. **Servidor Web Nginx (HTTPS + Endurecimiento):**
   - Genera certificado TLS autofirmado en `/etc/nginx/ssl/ammunation.{crt,key}` (TLS 1.2 / 1.3).
   - Redirige todo el tráfico HTTP (`80/tcp`) hacia HTTPS (`443/tcp`).
   - Oculta la versión del servidor (`server_tokens off`, `proxy_hide_header Server`), aplica cabeceras de seguridad (`Strict-Transport-Security`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`), bloquea métodos HTTP innecesarios (solo permite `GET`, `HEAD`, `POST`, `PATCH`, `DELETE`) y aplica *rate limiting* (`5r/m`, `burst=5`) en `/api/login` y `/api/register`.

7. **Firewall (UFW) y endurecimiento SSH:**
   - Se desactiva `PermitRootLogin` y `DebianBanner` en `/etc/ssh/sshd_config`.
   - Reglas configuradas en UFW (`sudo ufw status`):

     | Puerto / Protocolo | Acción UFW | Servicio / Propósito | Visibilidad en `nmap` externo |
     | :--- | :--- | :--- | :--- |
     | `22/tcp` | `DENY` | SSH (desactivado hacia el exterior) | Cerrado / Filtrado |
     | `80/tcp` | `ALLOW` | Nginx HTTP (redirige a HTTPS) | **Abierto** |
     | `443/tcp` | `ALLOW` | Nginx HTTPS (aplicación web) | **Abierto** |
     | `2121/tcp` | `ALLOW` | Servicio FTP (`vsftpd`) | **Abierto** |
     | `40000:40010/tcp` | `ALLOW` | Rango pasivo para transferencia de datos FTP | No visible en reposo (solo activo durante transferencias) |

   > **Nota:** Al ejecutar `sudo ufw status` dentro del servidor se listan las 5 reglas anteriores, pero al escanear desde el exterior con `nmap` únicamente aparecerán abiertos los puertos **`80`**, **`443`** y **`2121`**.

---

## 4. Configuración local (entorno de desarrollo)

1. Instala Python 3.12 o compatible. Desde la raíz del repositorio:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   Copy-Item .env.example .env
   ```

2. Edita `.env` con las credenciales de MySQL y una clave aleatoria para `SECRET_KEY`:

   ```powershell
   .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
   ```

3. Si necesitas una base local nueva con Docker Desktop, completa `MYSQL_ROOT_PASSWORD` en `.env` y levanta MySQL:

   ```powershell
   docker compose up -d mysql
   docker compose logs mysql
   ```

   El Compose usa MySQL 8.4 y publica el puerto `3307` solo en loopback. **En una base existente, no ejecutes `db/schema.sql`: contiene instrucciones `DROP TABLE`.**

4. Aplica la migración del catálogo:

   ```powershell
   .\.venv\Scripts\python.exe -m db.migrate
   ```

5. Inicia Flask y abre [http://127.0.0.1:5000](http://127.0.0.1:5000):

   ```powershell
   .\.venv\Scripts\python.exe -m flask --app app run
   ```

---

## 5. Usuarios y credenciales de prueba

### Usuarios de la aplicación web (`db/schema.sql`)

| Usuario | Contraseña | Rol | Correo |
| :--- | :--- | :--- | :--- |
| `admin` | `Admin2026!` | `administrador` | `admin@ammunation.com` |
| `vendedor1` | `Vendedor2026!` | `vendedor` | `vendedor1@ammunation.com` |
| `comprador1` | `Comprador2026!` | `comprador` | `comprador1@ammunation.com` |
| `comprador2` | `Comprador2026!` | `comprador` | `comprador2@ammunation.com` |

Si necesitas restablecer la contraseña de un usuario en una base existente:

```powershell
.\.venv\Scripts\python.exe -m db.reset_password vendedor1
```

### Cuenta de servicio FTP (infraestructura)

| Servicio | Puerto | Usuario | Contraseña | Directorio raíz |
| :--- | :--- | :--- | :--- | :--- |
| `vsftpd` | `2121/tcp` | `suministros` | `losers1` | `/var/ftp/suministros/boveda` |

---

## 6. Vulnerabilidades implementadas

El entorno cuenta con **dos vulnerabilidades controladas** (una a nivel de aplicación y otra a nivel de servidor), mientras el resto de controles (CSRF mediante validación de `Origin`/`Referer` + JSON estricto, cookies `HttpOnly`/`SameSite=Strict`/`Secure`, *rate limiting*, CSP y validación de *magic bytes* en carga de imágenes) permanecen endurecidos:

1. **IDOR (Insecure Direct Object Reference) en consulta de facturas — *Aplicación***
   - **Ubicación:** `app.py`, función `get_order(number)` en `GET /api/orders/<number>`.
   - **Cómo se introdujo:** Aunque el endpoint valida que exista una sesión activa (`if not user: return fail(..., 401)`), ejecuta la consulta `order_views("f.numero_factura = %s", (number,), require_checkout_key=False)` omitiendo intencionalmente comprobar la propiedad de la factura (`AND f.comprador_id = user["id"]`).
   - **Explotación / Impacto:** Un usuario autenticado con rol `comprador` (ej. `comprador1`) puede consultar facturas pertenecientes a otros clientes (ej. `GET /api/orders/INV-2026-0002`, de `comprador2`), accediendo a nombre de usuario, correo, dirección de envío y detalle de productos.

2. **Servicio FTP expuesto con credenciales débiles y pista en `/robots.txt` — *Servidor***
   - **Ubicación:**
     - `app.py`, ruta `GET /robots.txt`: expone el comentario `# Logística interna: usar cuenta 'suministros' para sincronización de manifiestos.`
     - `deploy.sh`, sección `[6/8]`: configura `vsftpd` escuchando en `2121/tcp` (abierto en UFW) con el usuario `suministros` y la contraseña débil `losers1`.
   - **Cómo se introdujo:** Se habilitó un servicio FTP innecesario accesible desde la red, se filtró el identificador de la cuenta en `/robots.txt` y se asignó una contraseña presente en diccionarios comunes (como `rockyou.txt`).
   - **Explotación / Impacto:** Durante la fase de reconocimiento, al inspeccionar `/robots.txt` y descubrir el puerto `2121/tcp`, un atacante puede ejecutar un ataque de diccionario contra `vsftpd`, autenticarse como `suministros` y descargar el archivo `proveedores_confidencial.json` con información sensible de proveedores y códigos de acceso.

---

## 7. Flujo de trabajo en GitHub utilizado

El proyecto sigue un flujo de trabajo basado en **Gitflow** con integración mediante **Pull Requests** y mensajes bajo **Conventional Commits** (`feat:`, `fix:`, `chore:`):

- **Ramas principales:**
  - `main`: rama estable de producción (etiquetada con versiones `v1.0`, `v1.0.0`, `v1.1`).
  - `develop`: rama de integración donde convergen las funcionalidades antes de pasar a fase de liberación.
- **Ramas de trabajo:**
  - `feature/*` / `feat/*`: desarrollo de módulos y requerimientos (`feature/setup-inicial`, `feature-FE`, `feature/catalogo-admin-armas`, `feat/vulnerabilidad-idor`).
  - `fix/*`: correcciones específicas (`fix/carga-de-archivos`).
  - `release/*`: estabilización, endurecimiento de seguridad y preparación de versiones (`release/v1.0`, `release/v1.1`, `release/v1.2`).
- **Integración:** Todo cambio se integró mediante **Pull Requests** hacia `develop` y `main`.

---

## 8. Pruebas y comportamiento del sistema

### Probar el flujo funcional
1. En **Armas**, verifica las colecciones de armas reales y **Valorant**.
2. Registra un comprador o inicia sesión con una cuenta existente (el registro público siempre asigna el rol `comprador`).
3. Añade dos **Vandal** y una **Carabina especial**; el pedido simulado suma **$940.00 USD** con los precios de la carga inicial.
4. Revisa **Mis pedidos** con el comprador e inicia sesión con `vendedor1` o `admin` para actualizar el estado desde el panel correspondiente.

### Pruebas unitarias
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
Las pruebas de API sustituyen la conexión de MySQL para verificar el contrato, los permisos y el cálculo de la factura.

### Notas de datos y comportamiento
- `productos` suministra nombre, descripción, precio, clasificación, tipo e imagen.
- `usuarios` almacena las cuentas y roles verificados con Werkzeug (`pbkdf2:sha256`).
- `facturas` y `detalle_facturas` guardan el pedido simulado en una transacción con los precios de BD al confirmar. Los pedidos representan una simulación sin cobros ni envíos reales.
