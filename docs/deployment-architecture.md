# Arquitectura de despliegue — fact-claro-api

> Estado: **propuesta** (decisiones de frontend, proxy y TLS ya tomadas; ver §4, §6 y §8).
> Objetivo: migrar de NiceGUI (deploy actual, lento e inestable) a FastAPI + frontend separado,
> corrigiendo de paso los problemas de performance y la forma de desplegar.

## 1. Contexto y problema actual

El sistema de facturación Claro hoy corre como una app **NiceGUI** (`fecca81/fact-claro-nicegui:0.1.1`)
desplegada en un servidor del trabajo con Portainer. Síntomas reportados:

- La **home tarda mucho**, no solo en la primera carga.
- Algunas acciones muestran el toast **"Connection lost"** aunque la app sigue andando.
- Otras apps del mismo host no presentan ese comportamiento.

### Diagnóstico

- **NiceGUI es server-driven sobre WebSocket**: mantiene una conexión persistente por usuario.
  El "Connection lost" es el toast de reconexión cuando se cae ese socket.
- El contenedor expone el **puerto directo, sin reverse proxy**. Eso descarta al proxy como causa
  del corte y apunta a dos culpables:
  1. **Event loop bloqueado**: una query lenta/sincrónica congela el proceso, no responde el ping
     del WebSocket a tiempo y el navegador cree que se cortó. Al desatascarse, reconecta solo.
  2. **Sin caché ni compresión** de estáticos (sin proxy, cada carga baja todo el JS/CSS de la app Python).
- La lentitud de la home con pocos datos casi nunca es el framework: es **queries bloqueantes**
  (posible N+1 o falta de índices) + **falta de caché HTTP** en los catálogos.

**Consecuencia**: migrar a FastAPI elimina el "Connection lost" por diseño (REST sin estado),
pero la causa de fondo (consultas + caché + despliegue) hay que atacarla aparte.

## 2. Arquitectura objetivo — 4 contenedores

```
                    Internet / LAN
                          │
                          ▼
                 ┌─────────────────┐
                 │  rpxy (Caddy)   │  ← única puerta de entrada (80/443)
                 │  TLS + caché +  │
                 │  gzip           │
                 └───────┬─────────┘
                         │
            ┌────────────┴────────────┐
            ▼                         ▼
   ┌─────────────────┐        ┌──────────────────┐
   │  frontend (web) │        │   app (FastAPI)  │
   │  estáticos SPA  │        │   API / backend  │
   └─────────────────┘        └────────┬─────────┘
                                       │
                                       ▼
                              ┌─────────────────┐
                              │    db (Postgres)│
                              └─────────────────┘
```

Reglas de red:

- Una red interna propia del stack (`fact_claro_net`).
- **Solo `rpxy` publica puertos** al host (80 y 443).
- `app`, `frontend` y `db` **no exponen puertos al exterior**: viven en la red interna.
  (En desarrollo local se puede mapear `5432` para inspeccionar la base, nunca en producción.)

| Contenedor | Imagen / rol | Puertos | Límites (inicial, ajustar tras medir) |
| --- | --- | --- | --- |
| `db` | `postgres:16-alpine` | interno `5432` | `mem_limit: 1g`, `cpus: "1.0"` |
| `app` | FastAPI (imagen propia) | interno `8000` | `mem_limit: 512m`, `cpus: "1.0"` |
| `frontend` | Reflex (compilado a estáticos) o estáticos | interno `3000` (o servido por rpxy) | `mem_limit: 256m`, `cpus: "0.5"` |
| `rpxy` | `caddy:2-alpine` | **80/443** | `mem_limit: 128m`, `cpus: "0.5"` |

Notas:

- **Healthcheck** en `db` (`pg_isready`) y en `app` (endpoint `/health`, ver §5). `restart: unless-stopped` en todos.
- **Volúmenes**: uno para los datos de Postgres (`fact_claro_pgdata`); el frontend, si es estático,
  se sirve sin volumen persistente (imagen inmutable o archivos montados en solo-lectura).

## 3. El proxy: qué cachea y qué no

**Sí cachea (gratis, por diseño):**

- Estáticos del frontend: bundle JS, CSS, imágenes, fuentes. Con `Cache-Control` de largo plazo
  para los assets con hash (`immutable`) y `ETag`/revalidación para el `index.html`.
- Compresión gzip/brotli automática.

**No cachea por defecto:**

- El JSON de la API. Cachear respuestas dinámicas a ciegas es peligroso (datos viejos o cruzados).

**Dónde se gana la home rápida (lo que el proxy NO resuelve solo):**

1. **Consultas e índices** (matar el N+1) — trabajo de backend, ver §5.
2. **Cabeceras de caché HTTP en endpoints de catálogo** (`conceptos`, `planes`, `cobranzas`,
   lista de `ciclos`): `Cache-Control: max-age=300` + `ETag`. Así navegador **y** proxy pueden
   servir sin tocar la base durante unos minutos.
3. **Redis delante de endpoints calientes** — solo si, tras medir, sigue haciendo falta. Es un
   **5º contenedor** que se agrega cuando se justifica, no desde el día uno.

## 4. Frontend: Reflex vs Flet (decisión)

### Decisión: **Reflex** (confirmada)

| Criterio | Reflex | Flet |
| --- | --- | --- |
| Modelo de UI | Compila Python → **React/Next.js real** (SPA) | Server-driven sobre **WebSocket** (como NiceGUI) |
| Riesgo "Connection lost" | Bajo (WebSocket solo para updates en vivo puntuales) | **Alto** (misma trampa que hoy) |
| Performance de carga | Bundle estático, cacheable por el proxy | Flutter web, bundle pesado, menos cacheable |
| Backend | FastAPI integrado (reusa el nuestro) | Proceso Python propio |
| Ideal para | Web con home pesada, facturación | Desktop/mobile + web con el mismo código |
| Curva de aprendizaje | Media | Baja |

**Veredicto**: **Reflex**, confirmado. Motivo: todo se escribe en Python y nadie domina React/JS,
así que descartamos el SPA en JS/TS; y Flet reintroduce la conexión persistente por WebSocket que
estamos migrando justamente para eliminar. Reflex compila a un React/Next.js real, pero **se escribe
en Python**: el bundle JS se genera solo, sin tocar React a mano.

## 5. Trabajo de backend necesario (performance)

1. **Connection pooling**: reutilizar conexiones a Postgres (una pool, no una conexión por request).
2. **Auditoría de consultas**: revisar N+1 e índices en catálogos, facturas, cobranzas y líneas.
3. **Cabeceras de caché** (`Cache-Control` + `ETag`) en los endpoints de catálogo de solo lectura.
4. **Endpoint `/health`** — ya existe (`{"status":"ok"}`) y se usa para el healthcheck del contenedor `app`.

## 6. TLS: acceso por IP interna (decidido)

El acceso es **IP interna de LAN**, sin dominio público, así que Let's Encrypt no aplica. La solución
es **`tls internal` de Caddy**: Caddy actúa como su propia CA, genera un certificado raíz y emite
certificados para la IP automáticamente, sin intervención manual.

- Cada usuario instala **una sola vez** el certificado raíz de Caddy en su navegador/equipo.
- De ahí en más, `https://<ip>` funciona con candado, sin warnings, para todos los servicios internos.
- El tráfico queda cifrado entre el navegador y el proxy; la credencial y el JWT dejan de viajar en claro.

Nota operativa: el root CA se genera **dentro del contenedor de Caddy** (no requiere instalar nada en el server). Lo único que hay que hacer es **confiarlo una vez en cada máquina cliente** (tarea de IT/el ingeniero, no tuya) y renovarlo cuando venza. Cero instalación en el host.

## 7. Plan de migración (fases)

- **Fase 0 (hoy)**: NiceGUI directo por puerto. Sigue funcionando mientras se migra.
- **Fase 1**: API FastAPI estable + healthcheck + pooling + índices/caché en catálogos.
- **Fase 2**: Stack de 4 contenedores con Caddy (TLS + caché + gzip) y red interna.
- **Fase 3**: Frontend Reflex compilado a estáticos, servido por Caddy.
- **Fase 4**: Retiro del contenedor NiceGUI una vez validado en paralelo.

**Modelo de entrega (roles)**: como no tenés permisos de instalación en el server, tu rol es
**construir y entregar** — escribir el `docker-compose`, el `Caddyfile` y el `env`, compilar la
imagen de la app y del frontend, y dejarlas en el registry. El **ingeniero** levanta el stack en
Portainer (sin que vos instales nada en el host). El único artefacto que se instala en clientes es
el root CA de Caddy, y también es tarea de IT/ingeniero.

## 8. Decisiones tomadas y pendientes

**Tomadas:**

1. Acceso por **IP interna** → TLS con **`tls internal` de Caddy** (§6).
2. Frontend → **Reflex** (se escribe en Python, sin React/JS) (§4).
3. Reverse proxy → **Caddy** (config mínima y `tls internal` nativo; Traefik solo aporta valor
   en Swarm/k8s con muchos servicios, que no es nuestro caso).

**Pendiente:**

1. Medir el host (`docker stats`, swap) para **fijar los límites de memoria/CPU** reales del compose.
