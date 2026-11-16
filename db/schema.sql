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
    catalogo_codigo VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NULL UNIQUE,
    nombre VARCHAR(100) NOT NULL,
    descripcion TEXT,
    precio DECIMAL(10, 2) NOT NULL,
    stock INT NOT NULL DEFAULT 0,
    imagen VARCHAR(255) DEFAULT 'default_weapon.png',
    clasificacion ENUM('gta', 'valorant') NULL,
    tipo VARCHAR(50) NULL,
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
    estado ENUM('Confirmado', 'Completado', 'Cancelado') NOT NULL DEFAULT 'Confirmado',
    clave_checkout CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NULL,
    fecha_emision TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_facturas_comprador FOREIGN KEY (comprador_id) REFERENCES usuarios(id) ON DELETE CASCADE,
    CONSTRAINT uq_checkout_comprador UNIQUE (comprador_id, clave_checkout)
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
-- (Hashes pbkdf2:sha256 generados con Werkzeug)
-- ===================================================

INSERT INTO usuarios (id, username, email, password_hash, rol) VALUES
(1, 'admin', 'admin@ammunation.com', 'pbkdf2:sha256:1000000$NxmhHVXA8eh2Qnw9$790f91d1dc8e4c3ae203d6c963dbb9a90027068749b0d5f4bbb2ec16a7f67c63', 'administrador'),
(2, 'vendedor1', 'vendedor1@ammunation.com', 'pbkdf2:sha256:1000000$EcY02NPUTXToZVds$464b1520de63c0548126c9accd068a09e3c80002650146dfd9e657991d059cfe', 'vendedor'),
(3, 'comprador1', 'comprador1@ammunation.com', 'pbkdf2:sha256:1000000$rdqjQW9XEBmHjfa5$78c3aac4487b6b2525bfae72bb4296132568d32d53d53ecd31d246c671fc4257', 'comprador'),
(4, 'comprador2', 'comprador2@ammunation.com', 'pbkdf2:sha256:1000000$Xbx5Mkbmd1qlqTip$5cb690fcf7da7cc156c21306fee82008cdae2734741a9d21ab2ca18064a3a19b', 'comprador');

-- Productos iniciales del catálogo
INSERT INTO productos (id, vendedor_id, nombre, descripcion, precio, stock, imagen) VALUES
(1, 2, 'Pistola 9mm Heavy', 'Pistola estándar de alta precisión y confiabilidad para defensa personal.', 450.00, 15, 'pistola_9mm.png'),
(2, 2, 'Carabina Táctica M4', 'Rifle de asalto ligero con riel Picatinny para miras ópticas.', 1250.00, 8, 'carabina_m4.png'),
(3, 2, 'Escopeta de Combate 12G', 'Escopeta táctica semiautomática ideal para corto alcance.', 890.00, 10, 'escopeta_12g.png'),
(4, 2, 'Chaleco Antibalas Pesado', 'Blindaje corporal nivel III con placas de cerámica reforzadas.', 320.00, 20, 'chaleco_pesado.png');

-- Facturas de prueba iniciales (para verificar compras e IDOR)
-- Factura 1 pertenece al comprador 3 (comprador1)
INSERT INTO facturas (id, comprador_id, numero_factura, total, direccion_envio, clave_checkout) VALUES
(1, 3, 'INV-2026-0001', 770.00, 'Grove Street 12, Los Santos', '00000000-0000-4000-8000-000000000001');

INSERT INTO detalle_facturas (factura_id, producto_id, cantidad, precio_unitario, subtotal) VALUES
(1, 1, 1, 450.00, 450.00),
(1, 4, 1, 320.00, 320.00);

-- Factura 2 pertenece al comprador 4 (comprador2)
INSERT INTO facturas (id, comprador_id, numero_factura, total, direccion_envio, clave_checkout) VALUES
(2, 4, 'INV-2026-0002', 1250.00, 'Vinewood Hills 404, Los Santos', '00000000-0000-4000-8000-000000000002');

INSERT INTO detalle_facturas (factura_id, producto_id, cantidad, precio_unitario, subtotal) VALUES
(2, 2, 1, 1250.00, 1250.00);
