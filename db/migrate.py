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
