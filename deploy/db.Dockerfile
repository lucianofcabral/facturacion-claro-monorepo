# Postgres con el esquema (create_tables.sql) horneado en la imagen.
# Evita el bind-mount de archivo relativo en Portainer. Producción no lleva
# seed: la base arranca vacía de datos (el admin se crea a mano).
FROM postgres:16-alpine

COPY sql/create_tables.sql /docker-entrypoint-initdb.d/01_create_tables.sql
