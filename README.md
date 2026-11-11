# Ammu-Nation

Tienda simulada de armas reales y artículos de **Valorant**. El frontend usa HTML, CSS y JavaScript nativo. Flask sirve la interfaz y la API en el mismo origen. PyMySQL conecta con la base `ammunation_db` del repositorio.

## Configuración local

1. Instala Python 3.12 o compatible. Desde la raíz del repositorio:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   Copy-Item .env.example .env
   ```

2. Edita `.env` con las credenciales de MySQL y una clave aleatoria para `SECRET_KEY`. Para generar la clave, puedes usar:

   ```powershell
   .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
   ```

3. Si ya tienes la base `ammunation_db`, usa sus credenciales, host y puerto y pasa al paso 4. Si necesitas una base local nueva, completa también `MYSQL_ROOT_PASSWORD`, abre Docker Desktop y levanta MySQL:

   ```powershell
   docker compose up -d mysql
   docker compose logs mysql
   ```

   El Compose usa MySQL 8.4 y publica el puerto `3307` solo en loopback. El script inicial corre al crear un volumen vacío. **En una base existente, no ejecutes `db/schema.sql`: contiene instrucciones DROP TABLE.**

4. Con MySQL listo, agrega las columnas del catálogo y la carga inicial:

   ```powershell
   .\.venv\Scripts\python.exe -m db.migrate
   ```

   La migración es repetible. Conserva usuarios, productos y facturas existentes; actualiza la imagen de los productos digitales según `db/catalogo.json`. Si faltan los 12 productos digitales, los carga desde ese archivo y los asigna al usuario `vendedor1` o al primer vendedor existente. Ejecuta la migración con una cuenta que pueda alterar el esquema.

5. Inicia Flask y abre [http://127.0.0.1:5000](http://127.0.0.1:5000).

   ```powershell
   .\.venv\Scripts\python.exe -m flask --app app run
   ```

## Probar el flujo

1. En **Armas**, verifica las colecciones de armas reales y Valorant.
2. Registra un comprador o usa una cuenta que ya exista en la base. El registro siempre asigna el rol comprador.
3. Añade dos **Vandal** y una **Carabina especial**. El pedido simulado suma **$940.00 USD** con los precios de la carga inicial.
4. Revisa **Mis pedidos** con el comprador. Inicia sesión con un vendedor o administrador para actualizar el estado desde el panel correspondiente.

En una base nueva puedes usar los usuarios de prueba de `db/schema.sql`. Los hashes de esa semilla corresponden a las contraseñas indicadas en sus comentarios. Si tu base ya se inicializó con los hashes anteriores y necesitas recuperar el acceso de un usuario, puedes actualizar su contraseña desde la terminal:

```powershell
.\.venv\Scripts\python.exe -m db.reset_password vendedor1
```

El comando pide la contraseña sin mostrarla y solo actualiza la cuenta indicada.

## Pruebas

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Las pruebas de API sustituyen la conexión de MySQL para verificar el contrato, los permisos y el cálculo de la factura. Para comprobar el SQL contra MySQL, usa el recorrido anterior tras aplicar la migración.

## Datos y comportamiento

- `productos` suministra nombre, descripción, precio, clasificación, tipo e imagen. Las filas con un código de catálogo y clasificación de armas reales o Valorant son las que aparecen en la tienda.
- `usuarios` almacena las cuentas y roles. El inicio de sesión usa el nombre de usuario y comprueba el hash guardado con Werkzeug; el correo se solicita al crear una cuenta.
- `facturas` y `detalle_facturas` guardan el pedido simulado en una transacción, con los precios de MySQL al confirmar. Los reintentos del comprador con la misma clave devuelven la factura original.
- Los productos y facturas de muestra del esquema anterior siguen en la base. El historial web lista las facturas generadas por el checkout digital. Cada comprador ve solo las suyas.
- Los pedidos representan una simulación. No hay cobros, envíos ni cambios de stock por el checkout.
- `web/src/pages/` contiene las vistas. `web/src/state/` mantiene el carrito y las llamadas HTTP. `web/armas/` contiene las ilustraciones que referencia MySQL.
