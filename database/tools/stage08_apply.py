"""Apply Stage08 migration 004 as the existing PostgreSQL Entra administrator.

The access token is read from the environment and is never printed or persisted.
"""
import hashlib
import os
from pathlib import Path

import psycopg


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "database" / "migrations" / "004_entra_identity.sql"
REQUIRED = (
    "identity.users",
    "identity.memberships",
    "documents.intake",
    "workflow.document_outbox",
    "workflow.review_cases",
    "workflow.review_snapshots",
    "workflow.review_decisions",
)


def main():
    host = os.environ["PGHOST"]
    admin = os.environ["PGADMIN"]
    token = os.environ.pop("PGADMIN_TOKEN")
    body = MIGRATION.read_text(encoding="utf-8")
    checksum = hashlib.sha256(body.encode("utf-8")).hexdigest()

    with psycopg.connect(
        host=host,
        dbname="bidsmith",
        user=admin,
        password=token,
        sslmode="verify-full",
        sslrootcert="/etc/ssl/certs/ca-certificates.crt",
        connect_timeout=15,
    ) as conn:
        role = conn.execute(
            "SELECT rolsuper,rolcreatedb,rolcreaterole,rolbypassrls,"
            "pg_has_role(rolname,'azure_pg_admin','MEMBER') "
            "FROM pg_roles WHERE rolname='id-bidsmith-api'"
        ).fetchone()
        if role is None or any(role):
            raise RuntimeError("API role is missing or has elevated PostgreSQL privileges")

        missing = []
        for name in REQUIRED:
            if conn.execute("SELECT to_regclass(%s)", (name,)).fetchone()[0] is None:
                missing.append(name)
        if missing:
            raise RuntimeError("Prerequisite migrations 001-003 are incomplete: " + ", ".join(missing))

        for name in ("identity.users", "identity.memberships", "workflow.review_cases",
                     "workflow.review_snapshots", "workflow.review_decisions"):
            row = conn.execute(
                "SELECT c.relrowsecurity,c.relforcerowsecurity "
                "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname=%s AND c.relname=%s",
                tuple(name.split(".", 1)),
            ).fetchone()
            if row != (True, True):
                raise RuntimeError("Prerequisite table is not FORCE RLS: " + name)

        conn.execute("CREATE SCHEMA IF NOT EXISTS bidsmith_meta")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS bidsmith_meta.migrations "
            "(version text PRIMARY KEY,sha256 text NOT NULL,applied_at timestamptz NOT NULL DEFAULT now())"
        )
        conn.execute("SELECT pg_advisory_xact_lock(72202708)")
        previous = conn.execute(
            "SELECT sha256 FROM bidsmith_meta.migrations WHERE version='004_entra_identity'"
        ).fetchone()

        if previous is None:
            conn.execute(body, prepare=False)
            conn.execute(
                "INSERT INTO bidsmith_meta.migrations(version,sha256) VALUES ('004_entra_identity',%s)",
                (checksum,),
            )
        elif previous[0] != checksum:
            raise RuntimeError("Migration checksum mismatch; stopped without changing the schema")

        # Migration 005: audit-trail read-back (bs_audit SELECT policy+grant).
        # Without it /v1/audit-trail and /v1/export-all are permission-denied.
        body005 = (ROOT / "database" / "migrations" / "005_audit_select.sql").read_text(encoding="utf-8")
        checksum005 = hashlib.sha256(body005.encode("utf-8")).hexdigest()
        previous005 = conn.execute(
            "SELECT sha256 FROM bidsmith_meta.migrations WHERE version='005_audit_select'"
        ).fetchone()
        if previous005 is None:
            conn.execute(body005, prepare=False)
            conn.execute(
                "INSERT INTO bidsmith_meta.migrations(version,sha256) VALUES ('005_audit_select',%s)",
                (checksum005,),
            )
        elif previous005[0] != checksum005:
            raise RuntimeError("Migration 005 checksum mismatch; stopped without changing the schema")

        for name in ("bs_records", "bs_sessions", "bs_flows", "bs_audit"):
            row = conn.execute(
                "SELECT c.relrowsecurity,c.relforcerowsecurity "
                "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname='public' AND c.relname=%s",
                (name,),
            ).fetchone()
            if row != (True, True):
                raise RuntimeError("Stage08 RLS is not enabled and forced on public." + name)

        expected_policies = {
            "bs_entra_user_insert", "bs_entra_user_select",
            "bs_entra_org_select", "bs_entra_org_insert",
            "bs_entra_membership_select", "bs_entra_membership_insert",
            "bs_records_select_self", "bs_records_insert_self",
            "bs_records_update_self", "bs_records_delete_self",
            "bs_sessions_select_presented", "bs_sessions_insert_self",
            "bs_sessions_delete_presented",
            "bs_flows_select_presented", "bs_flows_insert_presented",
            "bs_flows_delete_presented", "bs_audit_insert_self",
            "bs_audit_select_self",
        }
        policies = {
            row[0] for row in conn.execute(
                "SELECT policyname FROM pg_policies "
                "WHERE policyname = ANY(%s)",
                (list(expected_policies),),
            ).fetchall()
        }
        if policies != expected_policies:
            raise RuntimeError("Stage08 policy verification failed: " +
                               ", ".join(sorted(expected_policies - policies)))

        identity_grants = conn.execute(
            "SELECT has_table_privilege('id-bidsmith-api','identity.users','SELECT'),"
            "has_table_privilege('id-bidsmith-api','identity.users','INSERT'),"
            "has_table_privilege('id-bidsmith-api','identity.organisations','SELECT'),"
            "has_table_privilege('id-bidsmith-api','identity.organisations','INSERT'),"
            "has_table_privilege('id-bidsmith-api','identity.memberships','SELECT'),"
            "has_table_privilege('id-bidsmith-api','identity.memberships','INSERT')"
        ).fetchone()
        if identity_grants != (True, True, True, True, True, True):
            raise RuntimeError("Stage08 verified identity, organisation and membership grants are incomplete")

        session_columns = conn.execute(
            "SELECT count(*) FROM information_schema.columns "
            "WHERE table_schema='public' AND table_name='bs_sessions' "
            "AND column_name IN ('user_id','tenant_id')"
        ).fetchone()[0]
        if session_columns != 2:
            raise RuntimeError("Stage08 session membership columns are incomplete")

        grants = conn.execute(
            "SELECT has_table_privilege('id-bidsmith-api','public.bs_records','SELECT'),"
            "has_table_privilege('id-bidsmith-api','public.bs_records','INSERT'),"
            "has_table_privilege('id-bidsmith-api','public.bs_sessions','DELETE'),"
            "has_table_privilege('id-bidsmith-api','public.bs_flows','DELETE'),"
            "has_table_privilege('id-bidsmith-api','public.bs_audit','INSERT'),"
            "has_table_privilege('id-bidsmith-api','public.bs_audit','SELECT')"
        ).fetchone()
        if grants != (True, True, True, True, True, True):
            raise RuntimeError("Stage08 API database grants are incomplete")

    del token
    print("STAGE08_DB_MIGRATION_PASS version=004_entra_identity+005_audit_select rls=FORCED")
    print("Migration installs policies only; customer organisation and Owner membership are created after a verified sign-up.")


if __name__ == "__main__":
    main()
