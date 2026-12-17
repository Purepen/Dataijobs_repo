-- PLAN 9.1: the public API reads through a role that can only SELECT. NOLOGIN, so no new secret exists: the API
-- connects with DATABASE_URL and runs `SET ROLE dataijob_read` + read-only transactions on every connection.
-- Roles are cluster-wide (the test database shares them), hence the existence check.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dataijob_read') THEN
        CREATE ROLE dataijob_read NOLOGIN;
    END IF;
END $$;
GRANT dataijob_read TO CURRENT_USER;
GRANT USAGE ON SCHEMA public TO dataijob_read;
GRANT SELECT ON jobs, companies, sources, runs TO dataijob_read;
