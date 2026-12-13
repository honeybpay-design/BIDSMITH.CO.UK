-- Stage08: customer External ID identity mapping and least-privilege foundation session store.
-- Apply once as the dedicated migration owner, after migrations 001-003.
-- The runtime identity never owns these tables and receives no broad schema/admin role.

CREATE POLICY bs_entra_user_insert ON identity.users
 FOR INSERT TO "id-bidsmith-api"
 WITH CHECK (
   encode(sha256(convert_to(issuer||'|'||subject,'UTF8')),'hex')
   = current_setting('bidsmith.actor',true)
 );
CREATE POLICY bs_entra_user_select ON identity.users
 FOR SELECT TO "id-bidsmith-api"
 USING (
   encode(sha256(convert_to(issuer||'|'||subject,'UTF8')),'hex')
   = current_setting('bidsmith.actor',true)
 );

-- Replace the earlier broad workspace-membership discovery policy. The API can
-- discover only active memberships belonging to the verified current user.
DROP POLICY IF EXISTS bs_ws_own_memberships ON identity.memberships;
CREATE POLICY bs_entra_membership_select ON identity.memberships
 FOR SELECT TO "id-bidsmith-api"
 USING (active AND user_id::text=current_setting('bidsmith.user_id',true));
CREATE POLICY bs_entra_membership_insert ON identity.memberships
 FOR INSERT TO "id-bidsmith-api"
 WITH CHECK (
   active AND role='owner'
   AND user_id::text=current_setting('bidsmith.user_id',true)
   AND tenant_id::text=current_setting('bidsmith.tenant',true)
 );

CREATE POLICY bs_entra_org_select ON identity.organisations
 FOR SELECT TO "id-bidsmith-api"
 USING (id::text=current_setting('bidsmith.tenant',true));
CREATE POLICY bs_entra_org_insert ON identity.organisations
 FOR INSERT TO "id-bidsmith-api"
 WITH CHECK (
   id::text=current_setting('bidsmith.tenant',true)
   AND length(btrim(name)) BETWEEN 1 AND 150
 );

GRANT USAGE ON SCHEMA identity TO "id-bidsmith-api";
GRANT SELECT,INSERT ON identity.users TO "id-bidsmith-api";
GRANT SELECT,INSERT ON identity.organisations TO "id-bidsmith-api";
GRANT SELECT,INSERT ON identity.memberships TO "id-bidsmith-api";

CREATE TABLE IF NOT EXISTS public.bs_records(
 id varchar(64) PRIMARY KEY,
 owner varchar(64) NOT NULL,
 kind varchar(32) NOT NULL,
 payload text NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_bs_records_owner ON public.bs_records(owner);

CREATE TABLE IF NOT EXISTS public.bs_sessions(
 id varchar(64) PRIMARY KEY,
 owner varchar(64) NOT NULL,
 expires bigint NOT NULL,
 user_id uuid,
 tenant_id uuid
);
ALTER TABLE public.bs_sessions ADD COLUMN IF NOT EXISTS user_id uuid;
ALTER TABLE public.bs_sessions ADD COLUMN IF NOT EXISTS tenant_id uuid;

CREATE TABLE IF NOT EXISTS public.bs_flows(
 id varchar(64) PRIMARY KEY,
 payload text NOT NULL,
 expires bigint NOT NULL
);

CREATE TABLE IF NOT EXISTS public.bs_audit(
 id varchar(64) PRIMARY KEY,
 owner varchar(64) NOT NULL,
 action varchar(64) NOT NULL,
 target varchar(64) NOT NULL,
 created varchar(40) NOT NULL
);

ALTER TABLE public.bs_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bs_records FORCE ROW LEVEL SECURITY;
ALTER TABLE public.bs_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bs_sessions FORCE ROW LEVEL SECURITY;
ALTER TABLE public.bs_flows ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bs_flows FORCE ROW LEVEL SECURITY;
ALTER TABLE public.bs_audit ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bs_audit FORCE ROW LEVEL SECURITY;

CREATE POLICY bs_records_select_self ON public.bs_records
 FOR SELECT TO "id-bidsmith-api"
 USING (owner=current_setting('bidsmith.actor',true));
CREATE POLICY bs_records_insert_self ON public.bs_records
 FOR INSERT TO "id-bidsmith-api"
 WITH CHECK (owner=current_setting('bidsmith.actor',true));
CREATE POLICY bs_records_update_self ON public.bs_records
 FOR UPDATE TO "id-bidsmith-api"
 USING (owner=current_setting('bidsmith.actor',true))
 WITH CHECK (owner=current_setting('bidsmith.actor',true));
CREATE POLICY bs_records_delete_self ON public.bs_records
 FOR DELETE TO "id-bidsmith-api"
 USING (owner=current_setting('bidsmith.actor',true));

CREATE POLICY bs_sessions_select_presented ON public.bs_sessions
 FOR SELECT TO "id-bidsmith-api"
 USING (id=current_setting('bidsmith.session_id',true));
CREATE POLICY bs_sessions_insert_self ON public.bs_sessions
 FOR INSERT TO "id-bidsmith-api"
 WITH CHECK (
   owner=current_setting('bidsmith.actor',true)
   AND user_id::text=current_setting('bidsmith.user_id',true)
   AND tenant_id::text=current_setting('bidsmith.tenant',true)
 );
CREATE POLICY bs_sessions_delete_presented ON public.bs_sessions
 FOR DELETE TO "id-bidsmith-api"
 USING (id=current_setting('bidsmith.session_id',true));

CREATE POLICY bs_flows_select_presented ON public.bs_flows
 FOR SELECT TO "id-bidsmith-api"
 USING (id=current_setting('bidsmith.flow_id',true));
CREATE POLICY bs_flows_insert_presented ON public.bs_flows
 FOR INSERT TO "id-bidsmith-api"
 WITH CHECK (id=current_setting('bidsmith.flow_id',true));
CREATE POLICY bs_flows_delete_presented ON public.bs_flows
 FOR DELETE TO "id-bidsmith-api"
 USING (id=current_setting('bidsmith.flow_id',true));

CREATE POLICY bs_audit_insert_self ON public.bs_audit
 FOR INSERT TO "id-bidsmith-api"
 WITH CHECK (owner=current_setting('bidsmith.actor',true));

REVOKE ALL ON public.bs_records,public.bs_sessions,public.bs_flows,public.bs_audit FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO "id-bidsmith-api";
GRANT SELECT,INSERT,UPDATE,DELETE ON public.bs_records TO "id-bidsmith-api";
GRANT SELECT,INSERT,DELETE ON public.bs_sessions TO "id-bidsmith-api";
GRANT SELECT,INSERT,DELETE ON public.bs_flows TO "id-bidsmith-api";
GRANT INSERT ON public.bs_audit TO "id-bidsmith-api";
