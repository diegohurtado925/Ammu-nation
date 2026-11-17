import json
from pathlib import Path

from db.connection import get_db_connection


COLUMNS = {
    "productos": {
        "catalogo_codigo": "VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NULL UNIQUE",
        "clasificacion": "ENUM('gta', 'valorant') NULL",
        "tipo": "VARCHAR(50) NULL",
    },
    "facturas": {
        "estado": "ENUM('Confirmado', 'Completado', 'Cancelado') NOT NULL DEFAULT 'Confirmado'",
        "clave_checkout": "CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NULL",
    },
}

SEED_PASSWORDS = {
    "admin": "pbkdf2:sha256:1000000$NxmhHVXA8eh2Qnw9$790f91d1dc8e4c3ae203d6c963dbb9a90027068749b0d5f4bbb2ec16a7f67c63",
    "vendedor1": "pbkdf2:sha256:1000000$EcY02NPUTXToZVds$464b1520de63c0548126c9accd068a09e3c80002650146dfd9e657991d059cfe",
    "comprador1": "pbkdf2:sha256:1000000$rdqjQW9XEBmHjfa5$78c3aac4487b6b2525bfae72bb4296132568d32d53d53ecd31d246c671fc4257",
    "comprador2": "pbkdf2:sha256:1000000$Xbx5Mkbmd1qlqTip$5cb690fcf7da7cc156c21306fee82008cdae2734741a9d21ab2ca18064a3a19b",
}


def migrate():
    seed = json.loads(Path(__file__).with_name("catalogo.json").read_text(encoding="utf-8"))
    with get_db_connection() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT GET_LOCK('ammunation_catalogo_v1', 15) AS acquired")
        if cursor.fetchone()["acquired"] != 1:
            raise RuntimeError("Hay otra migración en ejecución.")
        try:
            cursor.execute(
                """SELECT TABLE_NAME AS tabla, COLUMN_NAME AS columna
                   FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = DATABASE()"""
            )
            installed = {(row["tabla"], row["columna"]) for row in cursor.fetchall()}
            for table, columns in COLUMNS.items():
                for column, definition in columns.items():
                    if (table, column) not in installed:
                        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

            cursor.execute("SHOW INDEX FROM facturas WHERE Key_name = 'uq_checkout_comprador'")
            if not cursor.fetchone():
                cursor.execute(
                    """ALTER TABLE facturas ADD UNIQUE KEY uq_checkout_comprador
                       (comprador_id, clave_checkout)"""
                )

            cursor.execute(
                """SELECT id FROM usuarios WHERE rol = 'vendedor'
                   ORDER BY (username = 'vendedor1') DESC, id LIMIT 1"""
            )
            seller = cursor.fetchone()
            if seller is None:
                raise RuntimeError("Crea al menos un usuario vendedor antes de cargar el catálogo.")

            connection.begin()
            try:
                # Actualizar los hashes de los usuarios semilla (por ejemplo, si fueron creados con scrypt antiguo)
                for uname, pwd_hash in SEED_PASSWORDS.items():
                    cursor.execute(
                        "UPDATE usuarios SET password_hash = %s WHERE username = %s",
                        (pwd_hash, uname),
                    )
                # Asegurar que las facturas semilla sean visibles en Mis pedidos y para pruebas de IDOR
                cursor.execute(
                    "UPDATE facturas SET clave_checkout = '00000000-0000-4000-8000-000000000001' WHERE numero_factura = 'INV-2026-0001' AND clave_checkout IS NULL"
                )
                cursor.execute(
                    "UPDATE facturas SET clave_checkout = '00000000-0000-4000-8000-000000000002' WHERE numero_factura = 'INV-2026-0002' AND clave_checkout IS NULL"
                )
                # Reemplazar las armas antiguas de GTA para que el catálogo use las nuevas armas reales
                cursor.execute("DELETE FROM productos WHERE clasificacion = 'gta' AND id NOT IN (SELECT producto_id FROM detalle_facturas)")
                for item in seed:
                    cursor.execute(
                        """INSERT INTO productos
                           (vendedor_id, catalogo_codigo, nombre, descripcion, precio,
                            clasificacion, tipo, imagen)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                           ON DUPLICATE KEY UPDATE catalogo_codigo = productos.catalogo_codigo,
                           nombre = VALUES(nombre), descripcion = VALUES(descripcion),
                           precio = VALUES(precio), tipo = VALUES(tipo), imagen = VALUES(imagen)""",
                        (seller["id"], item["codigo"], item["nombre"], item["descripcion"],
                         item["precio"], item["clasificacion"], item["tipo"], item["imagen"]),
                    )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
            cursor.execute(
                """SELECT clasificacion, COUNT(*) AS total FROM productos
                   WHERE catalogo_codigo IS NOT NULL AND clasificacion IS NOT NULL
                   GROUP BY clasificacion"""
            )
            for row in cursor.fetchall():
                print(f"{row['clasificacion']}: {row['total']}")
        finally:
            cursor.execute("SELECT RELEASE_LOCK('ammunation_catalogo_v1')")


if __name__ == "__main__":
    migrate()
