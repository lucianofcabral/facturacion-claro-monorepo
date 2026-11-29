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
| `Caddyfile` | Reverse proxy (TLS interno + ruteo API/frontend) |
| `env.example` | Variables dev; copiar a `.env` |
| `env.prod.example` | Variables producción; copiar a `.env` o definir en Portainer |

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

1. **En tu máquina**: compilá y subí las dos imágenes (API y frontend).
   ```bash
   export APP_IMAGE_TAG=0.2.0 FRONTEND_IMAGE_TAG=0.1.0
   docker build -t "fecca81/fact-claro-api:${APP_IMAGE_TAG}" .
   docker build -t "fecca81/fact-claro-frontend:${FRONTEND_IMAGE_TAG}" frontend
   docker push "fecca81/fact-claro-api:${APP_IMAGE_TAG}"
   docker push "fecca81/fact-claro-frontend:${FRONTEND_IMAGE_TAG}"
   ```
2. **En el server**: copiá la carpeta `deploy/`, creá `deploy/.env` con valores reales
   (`JWT_SECRET` nuevo y `SITE_ADDRESS=<IP de LAN>`).
3. Levantá sin rebuild:
   ```bash
   docker compose pull && docker compose up -d
   ```
4. Distribuí el root CA de Caddy en las PCs de los usuarios (una sola vez).

## Desplegar con Portainer (producción)

Usá `docker-compose.prod.yml` (no el `docker-compose.yml` de dev). Diferencias:
sin `build:`, sin puertos expuestos en `db`/`app`, y sin el seed de dev.

### Preparar en tu máquina

1. Compilá y publicá las dos imágenes con tag nuevo (API y frontend):
   ```bash
   export APP_IMAGE_TAG=0.2.0 FRONTEND_IMAGE_TAG=0.1.0
   docker build -t "fecca81/fact-claro-api:${APP_IMAGE_TAG}" .
   docker build -t "fecca81/fact-claro-frontend:${FRONTEND_IMAGE_TAG}" frontend
   docker login
   docker push "fecca81/fact-claro-api:${APP_IMAGE_TAG}"
   docker push "fecca81/fact-claro-frontend:${FRONTEND_IMAGE_TAG}"
   ```
2. Generá los secretos:
   ```bash
   openssl rand -hex 24   # DATABASE_PASSWORD
   openssl rand -hex 32   # JWT_SECRET
   ```
3. Subí al server (o al volumen que vea Portainer) la carpeta `deploy/` **junto a la
   carpeta `sql/`** (el compose monta `../sql/create_tables.sql`):
   ```
   fact-claro/
   ├── deploy/
   │   ├── docker-compose.prod.yml
   │   ├── Caddyfile
   │   └── env.prod.example
   └── sql/
       └── create_tables.sql
   ```

### Crear el stack en Portainer

1. **Stacks → + Add stack**.
2. Nombre: `fact-claro`.
3. Build method: **Upload** (subís `docker-compose.prod.yml`) o **Web editor** (lo pegás).
   ⚠️ Los `../sql/create_tables.sql` y `./Caddyfile` se resuelven contra el filesystem
   del agente Portainer: el directorio del stack debe tener `deploy/` y `sql/` hermanos,
   como en el árbol de arriba. Si Portainer te complica el path relativo, mové
   `sql/create_tables.sql` dentro de `deploy/sql/` y cambiá el mount a
   `./sql/create_tables.sql`.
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

   Con los fixes de seguridad, si falta alguna obligatoria el deploy **falla a propósito**.
5. **Deploy the stack**.

### Verificar

```bash
curl -k https://<IP-del-server>/health
# → {"status":"ok"}
```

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

Los tags viven en **un solo lugar**: `APP_IMAGE_TAG` y `FRONTEND_IMAGE_TAG` en
`deploy/.env` (en Portainer, las mismas en la pestaña Environment). Los compose
las referencian, así que no hay que editar los `.yml`.

1. **Bump** los tags en `deploy/.env` (y reflejalos en `env.prod.example`):
   ```bash
   APP_IMAGE_TAG=0.3.0
   FRONTEND_IMAGE_TAG=0.2.0
   ```
2. **Build y push** de ambas imágenes desde tu máquina:
   ```bash
   export APP_IMAGE_TAG=0.3.0 FRONTEND_IMAGE_TAG=0.2.0
   docker build -t "fecca81/fact-claro-api:${APP_IMAGE_TAG}" .
   docker build -t "fecca81/fact-claro-frontend:${FRONTEND_IMAGE_TAG}" frontend
   docker login
   docker push "fecca81/fact-claro-api:${APP_IMAGE_TAG}"
   docker push "fecca81/fact-claro-frontend:${FRONTEND_IMAGE_TAG}"
   ```
3. **En el server** (o re-deploy del stack en Portainer): actualizá los tags al
   mismo valor y levantá:
   ```bash
   docker compose pull && docker compose up -d
   ```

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
