-- Runs once, on first container start, via the postgres image's
-- /docker-entrypoint-initdb.d/ mechanism.
--
-- The main POSTGRES_DB (default: aiops) is used by the backend service.
-- n8n needs its own database; this script creates it using the same
-- POSTGRES_USER credentials so a single Postgres container can serve both.

SELECT 'CREATE DATABASE n8n OWNER ' || current_user
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'n8n')
\gexec
