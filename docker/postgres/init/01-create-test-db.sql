-- Creates the integration-test database on a FRESH data volume only
-- (docker-entrypoint-initdb.d scripts do not re-run on existing volumes).
-- Idempotent form so it can also be executed manually against a running DB.
SELECT 'CREATE DATABASE agent_engine_test OWNER agent_user'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'agent_engine_test')\gexec
