-- Stage09: let the API role read back its own audit trail.
-- Migration 004 granted only INSERT on public.bs_audit (append-only), but
-- /v1/audit-trail and /v1/export-all SELECT from it, so both failed with
-- permission denied in production and the compliance-tools page (which
-- loaded every tool with Promise.all) showed nothing at all.
-- Owner-scoped like bs_records: a caller sees only rows for the actor GUC.
-- Idempotent so it can be re-run safely.

DROP POLICY IF EXISTS bs_audit_select_self ON public.bs_audit;
CREATE POLICY bs_audit_select_self ON public.bs_audit
 FOR SELECT TO "id-bidsmith-api"
 USING (owner=current_setting('bidsmith.actor',true));

GRANT SELECT,INSERT ON public.bs_audit TO "id-bidsmith-api";
