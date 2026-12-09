# Caddy con el Caddyfile horneado en la imagen.
# Evita el bind-mount de archivo relativo, que Portainer no resuelve con
# Web editor / Upload / Repository. El {$SITE_ADDRESS} del Caddyfile se sigue
# resolviendo por environment en tiempo de ejecución.
FROM caddy:2-alpine

COPY Caddyfile /etc/caddy/Caddyfile
