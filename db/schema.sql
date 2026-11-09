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
-- (Hashes scrypt generados con Werkzeug)
-- ===================================================

INSERT INTO usuarios (id, username, email, password_hash, rol) VALUES
(1, 'admin', 'admin@ammunation.com', 'scrypt:32768:8:1$IiXZ5B3Ovlmhzs2s$f14824e0748628135800d3ab5d4febd090b977e444849e4e19e32f0f8aafa9431961f717f35b5092a0628bdf9c7b3854c75cc8ffa0964a0d63805b0f7950a963', 'administrador'),
(2, 'vendedor1', 'vendedor1@ammunation.com', 'scrypt:32768:8:1$vzdKq1ITW1EarHQI$82938234cffe2d1cb2a5f94dbe69c5fee9c7b21a6b7da59e1774799ce69fe9b8a63e5cbcb90376aac556477c747bd724fc328e509d19fc2c349ce40e9437e11b', 'vendedor'),
(3, 'comprador1', 'comprador1@ammunation.com', 'scrypt:32768:8:1$vyP1oQYrgTiyWzWH$fa251980557196675890f350f1018b8bcf86bea1d4d40ddbe133012d312209c0a891385614d92977c8b66a8f0060b27aca1e22a425bfc1661b3904e47289d132', 'comprador'),
(4, 'comprador2', 'comprador2@ammunation.com', 'scrypt:32768:8:1$pfYMcclKGUaqLaZA$6431f77010920256eaa5131b2f9d8bcf3be153c1c43cd9a0320044dbb3bee1237f121eabd00da2be9d762368e097c76f0288e6ab5663af78b47a24b1a2573c8c', 'comprador');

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
