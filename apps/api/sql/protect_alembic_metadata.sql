-- Target: Supabase eduMentor (zxpendmigmdjethanlwe).
-- Maintenance metadata must not be accessible through client API roles.
-- Execute with the database owner after explicit approval.
-- Leaves database-owner access used by Alembic intact.
BEGIN;
ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.alembic_version FROM anon, authenticated;
COMMIT;

-- Verification: expected true, false, false, false, false.
SELECT
    relrowsecurity,
    has_table_privilege('anon', 'public.alembic_version', 'SELECT') AS anon_read,
    has_table_privilege('anon', 'public.alembic_version', 'UPDATE') AS anon_write,
    has_table_privilege('authenticated', 'public.alembic_version', 'SELECT') AS authenticated_read,
    has_table_privilege('authenticated', 'public.alembic_version', 'UPDATE') AS authenticated_write
FROM pg_class
WHERE oid = 'public.alembic_version'::regclass;
