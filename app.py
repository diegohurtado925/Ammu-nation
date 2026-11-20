import base64
from collections import defaultdict, deque
import os
import re
import threading
import time
from decimal import Decimal
from urllib.parse import urlparse
from uuid import UUID, uuid4

import pymysql
from flask import Flask, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from db.connection import get_db_connection


app = Flask(__name__, static_folder="web", static_url_path="/static")
app.config.from_object(Config)
roles = {"comprador": "customer", "vendedor": "seller", "administrador": "admin"}
statuses = {"Confirmado", "Completado", "Cancelado"}
catalog_filter = "clasificacion IN ('gta', 'valorant') AND catalogo_codigo IS NOT NULL"
safe_code = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
safe_image = re.compile(r"(?!.*\.\.)[A-Za-z0-9][A-Za-z0-9_.-]*\.(?:svg|png|webp|jpe?g)", re.I)

RATE_LIMIT_WINDOW = 60.0
MAX_AUTH_ATTEMPTS = 5
MAX_ACCOUNT_ATTEMPTS = 10
_auth_attempts = defaultdict(deque)
_auth_lock = threading.Lock()
_dummy_password_hash = generate_password_hash("timing-mitigation-placeholder", method="pbkdf2:sha256")


def _client_ip():
    remote = request.remote_addr or "127.0.0.1"
    # Solo confiar en X-Real-IP cuando proviene del proxy reverso local (Nginx),
    # ignorando X-Forwarded-For para impedir suplantación (IP spoofing).
    if remote in {"127.0.0.1", "::1"}:
        real_ip = request.headers.get("X-Real-IP", "").strip()
        if real_ip:
            return real_ip
    return remote


def _is_rate_limited(bucket_key, max_attempts=MAX_AUTH_ATTEMPTS, window=RATE_LIMIT_WINDOW):
    now = time.monotonic()
    with _auth_lock:
        q = _auth_attempts[bucket_key]
        while q and now - q[0] > window:
            q.popleft()
        return len(q) >= max_attempts


def _record_attempt(bucket_key):
    with _auth_lock:
        _auth_attempts[bucket_key].append(time.monotonic())


def _clear_attempts(bucket_key):
    with _auth_lock:
        _auth_attempts.pop(bucket_key, None)


def _is_valid_raster_image(data: bytes, ext: str) -> bool:
    if ext == "png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if ext == "jpg":
        return data.startswith(b"\xff\xd8\xff")
    if ext == "webp":
        return len(data) >= 12 and data.startswith(b"RIFF") and data[8:12] == b"WEBP"
    return False


def db():
    if "db" not in g:
        g.db = get_db_connection()
    return g.db


@app.teardown_appcontext
def close_db(_error):
    connection = g.pop("db", None)
    if connection:
        connection.close()


def query(sql, args=(), *, one=False):
    with db().cursor() as cursor:
        cursor.execute(sql, args)
        return cursor.fetchone() if one else cursor.fetchall()


def fail(message, status):
    return jsonify(error=message), status


@app.errorhandler(pymysql.MySQLError)
def database_error(error):
    app.logger.error("MySQL: %s - %s", getattr(error, "args", error), error)
    return fail("Error de base de datos: servicio no disponible temporalmente.", 503)


@app.errorhandler(Exception)
def unhandled_error(error):
    app.logger.exception("Error no controlado: %s", error)
    return fail("Error interno del servidor.", 500)


@app.errorhandler(413)
def payload_too_large(_error):
    return fail("La solicitud es demasiado grande.", 413)


@app.before_request
def validate_origin():
    if request.path.startswith("/api/") and request.method in {"POST", "PATCH", "DELETE"}:
        if not app.secret_key:
            return fail("Configura SECRET_KEY antes de iniciar sesión o registrar pedidos.", 503)
        origin = request.headers.get("Origin")
        referer = request.headers.get("Referer")
        if origin:
            parsed_origin = urlparse(origin)
            if parsed_origin.scheme not in {"http", "https"} or parsed_origin.netloc != request.host:
                return fail("Origen o formato no permitido.", 403)
        elif referer:
            parsed_ref = urlparse(referer)
            if parsed_ref.scheme not in {"http", "https"} or parsed_ref.netloc != request.host:
                return fail("Origen o formato no permitido.", 403)
        if not request.is_json:
            return fail("Origen o formato no permitido.", 403)
        if request.method in {"POST", "PATCH"} and not isinstance(request.get_json(silent=True), dict):
            return fail("Datos inválidos.", 400)


@app.after_request
def apply_security_headers(response):
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    if request.path.startswith("/static/armas/") and request.path.lower().endswith(".svg"):
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; sandbox",
        )
    else:
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
        )
    return response


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.get("/robots.txt")
def robots():
    content = (
        "User-agent: *\n"
        "Disallow: /api/admin/\n"
        "# Logística interna: usar cuenta 'suministros' para sincronización de manifiestos.\n"
    )
    return app.response_class(content, mimetype="text/plain")


@app.get("/api/catalog")
def catalog():
    rows = query(
        f"""SELECT catalogo_codigo, nombre, descripcion, precio, clasificacion, tipo, imagen
            FROM productos WHERE {catalog_filter} ORDER BY clasificacion, id"""
    )
    items = [
        {
            "id": row["catalogo_codigo"],
            "name": row["nombre"],
            "description": row["descripcion"] or "",
            "price": float(row["precio"]),
            "collection": row["clasificacion"],
            "type": row["tipo"] or "Sin clasificar",
            "image": f"/static/armas/{row['imagen']}" if safe_image.fullmatch(row["imagen"] or "")
            else "/static/armas/placeholder.svg",
        }
        for row in rows if safe_code.fullmatch(row["catalogo_codigo"])
    ]
    return jsonify(items=items)


def user_view(row):
    return {
        "id": row["id"], "name": row["username"], "email": row["email"], "role": roles[row["rol"]]
    }


def current_user():
    user_id = session.get("user_id")
    if user_id is None:
        return None
    row = query("SELECT id, username, email, rol FROM usuarios WHERE id = %s", (user_id,), one=True)
    return user_view(row) if row else None


@app.get("/api/session")
def session_status():
    return jsonify(user=current_user())


def sign_in(user, status=200):
    session.clear()
    session.permanent = True
    session["user_id"] = user["id"]
    return jsonify(user=user_view(user)), status


@app.post("/api/register")
def register():
    ip_bucket = f"register:{_client_ip()}"
    if _is_rate_limited(ip_bucket):
        return fail("Demasiados intentos de registro. Espera un minuto antes de volver a intentarlo.", 429)
    data = request.get_json()
    name = data.get("name")
    email = data.get("email")
    password = data.get("password")
    if not all(isinstance(value, str) for value in (name, email, password)):
        _record_attempt(ip_bucket)
        return fail("Completa el nombre, el correo y la contraseña.", 400)
    name, email = name.strip(), email.strip().lower()
    if (not 2 <= len(name) <= 50 or len(email) > 100 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email)
            or not 8 <= len(password) <= 128):
        _record_attempt(ip_bucket)
        return fail("Revisa el nombre, el correo y la contraseña de 8 a 128 caracteres.", 400)
    _record_attempt(ip_bucket)
    try:
        with db().cursor() as cursor:
            cursor.execute(
                """INSERT INTO usuarios (username, email, password_hash, rol)
                   VALUES (%s, %s, %s, 'comprador')""",
                (name, email, generate_password_hash(password, method="pbkdf2:sha256")),
            )
            user_id = cursor.lastrowid
    except pymysql.IntegrityError as error:
        if error.args[0] != 1062:
            raise
        return fail("El nombre de usuario o el correo ya están registrados.", 409)
    return sign_in({"id": user_id, "username": name, "email": email, "rol": "comprador"}, 201)


@app.post("/api/login")
def login():
    ip = _client_ip()
    ip_bucket = f"login_ip:{ip}"
    if _is_rate_limited(ip_bucket):
        return fail("Demasiados intentos de inicio de sesión. Espera un minuto antes de volver a intentarlo.", 429)
    data = request.get_json()
    username = data.get("username")
    password = data.get("password")
    if not isinstance(username, str) or not isinstance(password, str) or len(username) > 50 or len(password) > 128:
        _record_attempt(ip_bucket)
        return fail("Usuario o contraseña incorrectos.", 401)
    clean_user = username.strip()
    user_bucket = f"login_user:{ip}:{clean_user.lower()}"
    account_bucket = f"login_account:{clean_user.lower()}"
    if _is_rate_limited(user_bucket) or _is_rate_limited(account_bucket, max_attempts=MAX_ACCOUNT_ATTEMPTS):
        return fail("Demasiados intentos de inicio de sesión. Espera un minuto antes de volver a intentarlo.", 429)
    user = query(
        "SELECT id, username, email, rol, password_hash FROM usuarios WHERE username = %s",
        (clean_user,), one=True,
    )
    if not user:
        check_password_hash(_dummy_password_hash, password)
        _record_attempt(ip_bucket)
        _record_attempt(user_bucket)
        _record_attempt(account_bucket)
        return fail("Usuario o contraseña incorrectos.", 401)
    if not check_password_hash(user["password_hash"], password):
        _record_attempt(ip_bucket)
        _record_attempt(user_bucket)
        _record_attempt(account_bucket)
        return fail("Usuario o contraseña incorrectos.", 401)
    _clear_attempts(ip_bucket)
    _clear_attempts(user_bucket)
    _clear_attempts(account_bucket)
    return sign_in(user)


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(user=None)


def order_views(where, args, *, require_checkout_key=True):
    # Las facturas anteriores al catálogo se conservan. Esta vista usa las creadas por el checkout digital.
    checkout_filter = "f.clave_checkout IS NOT NULL AND " if require_checkout_key else ""
    rows = query(
        f"""SELECT f.numero_factura, f.estado, f.direccion_envio,
                   u.username AS comprador_username, u.email AS comprador_email,
                   UNIX_TIMESTAMP(f.fecha_emision) * 1000 AS fecha_ms,
                   COALESCE(p.catalogo_codigo, CONCAT('item-', p.id)) AS catalogo_codigo,
                   p.nombre, d.precio_unitario, d.cantidad
            FROM facturas f
            JOIN usuarios u ON u.id = f.comprador_id
            JOIN detalle_facturas d ON d.factura_id = f.id
            JOIN productos p ON p.id = d.producto_id
            WHERE {checkout_filter}({where})
            ORDER BY f.id DESC, d.id""",
        args,
    )
    orders = {}
    for row in rows:
        order = orders.setdefault(row["numero_factura"], {
            "id": row["numero_factura"],
            "date": int(row["fecha_ms"]),
            "status": row["estado"],
            "buyer": row.get("comprador_username"),
            "buyerEmail": row.get("comprador_email"),
            "shippingAddress": row.get("direccion_envio"),
            "currency": "USD",
            "lines": [],
        })
        order["lines"].append({
            "id": row["catalogo_codigo"], "name": row["nombre"],
            "price": float(row["precio_unitario"]), "quantity": row["cantidad"],
        })
    return list(orders.values())


@app.get("/api/orders")
def list_orders():
    user = current_user()
    if not user:
        return fail("Inicia sesión para continuar.", 401)
    if user["role"] == "customer":
        return jsonify(orders=order_views("f.comprador_id = %s", (user["id"],)))
    return jsonify(orders=order_views("1 = 1", ()))


def requested_lines(lines):
    if not isinstance(lines, list) or not 1 <= len(lines) <= 50:
        return None
    quantities = {}
    for line in lines:
        if not isinstance(line, dict):
            return None
        code, quantity = line.get("id"), line.get("quantity")
        if (not isinstance(code, str) or not safe_code.fullmatch(code) or code in quantities
                or type(quantity) is not int or not 1 <= quantity <= 9):
            return None
        quantities[code] = quantity
    return quantities


@app.post("/api/orders")
def create_order():
    user = current_user()
    if not user:
        return fail("Inicia sesión para continuar.", 401)
    if user["role"] != "customer":
        return fail("Usa una cuenta de cliente para confirmar el pedido.", 403)

    data = request.get_json()
    try:
        key = str(UUID(data.get("key", "")))
    except (ValueError, TypeError, AttributeError):
        return fail("Falta una clave de confirmación válida.", 400)
    quantities = requested_lines(data.get("lines"))
    if quantities is None:
        return fail("Selecciona artículos y cantidades válidos.", 400)

    connection = db()
    connection.begin()
    try:
        # Serializa los reintentos del mismo comprador y guarda cabecera y líneas juntas.
        query("SELECT id FROM usuarios WHERE id = %s FOR UPDATE", (user["id"],), one=True)
        previous = query(
            "SELECT numero_factura FROM facturas WHERE comprador_id = %s AND clave_checkout = %s FOR UPDATE",
            (user["id"], key), one=True,
        )
        if previous:
            number, status = previous["numero_factura"], 200
        else:
            placeholders = ", ".join(["%s"] * len(quantities))
            products = query(
                f"""SELECT id, catalogo_codigo, precio FROM productos WHERE {catalog_filter}
                    AND catalogo_codigo IN ({placeholders}) LOCK IN SHARE MODE""",
                tuple(quantities),
            )
            if len(products) != len(quantities) or any(product["precio"] < 0 for product in products):
                connection.rollback()
                return fail("Selecciona artículos disponibles de armas reales o Valorant.", 400)
            total = sum(
                (product["precio"] * quantities[product["catalogo_codigo"]] for product in products),
                Decimal("0.00"),
            )
            if total > Decimal("99999999.99"):
                connection.rollback()
                return fail("El total supera el límite admitido.", 400)
            number, status = f"AN-{uuid4().hex[:16].upper()}", 201
            with connection.cursor() as cursor:
                cursor.execute(
                    """INSERT INTO facturas
                       (comprador_id, numero_factura, total, direccion_envio, clave_checkout)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (user["id"], number, total, "Entrega digital simulada", key),
                )
                invoice_id = cursor.lastrowid
                cursor.executemany(
                    """INSERT INTO detalle_facturas
                       (factura_id, producto_id, cantidad, precio_unitario, subtotal)
                       VALUES (%s, %s, %s, %s, %s)""",
                    [(invoice_id, product["id"], quantities[product["catalogo_codigo"]],
                      product["precio"], product["precio"] * quantities[product["catalogo_codigo"]])
                     for product in products],
                )
        connection.commit()
    except Exception:
        connection.rollback()
        raise

    return jsonify(order=order_views("f.numero_factura = %s", (number,))[0]), status


@app.patch("/api/orders/<number>")
def change_status(number):
    user = current_user()
    if not user:
        return fail("Inicia sesión para continuar.", 401)
    if user["role"] not in {"admin", "seller"}:
        return fail("Tu rol no puede gestionar pedidos.", 403)
    status = request.get_json().get("status")
    if not isinstance(status, str) or status not in statuses or (user["role"] == "seller" and status != "Completado"):
        return fail("Tu rol no puede aplicar ese estado.", 403)

    connection = db()
    connection.begin()
    try:
        row = query(
            "SELECT estado FROM facturas WHERE numero_factura = %s AND clave_checkout IS NOT NULL FOR UPDATE",
            (number,), one=True,
        )
        if not row:
            connection.rollback()
            return fail("Pedido no encontrado.", 404)
        if user["role"] == "seller" and row["estado"] != "Confirmado":
            connection.rollback()
            return fail("Solo se pueden completar pedidos confirmados.", 409)
        with connection.cursor() as cursor:
            cursor.execute("UPDATE facturas SET estado = %s WHERE numero_factura = %s", (status, number))
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return jsonify(order=order_views("f.numero_factura = %s", (number,))[0])


@app.get("/api/admin/armas-disponibles")
def available_weapon_images():
    user = current_user()
    if not user or user["role"] not in {"admin", "seller"}:
        return fail("Solo administradores y vendedores pueden consultar las imágenes disponibles.", 403)
    armas_dir = os.path.join(app.root_path, "web", "armas")
    files = [
        f for f in sorted(os.listdir(armas_dir))
        if safe_image.fullmatch(f) and not f.startswith(".")
    ]
    return jsonify(images=files)


@app.post("/api/admin/productos")
def create_product():
    user = current_user()
    if not user or user["role"] not in {"admin", "seller"}:
        return fail("Solo administradores y vendedores pueden agregar armas al catálogo.", 403)

    data = request.get_json()
    nombre = data.get("nombre")
    descripcion = data.get("descripcion", "")
    precio = data.get("precio")
    imagen = data.get("imagen")
    imagen_data = data.get("imagen_data")
    tipo = data.get("tipo", "Armas cortas")
    clasificacion = data.get("clasificacion", "gta")
    stock = data.get("stock", 10)

    if clasificacion not in {"gta", "valorant"}:
        return fail("La procedencia seleccionada no es válida.", 400)

    if not isinstance(nombre, str) or not 2 <= len(nombre.strip()) <= 100:
        return fail("El nombre debe tener entre 2 y 100 caracteres.", 400)

    if not isinstance(descripcion, str) or len(descripcion.strip()) > 1000:
        return fail("La descripción no puede superar los 1000 caracteres.", 400)

    if not isinstance(tipo, str) or not 1 <= len(tipo.strip()) <= 50:
        return fail("La categoría seleccionada no es válida.", 400)
    tipo = tipo.strip()

    try:
        precio_val = Decimal(str(precio)).quantize(Decimal("0.01"))
        if precio_val <= 0 or precio_val > Decimal("99999999.99"):
            return fail("El precio debe ser mayor a 0 y no exceder el límite permitido.", 400)
    except Exception:
        return fail("El precio ingresado no es válido.", 400)

    try:
        stock_val = int(stock)
        if stock_val < 0 or stock_val > 9999:
            stock_val = 10
    except Exception:
        stock_val = 10

    # Procesar imagen cargada desde documentos del usuario (Base64):
    # Solo se permiten formatos rasterizados (PNG, JPG, WebP) verificando su firma binaria (magic bytes)
    # para impedir la inyección de scripts mediante archivos SVG o políglotas.
    if isinstance(imagen_data, str) and imagen_data.startswith("data:image/"):
        match = re.match(r"^data:image\/(png|jpeg|jpg|webp);base64,(.+)$", imagen_data, re.I)
        if not match:
            return fail("Formato de imagen no soportado por seguridad. Usa PNG, JPG o WebP.", 400)
        
        ext_map = {"png": "png", "jpeg": "jpg", "jpg": "jpg", "webp": "webp"}
        ext = ext_map.get(match.group(1).lower(), "png")
        try:
            image_bytes = base64.b64decode(match.group(2), validate=True)
            if len(image_bytes) > 4 * 1024 * 1024:
                return fail("La imagen excede el límite de 4 MB.", 400)
            if not _is_valid_raster_image(image_bytes, ext):
                return fail("El contenido del archivo no coincide con una imagen válida.", 400)
            
            clean_name = re.sub(r"[^a-z0-9]+", "_", nombre.strip().lower()).strip("_")[:20] or "arma"
            imagen = f"doc_{clean_name}_{uuid4().hex[:8]}.{ext}"
            
            armas_dir = os.path.join(app.root_path, "web", "armas")
            os.makedirs(armas_dir, exist_ok=True)
            with open(os.path.join(armas_dir, imagen), "wb") as f:
                f.write(image_bytes)
        except Exception as e:
            app.logger.warning("Error procesando imagen subida: %s", e)
            return fail("Error al procesar la imagen suministrada.", 400)
    elif not isinstance(imagen, str) or not safe_image.fullmatch(imagen):
        return fail("Selecciona una imagen válida del arsenal o sube una desde tus documentos.", 400)
    else:
        armas_dir = os.path.realpath(os.path.join(app.root_path, "web", "armas"))
        candidate = os.path.realpath(os.path.join(armas_dir, imagen))
        if not candidate.startswith(armas_dir + os.sep) or not os.path.isfile(candidate):
            return fail("La imagen seleccionada del arsenal no existe.", 400)

    # Generar un código único para el catálogo a partir del nombre
    base_code = re.sub(r"[^a-z0-9]+", "-", nombre.strip().lower()).strip("-")[:50] or "arma"
    codigo = f"{base_code}-{uuid4().hex[:6]}"

    with db().cursor() as cursor:
        cursor.execute(
            """INSERT INTO productos (vendedor_id, catalogo_codigo, nombre, descripcion, precio, stock, imagen, clasificacion, tipo)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (user["id"], codigo, nombre.strip(), descripcion.strip(), precio_val, stock_val, imagen, clasificacion, tipo)
        )

    return jsonify(
        success=True,
        product={
            "id": codigo,
            "name": nombre.strip(),
            "description": descripcion.strip(),
            "price": float(precio_val),
            "stock": stock_val,
            "collection": clasificacion,
            "type": tipo,
            "image": f"/static/armas/{imagen}"
        }
    ), 201


@app.delete("/api/admin/productos/<codigo>")
def delete_product(codigo):
    user = current_user()
    if not user or user["role"] != "admin":
        return fail("Solo el administrador puede eliminar armas del catálogo.", 403)
    if not safe_code.fullmatch(codigo):
        return fail("El arma no existe en el catálogo.", 404)

    connection = db()
    connection.begin()
    try:
        # Verificar si el producto existe
        prod = query("SELECT id, nombre FROM productos WHERE catalogo_codigo = %s", (codigo,), one=True)
        if not prod:
            connection.rollback()
            return fail("El arma no existe en el catálogo.", 404)

        # Si el producto está en facturas previas, eliminamos el código de catálogo para ocultarlo
        # o borramos si no tiene órdenes vinculadas
        orders_count = query("SELECT COUNT(*) AS c FROM detalle_facturas WHERE producto_id = %s", (prod["id"],), one=True)
        with connection.cursor() as cursor:
            if orders_count and orders_count["c"] > 0:
                # Desactivar del catálogo para mantener integridad referencial de facturas
                cursor.execute(
                    "UPDATE productos SET catalogo_codigo = NULL, clasificacion = NULL WHERE id = %s",
                    (prod["id"],)
                )
            else:
                cursor.execute("DELETE FROM productos WHERE id = %s", (prod["id"],))
        connection.commit()
    except Exception:
        connection.rollback()
        raise

    return jsonify(success=True, message=f"Arma '{prod['nombre']}' eliminada del catálogo.")


@app.get("/api/orders/<number>")
def get_order(number):
    user = current_user()
    if not user:
        return fail("Inicia sesión para continuar.", 401)
    
    # VULNERABILIDAD CONTROLADA (IDOR):
    # Se consulta la factura únicamente por su número/código,
    # omitiendo deliberadamente la validación 'AND comprador_id = user["id"]'.
    orders = order_views("f.numero_factura = %s", (number,), require_checkout_key=False)
    if not orders:
        return fail("Factura no encontrada.", 404)
    return jsonify(order=orders[0])
