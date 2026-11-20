import base64
import unittest
from decimal import Decimal
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pymysql

from app import _auth_attempts, app


class ApiTest(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True, SECRET_KEY="clave-solo-para-pruebas")
        _auth_attempts.clear()
        self.client = app.test_client()

    def test_frontend_and_catalog_from_database(self):
        with self.client.get("/") as response:
            self.assertIn(b"/static/src/main.js", response.data)
        with patch("app.query", return_value=[{
            "catalogo_codigo": "vandal", "nombre": "Vandal", "descripcion": "Rifle del juego",
            "precio": Decimal("290.25"), "clasificacion": "valorant", "tipo": "Rifles",
            "imagen": "vandal.jpg",
        }]) as query:
            item = self.client.get("/api/catalog").json["items"][0]
        self.assertEqual(item["price"], 290.25)
        self.assertEqual(item["image"], "/static/armas/vandal.jpg")
        self.assertIn("FROM productos", query.call_args.args[0])
        with self.client.get(item["image"]) as response:
            self.assertEqual(response.status_code, 200)

    def test_buyer_can_only_list_own_orders(self):
        self.assertEqual(self.client.get("/api/orders").status_code, 401)
        with patch("app.current_user", return_value={"id": 42, "role": "customer"}):
            with patch("app.order_views", return_value=[]) as orders:
                self.assertEqual(self.client.get("/api/orders").json, {"orders": []})
                orders.assert_called_once_with("f.comprador_id = %s", (42,))
            self.assertEqual(self.client.patch("/api/orders/AN-1", json={"status": "Cancelado"}).status_code, 403)

    def test_login_uses_username(self):
        user = {
            "id": 1, "username": "comprador1", "email": "buyer@example.com",
            "rol": "comprador", "password_hash": "hash",
        }
        with patch("app.query", return_value=user) as query:
            with patch("app.check_password_hash", return_value=True):
                response = self.client.post(
                    "/api/login", json={"username": " comprador1 ", "password": "password"}
                )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["user"]["name"], "comprador1")
        self.assertIn("WHERE username = %s", query.call_args.args[0])
        self.assertEqual(query.call_args.args[1], ("comprador1",))

    def test_login_rejects_email_field(self):
        with patch("app.query") as query:
            response = self.client.post(
                "/api/login", json={"email": "buyer@example.com", "password": "password"}
            )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json["error"], "Usuario o contraseña incorrectos.")
        query.assert_not_called()

    def test_checkout_uses_decimal_prices_from_mysql_and_commits_both_rows(self):
        db = MagicMock()
        cursor = db.cursor.return_value.__enter__.return_value
        cursor.lastrowid = 7
        products = [
            {"id": 1, "catalogo_codigo": "vandal", "precio": Decimal("290.25")},
            {"id": 2, "catalogo_codigo": "gta-special-carbine", "precio": Decimal("360.00")},
        ]
        data = {"key": str(uuid4()), "lines": [
            {"id": "vandal", "quantity": 2, "price": 1},
            {"id": "gta-special-carbine", "quantity": 1},
        ]}
        with patch("app.current_user", return_value={"id": 42, "role": "customer"}), patch("app.db", return_value=db):
            with patch("app.query", side_effect=[{"id": 42}, None, products]):
                with patch("app.order_views", return_value=[{"id": "AN-TEST"}]):
                    response = self.client.post("/api/orders", json=data)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(cursor.execute.call_args.args[1][2], Decimal("940.50"))
        self.assertEqual(cursor.executemany.call_args.args[1][0], (7, 1, 2, Decimal("290.25"), Decimal("580.50")))
        db.commit.assert_called_once()

    def test_checkout_rejects_products_outside_catalog(self):
        db = MagicMock()
        data = {"key": str(uuid4()), "lines": [{"id": "old-product", "quantity": 1}]}
        with patch("app.current_user", return_value={"id": 42, "role": "customer"}), patch("app.db", return_value=db):
            with patch("app.query", side_effect=[{"id": 42}, None, []]):
                self.assertEqual(self.client.post("/api/orders", json=data).status_code, 400)
        db.rollback.assert_called_once()
        db.commit.assert_not_called()

    def test_svg_and_spoofed_image_uploads_are_blocked(self):
        svg_payload = base64.b64encode(b"<svg onload=alert(1)></svg>").decode("ascii")
        spoofed_png = base64.b64encode(b"<script>alert(1)</script>").decode("ascii")
        with patch("app.current_user", return_value={"id": 2, "role": "seller"}):
            res_svg = self.client.post("/api/admin/productos", json={
                "nombre": "Arma SVG",
                "precio": "100.00",
                "clasificacion": "gta",
                "imagen_data": f"data:image/svg+xml;base64,{svg_payload}",
            })
            self.assertEqual(res_svg.status_code, 400)
            res_spoof = self.client.post("/api/admin/productos", json={
                "nombre": "Arma Spoof",
                "precio": "100.00",
                "clasificacion": "gta",
                "imagen_data": f"data:image/png;base64,{spoofed_png}",
            })
            self.assertEqual(res_spoof.status_code, 400)

    def test_delete_requires_valid_origin_and_json(self):
        with patch("app.current_user", return_value={"id": 1, "role": "admin"}):
            # Solicitud sin Content-Type JSON es rechazada (protección CSRF)
            res_no_json = self.client.delete("/api/admin/productos/vandal")
            self.assertEqual(res_no_json.status_code, 403)
            # Solicitud desde un Origin externo es rechazada
            res_bad_origin = self.client.delete(
                "/api/admin/productos/vandal",
                json={},
                headers={"Origin": "http://sitio-malicioso.example"},
            )
            self.assertEqual(res_bad_origin.status_code, 403)

    def test_login_rate_limiting_blocks_brute_force(self):
        with patch("app.query", return_value=None):
            for _ in range(5):
                res = self.client.post("/api/login", json={"username": "admin", "password": "wrong"})
                self.assertEqual(res.status_code, 401)
            blocked = self.client.post("/api/login", json={"username": "admin", "password": "wrong"})
            self.assertEqual(blocked.status_code, 429)

    def test_error_handlers_do_not_leak_internal_details(self):
        with patch("app.query", side_effect=pymysql.MySQLError(1054, "Unknown column 'secreto_interno' in 'field list'")):
            res = self.client.get("/api/catalog")
        self.assertEqual(res.status_code, 503)
        self.assertNotIn("secreto_interno", res.json["error"])

    def test_controlled_idor_allows_fetching_order_by_number(self):
        sample_order = [{"id": "INV-2026-0001", "status": "Confirmado", "lines": []}]
        with patch("app.current_user", return_value={"id": 4, "role": "customer"}):
            with patch("app.order_views", return_value=sample_order) as views_mock:
                res = self.client.get("/api/orders/INV-2026-0001")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json["order"]["id"], "INV-2026-0001")
        views_mock.assert_called_once_with("f.numero_factura = %s", ("INV-2026-0001",), require_checkout_key=False)

    def test_xff_spoofing_cannot_bypass_login_rate_limit(self):
        with patch("app.query", return_value=None):
            for idx in range(5):
                res = self.client.post(
                    "/api/login",
                    json={"username": "admin", "password": "wrong"},
                    headers={"X-Forwarded-For": f"10.0.0.{idx + 1}"},
                )
                self.assertEqual(res.status_code, 401)
            blocked = self.client.post(
                "/api/login",
                json={"username": "admin", "password": "wrong"},
                headers={"X-Forwarded-For": "10.0.0.99"},
            )
            self.assertEqual(blocked.status_code, 429)

    def test_security_headers_and_robots_hardening(self):
        with self.client.get("/") as res:
            self.assertEqual(res.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(res.headers.get("X-Frame-Options"), "DENY")
            self.assertIn("default-src 'self'", res.headers.get("Content-Security-Policy", ""))

        with self.client.get("/static/armas/placeholder.svg") as svg_res:
            self.assertEqual(svg_res.status_code, 200)
            self.assertIn("sandbox", svg_res.headers.get("Content-Security-Policy", ""))

        with self.client.get("/robots.txt") as robots_res:
            self.assertEqual(robots_res.status_code, 200)
            self.assertNotIn(b"/boveda/", robots_res.data)
            self.assertNotIn(b"/api/orders/", robots_res.data)

    def test_nonexistent_or_traversal_preset_image_rejected(self):
        with patch("app.current_user", return_value={"id": 1, "role": "admin"}):
            for bad_img in ("no_existe.png", "a..b.png", "../index.html"):
                res = self.client.post("/api/admin/productos", json={
                    "nombre": "Arma Prueba",
                    "precio": "100.00",
                    "clasificacion": "gta",
                    "imagen": bad_img,
                })
                self.assertEqual(res.status_code, 400)


if __name__ == "__main__":
    unittest.main()
