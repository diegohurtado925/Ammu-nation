import argparse
from getpass import getpass

from werkzeug.security import generate_password_hash

from db.connection import get_db_connection


def main():
    parser = argparse.ArgumentParser(description="Cambia la contraseña de un usuario existente.")
    parser.add_argument("username")
    args = parser.parse_args()
    password = getpass("Nueva contraseña: ")
    if not 8 <= len(password) <= 128 or password != getpass("Repite la contraseña: "):
        parser.error("Las contraseñas deben coincidir y tener entre 8 y 128 caracteres.")

    with get_db_connection() as connection, connection.cursor() as cursor:
        cursor.execute(
            "UPDATE usuarios SET password_hash = %s WHERE username = %s",
            (generate_password_hash(password, method="pbkdf2:sha256"), args.username),
        )
        if cursor.rowcount != 1:
            parser.error("No se encontró el usuario.")
    print("Contraseña actualizada.")


if __name__ == "__main__":
    main()
