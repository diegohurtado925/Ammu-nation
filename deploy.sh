#!/usr/bin/env bash
# ==============================================================================
# Script de Despliegue Automatizado - Ammu-Nation
# Compatible con Ubuntu Server 22.04 / 24.04 LTS
# ==============================================================================

set -euo pipefail

# Colores para la salida
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}====================================================${NC}"
echo -e "${BLUE}   Iniciando Despliegue Automatizado de Ammu-Nation ${NC}"
echo -e "${BLUE}====================================================${NC}"

# 1. Verificar permisos de root / sudo
if [ "$EUID" -ne 0 ]; then
    echo -e "${YELLOW}[!] Este script requiere privilegios de superusuario. Re-ejecutando con sudo...${NC}"
    exec sudo bash "$0" "$@"
fi

# Obtener usuario real (no root si se corrió con sudo) y su home
REAL_USER="${SUDO_USER:-$USER}"
REAL_HOME=$(eval echo "~$REAL_USER")
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo -e "${GREEN}[+] Usuario de la aplicación: ${REAL_USER}${NC}"
echo -e "${GREEN}[+] Directorio del proyecto: ${APP_DIR}${NC}"

# 2. Actualización de paquetes e instalación de dependencias del sistema
echo -e "\n${BLUE}[1/8] Instalando paquetes del sistema...${NC}"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y git python3 python3-pip python3-venv mariadb-server nginx vsftpd openssl curl ufw

# 3. Configuración del servicio MariaDB (estrictamente local)
echo -e "\n${BLUE}[2/8] Configurando base de datos MariaDB (solo localhost)...${NC}"
if [ -f /etc/mysql/mariadb.conf.d/50-server.cnf ]; then
    if grep -qE "^#?\s*bind-address" /etc/mysql/mariadb.conf.d/50-server.cnf; then
        sed -i 's/^#\?\s*bind-address.*/bind-address = 127.0.0.1/' /etc/mysql/mariadb.conf.d/50-server.cnf
    else
        echo "bind-address = 127.0.0.1" >> /etc/mysql/mariadb.conf.d/50-server.cnf
    fi
fi
systemctl enable --now mariadb
systemctl restart mariadb

DB_NAME="ammunation_db"
DB_USER="ammunation_user"
DB_PASS="AmmuNationPass2026!"

mariadb -e "CREATE DATABASE IF NOT EXISTS \`${DB_NAME}\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
mariadb -e "CREATE USER IF NOT EXISTS '${DB_USER}'@'localhost' IDENTIFIED BY '${DB_PASS}';"
mariadb -e "GRANT ALL PRIVILEGES ON \`${DB_NAME}\`.* TO '${DB_USER}'@'localhost';"
mariadb -e "FLUSH PRIVILEGES;"

# 4. Cargar esquema inicial SQL
echo -e "\n${BLUE}[3/8] Cargando esquema inicial y datos semilla...${NC}"
if [ -f "${APP_DIR}/db/schema.sql" ]; then
    mariadb -u "${DB_USER}" -p"${DB_PASS}" "${DB_NAME}" < "${APP_DIR}/db/schema.sql"
    echo -e "${GREEN}[✓] Esquema cargado exitosamente.${NC}"
else
    echo -e "${RED}[!] Archivo db/schema.sql no encontrado.${NC}"
    exit 1
fi

# 5. Configurar entorno virtual de Python y dependencias
echo -e "\n${BLUE}[4/8] Configurando entorno virtual de Python y dependencias...${NC}"
cd "${APP_DIR}"

# Asegurar permisos correctos en el directorio del proyecto
chown -R "${REAL_USER}:${REAL_USER}" "${APP_DIR}"
chmod 750 "${APP_DIR}"

sudo -u "${REAL_USER}" python3 -m venv "${APP_DIR}/.venv"
sudo -u "${REAL_USER}" "${APP_DIR}/.venv/bin/pip" install --upgrade pip
sudo -u "${REAL_USER}" "${APP_DIR}/.venv/bin/pip" install -r "${APP_DIR}/requirements.txt" gunicorn

# Crear archivo .env con SECRET_KEY criptográficamente aleatoria (evita falsificación de cookies)
GENERATED_SECRET_KEY=$("${APP_DIR}/.venv/bin/python" -c "import secrets; print(secrets.token_hex(32))")
if [ ! -f "${APP_DIR}/.env" ]; then
    echo -e "${YELLOW}[i] Creando archivo .env con clave aleatoria y cookies seguras...${NC}"
    cat << EOF > "${APP_DIR}/.env"
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_DB=${DB_NAME}
MYSQL_USER=${DB_USER}
MYSQL_PASSWORD=${DB_PASS}
SECRET_KEY=${GENERATED_SECRET_KEY}
SESSION_COOKIE_SECURE=1
EOF
else
    # Endurecer .env existente si tenía la clave hardcodeada o SESSION_COOKIE_SECURE=0
    if grep -qE "^SECRET_KEY=(clave_secreta_super_segura_ammunation_2026|ammu_super_secret_dev_key_2026_jwt_session)?$" "${APP_DIR}/.env"; then
        sed -i "s/^SECRET_KEY=.*/SECRET_KEY=${GENERATED_SECRET_KEY}/" "${APP_DIR}/.env"
    fi
    if grep -q "^SESSION_COOKIE_SECURE=" "${APP_DIR}/.env"; then
        sed -i "s/^SESSION_COOKIE_SECURE=.*/SESSION_COOKIE_SECURE=1/" "${APP_DIR}/.env"
    else
        echo "SESSION_COOKIE_SECURE=1" >> "${APP_DIR}/.env"
    fi
fi
chown "${REAL_USER}:${REAL_USER}" "${APP_DIR}/.env"
chmod 600 "${APP_DIR}/.env"

# Ejecutar migración de catálogo
echo -e "${YELLOW}[i] Ejecutando migración de catálogo...${NC}"
sudo -u "${REAL_USER}" "${APP_DIR}/.venv/bin/python" -c "from db.migrate import migrate; migrate()"

# 6. Configurar Systemd para Gunicorn (1 worker multi-hilo para compartir rate limiting en memoria)
echo -e "\n${BLUE}[5/8] Configurando servicio Systemd (Gunicorn)...${NC}"
cat << EOF > /etc/systemd/system/ammunation.service
[Unit]
Description=Ammu-Nation Flask Application
After=network.target mariadb.service

[Service]
User=${REAL_USER}
WorkingDirectory=${APP_DIR}
Environment="PATH=${APP_DIR}/.venv/bin"
ExecStart=${APP_DIR}/.venv/bin/gunicorn --workers 1 --threads 4 --bind 127.0.0.1:5000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now ammunation.service
systemctl restart ammunation.service

# 7. Configurar Servicio FTP Expuesto (Vulnerabilidad de Servidor: Puerto Abierto Innecesario)
echo -e "\n${BLUE}[6/8] Configurando servicio FTP (vsftpd) en puerto 2121/tcp con usuario 'suministros'...${NC}"
FTP_USER="suministros"
FTP_PASS="losers1"
FTP_BASE="/var/ftp/${FTP_USER}"
FTP_VAULT="${FTP_BASE}/boveda"
FTP_SHELL="/usr/local/bin/ftponly"

# Crear un shell dedicado que impide cualquier acceso interactivo o SSH,
# evitando habilitar /usr/sbin/nologin globalmente en /etc/shells.
cat << 'EOF' > "${FTP_SHELL}"
#!/bin/sh
echo "Esta cuenta solo permite transferencia de archivos por FTP."
exit 1
EOF
chmod 755 "${FTP_SHELL}"
if ! grep -qx "${FTP_SHELL}" /etc/shells; then
    echo "${FTP_SHELL}" >> /etc/shells
fi

if ! id -u "${FTP_USER}" >/dev/null 2>&1; then
    useradd -m -d "${FTP_BASE}" -s "${FTP_SHELL}" "${FTP_USER}"
else
    usermod -d "${FTP_BASE}" -s "${FTP_SHELL}" "${FTP_USER}"
fi
echo "${FTP_USER}:${FTP_PASS}" | chpasswd

mkdir -p "${FTP_VAULT}"
chown root:root "${FTP_BASE}"
chmod 755 "${FTP_BASE}"
# Sticky bit (1775) + dueño root:suministros: permite descargar proveedores_confidencial.json
# y subir nuevos archivos, pero impide que alguien borre o sobrescriba el archivo original.
chown root:"${FTP_USER}" "${FTP_VAULT}"
chmod 1775 "${FTP_VAULT}"

cat << 'EOF' > "${FTP_VAULT}/proveedores_confidencial.json"
{
  "clasificacion": "CONFIDENCIAL - USO EXCLUSIVO LOGISTICA AMMU-NATION",
  "sucursal": "Ammu-Nation #01 - Pillbox Hill, Los Santos",
  "ultima_actualizacion": "2026-11-15T04:30:00Z",
  "cuenta_ftp_asignada": "suministros",
  "proveedores_autorizados": [
    {
      "codigo_proveedor": "PRV-LS-089",
      "empresa": "Merryweather Defense Logistics Inc.",
      "contacto_enlace": "phil.cassidy@merryweather-ls.example",
      "bodega_origen": "Terminal Portuaria Elysian Island - Hangar 4B",
      "codigo_acceso_bodega": "MW-8841-ALPHA",
      "lotes_activos": ["Carabina Especial MK2", "Chaleco Balistico Nivel III", "Vandal Prime Ed."]
    },
    {
      "codigo_proveedor": "PRV-BC-014",
      "empresa": "Blaine County Munitions & Tactical",
      "contacto_enlace": "cletus.ewing@blainemunitions.example",
      "bodega_origen": "Aerodromo de Sandy Shores - Deposito Norte",
      "codigo_acceso_bodega": "BC-9920-DELTA",
      "lotes_activos": ["Pistola Heavy 9mm", "Escopeta Tactica 12G", "Phantom Recon Ed."]
    }
  ],
  "nota_auditoria": "Repositorio interno de manifiestos de proveedores sincronizado por FTP."
}
EOF
chown root:root "${FTP_VAULT}/proveedores_confidencial.json"
chmod 644 "${FTP_VAULT}/proveedores_confidencial.json"

echo "${FTP_USER}" > /etc/vsftpd.userlist

cat << EOF > /etc/vsftpd.conf
listen=YES
listen_ipv6=NO
listen_port=2121
ftpd_banner=Ammu-Nation Logistics FTP Service (v2.4-LS)
anonymous_enable=NO
local_enable=YES
write_enable=YES
local_umask=022
dirmessage_enable=YES
use_localtime=YES
xferlog_enable=YES
connect_from_port_20=YES
port_promiscuous=NO
pasv_promiscuous=NO
chroot_local_user=YES
allow_writeable_chroot=YES
local_root=${FTP_VAULT}
userlist_enable=YES
userlist_deny=NO
userlist_file=/etc/vsftpd.userlist
pam_service_name=vsftpd
seccomp_sandbox=NO
max_clients=20
max_per_ip=10
local_max_rate=500000
idle_session_timeout=120
data_connection_timeout=60
pasv_enable=YES
pasv_min_port=40000
pasv_max_port=40010
EOF

systemctl enable --now vsftpd
systemctl restart vsftpd

# 8. Configurar Nginx endurecido (HTTPS obligatorio, Rate Limit y cabeceras de seguridad)
echo -e "\n${BLUE}[7/8] Configurando Nginx endurecido (HTTPS + Cabeceras de Seguridad + Rate Limit)...${NC}"
SERVER_IP=$(hostname -I 2>/dev/null | awk '{print $1}' || echo "127.0.0.1")

mkdir -p /etc/nginx/ssl
if [ ! -f /etc/nginx/ssl/ammunation.crt ] || [ ! -f /etc/nginx/ssl/ammunation.key ]; then
    openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
        -keyout /etc/nginx/ssl/ammunation.key \
        -out /etc/nginx/ssl/ammunation.crt \
        -subj "/C=SV/ST=SanSalvador/L=AntiguoCuscatlan/O=AmmuNation/CN=${SERVER_IP}"
    chmod 600 /etc/nginx/ssl/ammunation.key
fi

cat << 'EOF' > /etc/nginx/conf.d/ammunation-ratelimit.conf
limit_req_zone $binary_remote_addr zone=auth_limit:10m rate=5r/m;
limit_req_status 429;
EOF

cat << 'EOF' > /etc/nginx/sites-available/ammunation
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name _;

    server_tokens off;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl default_server;
    listen [::]:443 ssl default_server;
    server_name _;

    ssl_certificate /etc/nginx/ssl/ammunation.crt;
    ssl_certificate_key /etc/nginx/ssl/ammunation.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers on;

    client_max_body_size 5M;

    # Endurecimiento de servidor web: ocultar versión y cabeceras del backend
    server_tokens off;
    proxy_hide_header Server;
    proxy_hide_header X-Powered-By;
    proxy_hide_header X-Content-Type-Options;
    proxy_hide_header X-Frame-Options;
    proxy_hide_header Referrer-Policy;
    proxy_hide_header Permissions-Policy;

    # Cabeceras de seguridad obligatorias
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "DENY" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Permissions-Policy "geolocation=(), microphone=(), camera=()" always;
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;

    # Restringir métodos HTTP innecesarios (bloquea TRACE, TRACK, PUT, etc.)
    if ($request_method !~ ^(GET|HEAD|POST|PATCH|DELETE)$) {
        return 405;
    }

    # Rate limiting a nivel de Nginx contra fuerza bruta en login y registro
    location ~ ^/api/(login|register)$ {
        limit_req zone=auth_limit burst=5 nodelay;
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF

rm -f /etc/nginx/sites-enabled/default
ln -sf /etc/nginx/sites-available/ammunation /etc/nginx/sites-enabled/
nginx -t
systemctl restart nginx

# 9. Endurecimiento de SSH y Configuración de Firewall (UFW)
echo -e "\n${BLUE}[8/8] Configurando Firewall (UFW) y exponiendo únicamente HTTPS/HTTP y FTP (2121/tcp)...${NC}"
if [ -f /etc/ssh/sshd_config ]; then
    grep -q "^DebianBanner" /etc/ssh/sshd_config && \
        sed -i 's/^DebianBanner.*/DebianBanner no/' /etc/ssh/sshd_config || \
        echo "DebianBanner no" >> /etc/ssh/sshd_config
    grep -q "^PermitRootLogin" /etc/ssh/sshd_config && \
        sed -i 's/^PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config || \
        echo "PermitRootLogin no" >> /etc/ssh/sshd_config
    if ! grep -q "^DenyUsers.*${FTP_USER}" /etc/ssh/sshd_config; then
        echo "DenyUsers ${FTP_USER}" >> /etc/ssh/sshd_config
    fi
    systemctl reload ssh 2>/dev/null || systemctl reload sshd 2>/dev/null || true
fi

ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw deny 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw allow 2121/tcp
ufw allow 40000:40010/tcp
ufw --force enable

# Resumen Final
echo -e "\n${GREEN}====================================================${NC}"
echo -e "${GREEN}   ¡DESPLIEGUE COMPLETADO CON ÉXITO!              ${NC}"
echo -e "${GREEN}====================================================${NC}"
echo -e "Tu aplicación está disponible en:"
echo -e " 👉 HTTPS: ${YELLOW}https://${SERVER_IP}/${NC} (HTTP redirige automáticamente a HTTPS)"
echo -e "\nCredenciales iniciales:"
echo -e " • Administrador: ${GREEN}admin${NC} / ${GREEN}Admin2026!${NC}"
echo -e " • Vendedor:      ${GREEN}vendedor1${NC} / ${GREEN}Vendedor2026!${NC}"
echo -e " • Comprador 1:   ${GREEN}comprador1${NC} / ${GREEN}Comprador2026!${NC}"
echo -e " • Comprador 2:   ${GREEN}comprador2${NC} / ${GREEN}Comprador2026!${NC}"
echo -e "====================================================\n"
