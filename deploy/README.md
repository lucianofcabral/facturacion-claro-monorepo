# Despliegue de fact-claro — runbook

Stack de 4 contenedores: `db` (Postgres) + `app` (FastAPI) + `frontend` (Reflex)
+ `rpxy` (Caddy, única puerta de entrada, TLS interno). Ver `docs/deployment-architecture.md`.

## Estructura

| Archivo | Qué es |
| --- | --- |
| `../Dockerfile` | Imagen de la API FastAPI (raíz del repo) |
| `../frontend/Dockerfile` | Imagen del frontend Reflex |
| `docker-compose.yml` | Stack de los 4 servicios (dev local) |
| `docker-compose.prod.yml` | Stack de producción (Portainer) |
| `Caddyfile` | Reverse proxy (TLS interno + ruteo API/frontend); se hornea en `caddy.Dockerfile` |
| `caddy.Dockerfile` | Imagen Caddy con el `Caddyfile` adentro (evita bind-mounts en Portainer) |
| `db.Dockerfile` | Imagen Postgres con `create_tables.sql` adentro (evita bind-mounts en Portainer) |
| `env.example` | Variables dev; copiar a `.env` |
| `env.prod.example` | Variables producción; copiar a `.env` o definir en Portainer |
| `sql/create_tables.sql` | Esquema (fuente de `db.Dockerfile`; sincronizar con `../sql`) |
| `sql/seed_dev.sql` | Seed de dev (solo lo monta `docker-compose.yml`) |

## Probar local (dev)

```bash
cp deploy/env.example deploy/.env
docker compose -f deploy/docker-compose.yml up -d --build
```

> ⚠️ **Volumen compartido con `dev.sh`**: el volumen de Postgres de este stack
> (`fact_claro_pgdata`) es el **mismo** que usa `dev.sh` — el `docker-compose.yml`
> de la raíz lo declara como `external: fact-claro_fact_claro_pgdata`. El seed
> (`02_seed_dev.sql`) **solo corre la primera vez que se crea el volumen**. Si el
> volumen ya existe, el usuario `admin / Admin123!` no va a estar y el login de
> abajo falla. Para arrancar limpio (borra la data compartida con `dev.sh`):
>
> ```bash
> docker compose -f deploy/docker-compose.yml down -v
> ```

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

## Desplegar con Portainer (producción)

Usá `docker-compose.prod.yml` (no el `docker-compose.yml` de dev). Diferencias:
sin `build:`, sin puertos expuestos en `db`/`app`, y sin el seed de dev.

### Preparar en tu máquina

1. Compilá y publicá las cuatro imágenes con tag nuevo (API, frontend, Caddy y DB):
   ```bash
   export APP_IMAGE_TAG=0.2.0 FRONTEND_IMAGE_TAG=0.1.0 CADDY_IMAGE_TAG=0.1.0 DB_IMAGE_TAG=0.1.0
   docker build -t "fecca81/fact-claro-api:${APP_IMAGE_TAG}" .
   docker build -t "fecca81/fact-claro-frontend:${FRONTEND_IMAGE_TAG}" frontend
   docker build -f deploy/caddy.Dockerfile -t "fecca81/fact-claro-caddy:${CADDY_IMAGE_TAG}" deploy
   docker build -f deploy/db.Dockerfile -t "fecca81/fact-claro-db:${DB_IMAGE_TAG}" deploy
   docker login
   docker push "fecca81/fact-claro-api:${APP_IMAGE_TAG}"
   docker push "fecca81/fact-claro-frontend:${FRONTEND_IMAGE_TAG}"
   docker push "fecca81/fact-claro-caddy:${CADDY_IMAGE_TAG}"
   docker push "fecca81/fact-claro-db:${DB_IMAGE_TAG}"
   ```
2. Generá los secretos:
   ```bash
   openssl rand -hex 24   # DATABASE_PASSWORD
   openssl rand -hex 32   # JWT_SECRET
   ```
3. En Portainer solo hace falta el `docker-compose.prod.yml`: el `Caddyfile` y el
   esquema SQL ya van dentro de sus imágenes, así que no hay archivos que subir.

### Crear el stack en Portainer

1. **Stacks → + Add stack**.
2. Nombre: `fact-claro` (da igual el nombre del stack para la data: el volumen de
   Postgres tiene `name:` fijo en el compose, así que no cambia con el nombre del stack).
3. Build method: **Upload**, **Web editor** o **Repository** — cualquiera sirve, porque
   el compose no monta archivos (no hay paths relativos que resolver).
4. Pestaña **Environment variables**: definí las obligatorias (ver `env.prod.example`):

   | Variable | Cómo generarla |
   | --- | --- |
   | `DATABASE_USER` | nombre de app, ej. `factclaro` |
   | `DATABASE_PASSWORD` | `openssl rand -hex 24` |
   | `JWT_SECRET` | `openssl rand -hex 32` |
   | `CORS_ORIGINS` | `https://<IP-de-LAN>` (origen del frontend) |
   | `SITE_ADDRESS` | IP de LAN del server, ej. `192.168.1.50` |
   | `DATABASE_SCHEMA` | opcional, default `fact_claro` |
   | `APP_IMAGE_TAG` | versión de la imagen API, ej. `0.2.0` (bump al publicar) |
   | `FRONTEND_IMAGE_TAG` | versión de la imagen frontend, ej. `0.1.0` (bump al publicar) |
   | `CADDY_IMAGE_TAG` | versión de la imagen Caddy, ej. `0.1.0` (bump al cambiar el `Caddyfile`) |
   | `DB_IMAGE_TAG` | versión de la imagen Postgres, ej. `0.1.0` (bump al cambiar el esquema) |

   Con los fixes de seguridad, si falta alguna obligatoria el deploy **falla a propósito**.
5. **Deploy the stack**.

### Verificar

```bash
curl -k https://<IP-del-server>/health
# → {"status":"ok"}
```

Distribuí el root CA de Caddy en las PCs de los usuarios (una sola vez) para que
entren por `https://<IP>` sin warning en el navegador. El certificado se obtiene
del contenedor `rpxy` (ver "Probar local").

### Crear el primer admin (producción no usa seed)

El stack de producción NO monta `seed_dev.sql`, así que la base arranca vacía. Creá el
primer usuario admin a mano:

1. Generá el hash bcrypt de la contraseña (en tu máquina, dentro del venv):
   ```bash
   .venv/bin/python -c "from fact_claro_api.application.use_cases.autenticacion import hash_password; print(hash_password('TuClave123!'))"
   ```
2. Insertalo en la base (desde el server):
   ```bash
   docker exec -i fact-claro-db-1 psql -U factclaro -d fact_claro -c \
     "INSERT INTO usuario (username, password_hash, role, active) VALUES ('admin', '<HASH>', 'admin', TRUE);"
   ```
3. Probá el login:
   ```bash
   curl -k -X POST https://<IP>/auth/login -H 'Content-Type: application/json' \
     -d '{"username":"admin","password":"TuClave123!"}'
   ```

## Publicar una versión nueva (release checklist)

Los tags viven en **un solo lugar** para producción: las variables `APP_IMAGE_TAG`,
`FRONTEND_IMAGE_TAG`, `CADDY_IMAGE_TAG` y `DB_IMAGE_TAG` del stack en Portainer
(pestaña Environment). Para dev local quedan en `deploy/.env`. Los compose las
referencian, así que no hay que editar los `.yml`.

1. **Build y push** de las imágenes con el tag nuevo, desde tu máquina. `CADDY_IMAGE_TAG`
   y `DB_IMAGE_TAG` solo se bump-ean cuando cambian `Caddyfile` o `create_tables.sql`:
   ```bash
   export APP_IMAGE_TAG=0.3.0 FRONTEND_IMAGE_TAG=0.2.0
   docker build -t "fecca81/fact-claro-api:${APP_IMAGE_TAG}" .
   docker build -t "fecca81/fact-claro-frontend:${FRONTEND_IMAGE_TAG}" frontend
   docker login
   docker push "fecca81/fact-claro-api:${APP_IMAGE_TAG}"
   docker push "fecca81/fact-claro-frontend:${FRONTEND_IMAGE_TAG}"
   ```
2. **En Portainer**: actualizá los tags en la pestaña Environment del stack `fact-claro`
   al mismo valor y hacé **re-deploy** (Stacks → `fact-claro` → **Update the stack**).

## Restaurar el backup real en vez del seed

El seed (`02_seed_dev.sql`) solo corre la primera vez que se crea el volumen. Para arrancar
con datos reales:

```bash
# Con el stack levantado. -U es el DATABASE_USER de tu .env:
#   dev  → claro     (env.example)
#   prod → factclaro (env.prod.example)
docker compose -f deploy/docker-compose.yml exec -T db psql -U claro -d fact_claro < backup.sql
```

> ⚠️ `down -v` borra el volumen **compartido** con `dev.sh` (ver "Probar local").
> Si querés partir de cero: `docker compose -f deploy/docker-compose.yml down -v` y
> levantás otra vez (corre `create_tables.sql`, sin seed si lo sacaste del mount).

## Aplicar los índices de performance

`sql/create_tables.sql` no incluye todos los índices de las consultas calientes.
El archivo `sql/add_performance_indexes.sql` los agrega (idempotente, con
`IF NOT EXISTS`). Correlo **una vez** contra la base ya creada o recién restaurada:

```bash
# Dev (usuario claro, servicio db del stack)
docker compose -f deploy/docker-compose.yml exec -T db psql -U claro -d fact_claro < sql/add_performance_indexes.sql
```

En producción (usuario `factclaro`, contenedor `fact-claro-db-1`) subí el `.sql` al
server y ejecutá:

```bash
docker exec -i fact-claro-db-1 psql -U factclaro -d fact_claro < sql/add_performance_indexes.sql
```

## Notas

- `APP_ENV=prod` desactiva el hot-reload y ajusta el log de la app.
- La app arma su conexión con las piezas `DATABASE_USER/PASSWORD/HOST/PORT/SCHEMA`;
  en el stack `DATABASE_HOST=db` (nombre del servicio, red interna).
- El `/health` ya existe en la app (`{"status":"ok"}`) y se usa para el healthcheck del contenedor.
