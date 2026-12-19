"""Regression: compliance tools blanked live because bs_audit was INSERT-only.

Migration 004 granted the API role INSERT on public.bs_audit but no SELECT
policy/grant, while /v1/audit-trail and /v1/export-all SELECT from it. The
permission-denied read aborted the transaction (breaking export-all) and the
UI's Promise.all hid every other tool, including records just created.
These static checks pin the fix in place; RLS itself is verified against
PostgreSQL by database/tools/stage08_apply.py at apply time.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_migration_005_grants_owner_scoped_audit_select():
    sql = (ROOT / "database/migrations/005_audit_select.sql").read_text()
    assert "CREATE POLICY bs_audit_select_self ON public.bs_audit" in sql
    assert "FOR SELECT" in sql
    assert "owner=current_setting('bidsmith.actor',true)" in sql
    assert 'GRANT SELECT,INSERT ON public.bs_audit TO "id-bidsmith-api"' in sql


def test_apply_tool_applies_and_verifies_005():
    tool = (ROOT / "database/tools/stage08_apply.py").read_text()
    assert "005_audit_select" in tool
    assert '"bs_audit_select_self"' in tool
    assert "has_table_privilege('id-bidsmith-api','public.bs_audit','SELECT')" in tool


def test_audit_list_degrades_inside_savepoint():
    app = (ROOT / "backend/app.py").read_text()
    assert "with c.begin_nested():" in app
    assert "apply migration 005_audit_select" in app


def test_trust_features_loads_tools_independently():
    page = (ROOT / "web/src/pages/TrustFeatures.jsx").read_text()
    assert "Promise.allSettled" in page
    assert "Promise.all([" not in page
