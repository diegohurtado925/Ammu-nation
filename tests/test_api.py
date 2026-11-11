import unittest
from decimal import Decimal
from unittest.mock import MagicMock, patch
from uuid import uuid4

from app import app


class ApiTest(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True, SECRET_KEY="clave-solo-para-pruebas")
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


if __name__ == "__main__":
    unittest.main()
