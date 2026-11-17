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
echo -e "\n${BLUE}[1/7] Instalando paquetes del sistema...${NC}"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y git python3 python3-pip python3-venv mariadb-server nginx openssl curl ufw

# 3. Configuración del servicio MariaDB
echo -e "\n${BLUE}[2/7] Configurando base de datos MariaDB...${NC}"
systemctl enable --now mariadb

DB_NAME="ammunation_db"
DB_USER="ammunation_user"
DB_PASS="AmmuNationPass2026!"

mariadb -e "CREATE DATABASE IF NOT EXISTS \`${DB_NAME}\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
mariadb -e "CREATE USER IF NOT EXISTS '${DB_USER}'@'localhost' IDENTIFIED BY '${DB_PASS}';"
mariadb -e "GRANT ALL PRIVILEGES ON \`${DB_NAME}\`.* TO '${DB_USER}'@'localhost';"
mariadb -e "FLUSH PRIVILEGES;"

# 4. Cargar esquema inicial SQL
echo -e "\n${BLUE}[3/7] Cargando esquema inicial y datos semilla...${NC}"
if [ -f "${APP_DIR}/db/schema.sql" ]; then
    mariadb -u "${DB_USER}" -p"${DB_PASS}" "${DB_NAME}" < "${APP_DIR}/db/schema.sql"
    echo -e "${GREEN}[✓] Esquema cargado exitosamente.${NC}"
else
    echo -e "${RED}[!] Archivo db/schema.sql no encontrado.${NC}"
    exit 1
fi

# 5. Configurar entorno virtual de Python y dependencias
echo -e "\n${BLUE}[4/7] Configurando entorno virtual de Python y dependencias...${NC}"
cd "${APP_DIR}"

# Asegurar permisos correctos en el directorio del proyecto
chown -R "${REAL_USER}:${REAL_USER}" "${APP_DIR}"

sudo -u "${REAL_USER}" python3 -m venv "${APP_DIR}/.venv"
sudo -u "${REAL_USER}" "${APP_DIR}/.venv/bin/pip" install --upgrade pip
sudo -u "${REAL_USER}" "${APP_DIR}/.venv/bin/pip" install -r "${APP_DIR}/requirements.txt" gunicorn

# Crear archivo .env si no existe
if [ ! -f "${APP_DIR}/.env" ]; then
    echo -e "${YELLOW}[i] Creando archivo .env...${NC}"
    sudo -u "${REAL_USER}" bash -c "cat << 'EOF' > '${APP_DIR}/.env'
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_DB=ammunation_db
MYSQL_USER=ammunation_user
MYSQL_PASSWORD=AmmuNationPass2026!
SECRET_KEY=clave_secreta_super_segura_ammunation_2026
SESSION_COOKIE_SECURE=0
EOF"
fi

# Ejecutar migración de catálogo
echo -e "${YELLOW}[i] Ejecutando migración de catálogo...${NC}"
sudo -u "${REAL_USER}" "${APP_DIR}/.venv/bin/python" -c "from db.migrate import migrate; migrate()"

# 6. Configurar Systemd para Gunicorn
echo -e "\n${BLUE}[5/7] Configurando servicio Systemd (Gunicorn)...${NC}"
cat << EOF > /etc/systemd/system/ammunation.service
[Unit]
Description=Ammu-Nation Flask Application
After=network.target mariadb.service

[Service]
User=${REAL_USER}
WorkingDirectory=${APP_DIR}
Environment="PATH=${APP_DIR}/.venv/bin"
ExecStart=${APP_DIR}/.venv/bin/gunicorn --workers 3 --bind 127.0.0.1:5000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now ammunation.service
systemctl restart ammunation.service

# 7. Configurar Nginx (Reverse Proxy + HTTPS + Vulnerabilidad de Servidor)
echo -e "\n${BLUE}[6/7] Configurando Nginx (HTTP/HTTPS) con vulnerabilidad de servidor controlada...${NC}"
SERVER_IP=$(hostname -I 2>/dev/null | awk '{print $1}' || echo "127.0.0.1")

mkdir -p /etc/nginx/ssl
if [ ! -f /etc/nginx/ssl/ammunation.crt ] || [ ! -f /etc/nginx/ssl/ammunation.key ]; then
    openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
        -keyout /etc/nginx/ssl/ammunation.key \
        -out /etc/nginx/ssl/ammunation.crt \
        -subj "/C=SV/ST=SanSalvador/L=AntiguoCuscatlan/O=AmmuNation/CN=${SERVER_IP}"
    chmod 600 /etc/nginx/ssl/ammunation.key
fi

cat << 'EOF' > /etc/nginx/sites-available/ammunation
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    listen 443 ssl default_server;
    listen [::]:443 ssl default_server;
    server_name _;

    ssl_certificate /etc/nginx/ssl/ammunation.crt;
    ssl_certificate_key /etc/nginx/ssl/ammunation.key;

    client_max_body_size 5M;

    # VULNERABILIDAD CONTROLADA A NIVEL DE SERVIDOR:
    # 1. Se expone la firma y versión exacta del servidor web.
    server_tokens on;

    # 2. Ausencia deliberada de cabeceras protectoras (X-Content-Type-Options: nosniff,
    #    X-Frame-Options, Content-Security-Policy).

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF

rm -f /etc/nginx/sites-enabled/default
ln -sf /etc/nginx/sites-available/ammunation /etc/nginx/sites-enabled/
nginx -t
systemctl restart nginx

# 8. Endurecimiento de SSH y Configuración de Firewall (UFW)
echo -e "\n${BLUE}[7/7] Configurando Firewall (UFW) y ocultando servicios internos...${NC}"
if [ -f /etc/ssh/sshd_config ]; then
    grep -q "^DebianBanner" /etc/ssh/sshd_config && \
        sed -i 's/^DebianBanner.*/DebianBanner no/' /etc/ssh/sshd_config || \
        echo "DebianBanner no" >> /etc/ssh/sshd_config
    systemctl reload ssh 2>/dev/null || systemctl reload sshd 2>/dev/null || true
fi

ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw deny 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

# Resumen Final
echo -e "\n${GREEN}====================================================${NC}"
echo -e "${GREEN}   ¡DESPLIEGUE COMPLETADO CON ÉXITO!              ${NC}"
echo -e "${GREEN}====================================================${NC}"
echo -e "Tu aplicación está disponible en:"
echo -e " 👉 HTTP:  ${YELLOW}http://${SERVER_IP}/${NC}"
echo -e " 👉 HTTPS: ${YELLOW}https://${SERVER_IP}/${NC}"
echo -e "\nCredenciales iniciales:"
echo -e " • Administrador: ${GREEN}admin${NC} / ${GREEN}Admin2026!${NC}"
echo -e " • Vendedor:      ${GREEN}vendedor1${NC} / ${GREEN}Vendedor2026!${NC}"
echo -e " • Comprador 1:   ${GREEN}comprador1${NC} / ${GREEN}Comprador2026!${NC}"
echo -e " • Comprador 2:   ${GREEN}comprador2${NC} / ${GREEN}Comprador2026!${NC}"
echo -e "====================================================\n"
