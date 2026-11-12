# Despliegue de fact-claro — runbook

Stack de 4 contenedores: `db` (Postgres) + `app` (FastAPI) + `frontend` (placeholder)
+ `rpxy` (Caddy, única puerta de entrada, TLS interno). Ver `docs/deployment-architecture.md`.

## Estructura

| Archivo | Qué es |
| --- | --- |
| `../Dockerfile` | Imagen de la API FastAPI (raíz del repo) |
| `docker-compose.yml` | Stack de los 4 servicios |
| `Caddyfile` | Reverse proxy (TLS interno + ruteo API/frontend) |
| `frontend/` | Placeholder; reemplazar por Reflex (Fase 3) |
| `env.example` | Variables; copiar a `.env` |

## Probar local (dev)

```bash
cp deploy/env.example deploy/.env
docker compose -f deploy/docker-compose.yml up -d --build
```

Esperá a que `db` y `app` queden **healthy** (`docker compose -f deploy/docker-compose.yml ps`),
después:

```bash
curl -k https://localhost/health
# → {"status":"ok"}
```

El `-k` es porque el certificado es de la CA interna de Caddy. Para no usar `-k` y que el
navegador no muestre warning, confiá el root CA una vez:

```bash
docker compose -f deploy/docker-compose.yml exec rpxy cat /data/caddy/pki/authorities/local/root.crt
```

Instalá ese certificado como **CA de confianza** en el equipo/navegador.

## Login y prueba de la API

```bash
# Login (usa el seed: admin / Admin123!)
curl -k -X POST https://localhost/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"Admin123!"}'
# → {"access_token":"...","token_type":"bearer","user":{...}}

# Un catálogo autenticado
curl -k https://localhost/conceptos -H "Authorization: Bearer <token>"
```

## Desplegar en el server (lo hace el ingeniero)

1. **En tu máquina**: compilá y subí la imagen.
   ```bash
   docker build -t fecca81/fact-claro-api:0.1.0 .
   docker push fecca81/fact-claro-api:0.1.0
   ```
2. **En el server**: copiá la carpeta `deploy/`, creá `deploy/.env` con valores reales
   (`JWT_SECRET` nuevo y `SITE_ADDRESS=<IP de LAN>`).
3. Levantá sin rebuild:
   ```bash
   docker compose pull && docker compose up -d
   ```
4. Distribuí el root CA de Caddy en las PCs de los usuarios (una sola vez).

## Restaurar el backup real en vez del seed

El seed (`02_seed_dev.sql`) solo corre la primera vez que se crea el volumen. Para arrancar
con datos reales:

```bash
# Con el stack levantado
docker compose -f deploy/docker-compose.yml exec -T db psql -U claro -d fact_claro < backup.sql
```

o, si querés partir de cero: `docker compose -f deploy/docker-compose.yml down -v` y levantás
otra vez (corre `create_tables.sql`, sin seed si lo sacaste del mount).

## Notas

- `APP_ENV=prod` desactiva el hot-reload y ajusta el log de la app.
- La app arma su conexión con las piezas `DATABASE_USER/PASSWORD/HOST/PORT/SCHEMA`;
  en el stack `DATABASE_HOST=db` (nombre del servicio, red interna).
- El `/health` ya existe en la app (`{"status":"ok"}`) y se usa para el healthcheck del contenedor.
