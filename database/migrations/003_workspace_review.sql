-- Stage07 closed synthetic review lifecycle. Migration owner only, after 002.
CREATE TABLE workflow.review_cases (
 tenant_id uuid NOT NULL REFERENCES identity.organisations(id), id uuid NOT NULL,
 author_id uuid NOT NULL, current_version integer NOT NULL CHECK(current_version>0),
 label text NOT NULL CHECK(label IN ('stage06-evidence','deterministic-fixture')),
 synthetic boolean NOT NULL CHECK(synthetic), created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,author_id) REFERENCES identity.memberships(tenant_id,user_id)
);
CREATE TABLE workflow.review_snapshots (
 tenant_id uuid NOT NULL, case_id uuid NOT NULL, version integer NOT NULL CHECK(version>0),
 snapshot_sha256 text NOT NULL CHECK(snapshot_sha256 ~ '^[a-f0-9]{64}$'),
 gate text NOT NULL CHECK(gate IN ('BLOCKED','HUMAN_REVIEW_REQUIRED')),
 snapshot jsonb NOT NULL CHECK(snapshot->>'synthetic'='true'), created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,case_id,version), UNIQUE(tenant_id,case_id,version,snapshot_sha256),
 FOREIGN KEY(tenant_id,case_id) REFERENCES workflow.review_cases(tenant_id,id)
);
CREATE TABLE workflow.review_decisions (
 tenant_id uuid NOT NULL, case_id uuid NOT NULL, version integer NOT NULL,
 snapshot_sha256 text NOT NULL, reviewer_id uuid NOT NULL,
 decision text NOT NULL CHECK(decision IN ('approve','reject')), created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,case_id,version), FOREIGN KEY(tenant_id,case_id,version,snapshot_sha256) REFERENCES workflow.review_snapshots(tenant_id,case_id,version,snapshot_sha256),
 FOREIGN KEY(tenant_id,reviewer_id) REFERENCES identity.memberships(tenant_id,user_id)
);
ALTER TABLE workflow.review_cases ENABLE ROW LEVEL SECURITY;
ALTER TABLE workflow.review_cases FORCE ROW LEVEL SECURITY;
ALTER TABLE workflow.review_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE workflow.review_snapshots FORCE ROW LEVEL SECURITY;
ALTER TABLE workflow.review_decisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE workflow.review_decisions FORCE ROW LEVEL SECURITY;
REVOKE ALL ON workflow.review_cases,workflow.review_snapshots,workflow.review_decisions FROM PUBLIC;
-- Discover only the current authenticated user's own memberships, not other users.
CREATE POLICY bs_ws_own_memberships ON identity.memberships FOR SELECT TO "id-bidsmith-api"
 USING (active AND nullif(current_setting('bidsmith.tenant',true),'') IS NULL AND user_id IN (SELECT id FROM identity.users));
CREATE POLICY bs_ws_cases_api ON workflow.review_cases FOR SELECT TO "id-bidsmith-api"
 USING (synthetic AND tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND EXISTS(SELECT 1 FROM identity.memberships m WHERE m.tenant_id=review_cases.tenant_id));
CREATE POLICY bs_ws_snapshots_api ON workflow.review_snapshots FOR SELECT TO "id-bidsmith-api"
 USING (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND EXISTS(SELECT 1 FROM workflow.review_cases c WHERE (c.tenant_id,c.id)=(review_snapshots.tenant_id,review_snapshots.case_id)));
CREATE POLICY bs_ws_decisions_api ON workflow.review_decisions FOR SELECT TO "id-bidsmith-api"
 USING (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND EXISTS(SELECT 1 FROM workflow.review_cases c WHERE (c.tenant_id,c.id)=(review_decisions.tenant_id,review_decisions.case_id)));
CREATE POLICY bs_ws_decide ON workflow.review_decisions FOR INSERT TO "id-bidsmith-api"
 WITH CHECK (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND EXISTS(
 SELECT 1 FROM workflow.review_cases c JOIN workflow.review_snapshots s ON (s.tenant_id,s.case_id,s.version)=(c.tenant_id,c.id,c.current_version)
 JOIN identity.memberships m ON m.tenant_id=c.tenant_id
 WHERE (c.tenant_id,c.id,c.current_version)=(review_decisions.tenant_id,review_decisions.case_id,review_decisions.version)
 AND s.snapshot_sha256=review_decisions.snapshot_sha256 AND m.user_id=review_decisions.reviewer_id AND m.role='reviewer' AND m.user_id<>c.author_id
 AND (review_decisions.decision='reject' OR s.gate='HUMAN_REVIEW_REQUIRED')));
CREATE POLICY bs_ws_cases_worker ON workflow.review_cases FOR ALL TO "id-bidsmith-worker"
 USING (synthetic AND tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid)
 WITH CHECK (synthetic AND tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid);
CREATE POLICY bs_ws_snapshots_worker ON workflow.review_snapshots FOR ALL TO "id-bidsmith-worker"
 USING (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND EXISTS(SELECT 1 FROM workflow.review_cases c WHERE (c.tenant_id,c.id)=(review_snapshots.tenant_id,review_snapshots.case_id)))
 WITH CHECK (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND EXISTS(SELECT 1 FROM workflow.review_cases c WHERE (c.tenant_id,c.id)=(review_snapshots.tenant_id,review_snapshots.case_id)));
GRANT SELECT ON workflow.review_cases,workflow.review_snapshots,workflow.review_decisions TO "id-bidsmith-api";
GRANT INSERT ON workflow.review_decisions TO "id-bidsmith-api";
GRANT SELECT,INSERT ON workflow.review_cases,workflow.review_snapshots TO "id-bidsmith-worker";
GRANT UPDATE(current_version) ON workflow.review_cases TO "id-bidsmith-worker";
-- No UPDATE or DELETE on snapshots/decisions or audit events for API/worker.
