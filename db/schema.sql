CREATE DATABASE IF NOT EXISTS ammunation_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE ammunation_db;

-- Desactivar llaves foráneas temporalmente para recreación limpia
SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS detalle_facturas;
DROP TABLE IF EXISTS facturas;
DROP TABLE IF EXISTS productos;
DROP TABLE IF EXISTS usuarios;
SET FOREIGN_KEY_CHECKS = 1;

-- 1. Tabla de Usuarios
-- Roles permitidos: 'comprador', 'vendedor', 'administrador'
CREATE TABLE usuarios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    email VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    rol ENUM('comprador', 'vendedor', 'administrador') NOT NULL DEFAULT 'comprador',
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 2. Tabla de Productos
CREATE TABLE productos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    vendedor_id INT NOT NULL,
    nombre VARCHAR(100) NOT NULL,
    descripcion TEXT,
    precio DECIMAL(10, 2) NOT NULL,
    stock INT NOT NULL DEFAULT 0,
    imagen VARCHAR(255) DEFAULT 'default_weapon.png',
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_productos_vendedor FOREIGN KEY (vendedor_id) REFERENCES usuarios(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 3. Tabla de Facturas
-- Esta tabla soportará la funcionalidad de comprador y la vulnerabilidad IDOR controlada
CREATE TABLE facturas (
    id INT AUTO_INCREMENT PRIMARY KEY,
    comprador_id INT NOT NULL,
    numero_factura VARCHAR(20) NOT NULL UNIQUE,
    total DECIMAL(10, 2) NOT NULL,
    direccion_envio VARCHAR(255) NOT NULL,
    fecha_emision TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_facturas_comprador FOREIGN KEY (comprador_id) REFERENCES usuarios(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 4. Detalle de Facturas
CREATE TABLE detalle_facturas (
    id INT AUTO_INCREMENT PRIMARY KEY,
    factura_id INT NOT NULL,
    producto_id INT NOT NULL,
    cantidad INT NOT NULL,
    precio_unitario DECIMAL(10, 2) NOT NULL,
    subtotal DECIMAL(10, 2) NOT NULL,
    CONSTRAINT fk_detalle_factura FOREIGN KEY (factura_id) REFERENCES facturas(id) ON DELETE CASCADE,
    CONSTRAINT fk_detalle_producto FOREIGN KEY (producto_id) REFERENCES productos(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ===================================================
-- Datos semilla (Seed Data)
-- Contraseñas en texto plano de prueba:
-- admin / Admin2026!
-- vendedor1 / Vendedor2026!
-- comprador1 / Comprador2026!
-- comprador2 / Comprador2026!
-- (Usamos hashes generados con Werkzeug pbkdf2:sha256)
-- ===================================================

INSERT INTO usuarios (id, username, email, password_hash, rol) VALUES
(1, 'admin', 'admin@ammunation.com', 'scrypt:32768:8:1$yLgAOUjS4tLpX2pD$09feacbc53a213e8b092244aaebfc25fae07503b44b827ce474f85e43c5ee9ad982b68239088523c9135083cf134c4e7c7a50fcbb58c5643a6da9b828bf7f7ae', 'administrador'),
(2, 'vendedor1', 'vendedor1@ammunation.com', 'scrypt:32768:8:1$8mO0K5C6bHkS8e2T$e8d3505c6d3fa963fe82e854b73245f745771ca0a1f021e10ea8ee611a305fe8f07297e9373cf4c7cb244e8c187ffec18357aeb8d867c26a7e0d3cb3a2d2011b', 'vendedor'),
(3, 'comprador1', 'comprador1@ammunation.com', 'scrypt:32768:8:1$8mO0K5C6bHkS8e2T$e8d3505c6d3fa963fe82e854b73245f745771ca0a1f021e10ea8ee611a305fe8f07297e9373cf4c7cb244e8c187ffec18357aeb8d867c26a7e0d3cb3a2d2011b', 'comprador'),
(4, 'comprador2', 'comprador2@ammunation.com', 'scrypt:32768:8:1$8mO0K5C6bHkS8e2T$e8d3505c6d3fa963fe82e854b73245f745771ca0a1f021e10ea8ee611a305fe8f07297e9373cf4c7cb244e8c187ffec18357aeb8d867c26a7e0d3cb3a2d2011b', 'comprador');

-- Productos iniciales del catálogo
INSERT INTO productos (id, vendedor_id, nombre, descripcion, precio, stock, imagen) VALUES
(1, 2, 'Pistola 9mm Heavy', 'Pistola estándar de alta precisión y confiabilidad para defensa personal.', 450.00, 15, 'pistola_9mm.png'),
(2, 2, 'Carabina Táctica M4', 'Rifle de asalto ligero con riel Picatinny para miras ópticas.', 1250.00, 8, 'carabina_m4.png'),
(3, 2, 'Escopeta de Combate 12G', 'Escopeta táctica semiautomática ideal para corto alcance.', 890.00, 10, 'escopeta_12g.png'),
(4, 2, 'Chaleco Antibalas Pesado', 'Blindaje corporal nivel III con placas de cerámica reforzadas.', 320.00, 20, 'chaleco_pesado.png');

-- Facturas de prueba iniciales (para verificar compras e IDOR)
-- Factura 1 pertenece al comprador 3 (comprador1)
INSERT INTO facturas (id, comprador_id, numero_factura, total, direccion_envio) VALUES
(1, 3, 'INV-2026-0001', 770.00, 'Grove Street 12, Los Santos');

INSERT INTO detalle_facturas (factura_id, producto_id, cantidad, precio_unitario, subtotal) VALUES
(1, 1, 1, 450.00, 450.00),
(1, 4, 1, 320.00, 320.00);

-- Factura 2 pertenece al comprador 4 (comprador2)
INSERT INTO facturas (id, comprador_id, numero_factura, total, direccion_envio) VALUES
(2, 4, 'INV-2026-0002', 1250.00, 'Vinewood Hills 404, Los Santos');

INSERT INTO detalle_facturas (factura_id, producto_id, cantidad, precio_unitario, subtotal) VALUES
(2, 2, 1, 1250.00, 1250.00);
