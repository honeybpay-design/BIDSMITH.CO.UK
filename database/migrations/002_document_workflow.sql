-- Apply transactionally as migration owner only, after 001_cdm.
-- Trusted API/worker service identities are not database tenants. RLS protects
-- against accidental cross-tenant access; a compromised service remains a risk.
CREATE TABLE documents.intake (
 tenant_id uuid NOT NULL, file_id uuid NOT NULL,
 actor_id uuid NOT NULL, blob_etag text NOT NULL,
 synthetic boolean NOT NULL DEFAULT false,
 state text NOT NULL DEFAULT 'quarantine' CHECK (state IN ('quarantine','queued','blocked','processed')),
 scan_evidence jsonb, created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,file_id), FOREIGN KEY(tenant_id,file_id) REFERENCES documents.files,
 FOREIGN KEY(tenant_id,actor_id) REFERENCES identity.memberships(tenant_id,user_id)
);
CREATE TABLE workflow.document_outbox (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL, file_id uuid NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(), sent_at timestamptz,
 next_attempt_at timestamptz NOT NULL DEFAULT now(),
 queue_name text NOT NULL CHECK (queue_name='extraction' OR queue_name ~ '^stage05-smoke-[a-f0-9]{12}$'),
 UNIQUE(tenant_id,file_id), FOREIGN KEY(tenant_id,file_id) REFERENCES documents.intake
);
ALTER TABLE documents.intake ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents.intake FORCE ROW LEVEL SECURITY;
ALTER TABLE workflow.document_outbox ENABLE ROW LEVEL SECURITY;
ALTER TABLE workflow.document_outbox FORCE ROW LEVEL SECURITY;
REVOKE ALL ON documents.intake,workflow.document_outbox FROM PUBLIC;
-- API context is set by the server AFTER verified session authentication.
-- No customer supplied actor ID; membership is checked on every transaction.
CREATE POLICY bs_doc_user_self ON identity.users FOR SELECT TO "id-bidsmith-api"
 USING (encode(sha256(convert_to(issuer||'|'||subject,'UTF8')),'hex')=current_setting('bidsmith.actor',true));
CREATE POLICY bs_doc_membership_self ON identity.memberships FOR SELECT TO "id-bidsmith-api"
 USING (active AND tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid
 AND user_id IN (SELECT id FROM identity.users));
CREATE POLICY bs_doc_api_read ON documents.files FOR SELECT TO "id-bidsmith-api"
 USING (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND EXISTS(SELECT 1 FROM identity.memberships m WHERE m.tenant_id=files.tenant_id));
CREATE POLICY bs_doc_api_write ON documents.files FOR INSERT TO "id-bidsmith-api"
 WITH CHECK (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND scan_status='quarantine' AND cdr_status='pending'
 AND EXISTS(SELECT 1 FROM identity.memberships m WHERE m.tenant_id=files.tenant_id AND m.role IN ('owner','admin','editor')));
CREATE POLICY bs_intake_api_read ON documents.intake FOR SELECT TO "id-bidsmith-api"
 USING (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND EXISTS(SELECT 1 FROM identity.memberships m WHERE m.tenant_id=intake.tenant_id));
CREATE POLICY bs_intake_api_write ON documents.intake FOR INSERT TO "id-bidsmith-api"
 WITH CHECK (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND synthetic AND state='quarantine' AND scan_evidence IS NULL
 AND EXISTS(SELECT 1 FROM identity.memberships m WHERE m.tenant_id=intake.tenant_id AND m.user_id=intake.actor_id AND m.role IN ('owner','admin','editor')));
CREATE POLICY bs_outbox_api_write ON workflow.document_outbox FOR INSERT TO "id-bidsmith-api"
 WITH CHECK (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND sent_at IS NULL
 AND EXISTS(SELECT 1 FROM documents.intake i WHERE i.tenant_id=document_outbox.tenant_id AND i.file_id=document_outbox.file_id AND i.synthetic));
CREATE POLICY bs_doc_api_audit ON audit.events FOR INSERT TO "id-bidsmith-api"
 WITH CHECK (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND EXISTS(SELECT 1 FROM identity.memberships m WHERE m.tenant_id=events.tenant_id AND m.user_id=events.actor_id));
-- Worker can discover pending opaque IDs from outbox. Access to document content
-- is scoped to the tenant in each transaction; intake remains synthetic-only.
CREATE POLICY bs_outbox_worker ON workflow.document_outbox FOR ALL TO "id-bidsmith-worker" USING(true) WITH CHECK(true);
CREATE POLICY bs_intake_worker ON documents.intake FOR ALL TO "id-bidsmith-worker"
 USING (synthetic AND tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid)
 WITH CHECK (synthetic AND tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid);
CREATE POLICY bs_files_worker ON documents.files FOR ALL TO "id-bidsmith-worker"
 USING (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND EXISTS(SELECT 1 FROM documents.intake i WHERE i.tenant_id=files.tenant_id AND i.file_id=files.id AND i.synthetic))
 WITH CHECK (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND EXISTS(SELECT 1 FROM documents.intake i WHERE i.tenant_id=files.tenant_id AND i.file_id=files.id AND i.synthetic));
CREATE POLICY bs_extractions_worker ON documents.extractions FOR ALL TO "id-bidsmith-worker"
 USING (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND EXISTS(SELECT 1 FROM documents.intake i WHERE i.tenant_id=extractions.tenant_id AND i.file_id=extractions.file_id AND i.synthetic))
 WITH CHECK (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND EXISTS(SELECT 1 FROM documents.intake i WHERE i.tenant_id=extractions.tenant_id AND i.file_id=extractions.file_id AND i.synthetic));
CREATE POLICY bs_evidence_worker ON evidence.items FOR ALL TO "id-bidsmith-worker"
 USING (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND EXISTS(SELECT 1 FROM documents.intake i WHERE i.tenant_id=items.tenant_id AND i.file_id=items.file_id AND i.synthetic))
 WITH CHECK (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND EXISTS(SELECT 1 FROM documents.intake i WHERE i.tenant_id=items.tenant_id AND i.file_id=items.file_id AND i.synthetic));
CREATE POLICY bs_audit_worker ON audit.events FOR INSERT TO "id-bidsmith-worker"
 WITH CHECK (tenant_id=nullif(current_setting('bidsmith.tenant',true),'')::uuid AND actor_id IS NULL);
GRANT USAGE ON SCHEMA identity,documents,workflow,audit TO "id-bidsmith-api";
GRANT SELECT ON identity.users,identity.memberships TO "id-bidsmith-api";
GRANT SELECT,INSERT ON documents.files,documents.intake TO "id-bidsmith-api";
GRANT INSERT ON workflow.document_outbox,audit.events TO "id-bidsmith-api";
GRANT USAGE ON SCHEMA documents,workflow,evidence,audit TO "id-bidsmith-worker";
GRANT SELECT,UPDATE ON documents.files,documents.intake,workflow.document_outbox TO "id-bidsmith-worker";
GRANT SELECT,INSERT ON documents.extractions,evidence.items TO "id-bidsmith-worker";
GRANT INSERT ON audit.events TO "id-bidsmith-worker";
