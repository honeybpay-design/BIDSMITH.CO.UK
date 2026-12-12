-- Additive CDM migration. Run as a dedicated migration owner, NOT an application identity.
-- Existing public.bs_* preview tables are deliberately untouched.
BEGIN;
CREATE SCHEMA IF NOT EXISTS identity;
CREATE SCHEMA IF NOT EXISTS procurement;
CREATE SCHEMA IF NOT EXISTS bidding;
CREATE SCHEMA IF NOT EXISTS documents;
CREATE SCHEMA IF NOT EXISTS evidence;
CREATE SCHEMA IF NOT EXISTS compliance;
CREATE SCHEMA IF NOT EXISTS intelligence;
CREATE SCHEMA IF NOT EXISTS workflow;
CREATE SCHEMA IF NOT EXISTS billing;
CREATE SCHEMA IF NOT EXISTS audit;
CREATE TABLE identity.organisations(id uuid PRIMARY KEY DEFAULT gen_random_uuid(), name text NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE identity.users(id uuid PRIMARY KEY DEFAULT gen_random_uuid(), issuer text NOT NULL, subject text NOT NULL, UNIQUE(issuer,subject));
CREATE TABLE identity.memberships(tenant_id uuid REFERENCES identity.organisations NOT NULL,user_id uuid REFERENCES identity.users NOT NULL, role text NOT NULL CHECK(role IN ('owner','admin','editor','reviewer','viewer')), active boolean NOT NULL DEFAULT true,PRIMARY KEY(tenant_id,user_id));
CREATE TABLE procurement.releases(source text NOT NULL,ocid text NOT NULL,release_id text NOT NULL,sha256 text NOT NULL CHECK(sha256 ~ '^[a-f0-9]{64}$'),published_at timestamptz NOT NULL,source_url text NOT NULL,raw jsonb NOT NULL,ingested_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(source,ocid,release_id,sha256));
CREATE INDEX releases_date_idx ON procurement.releases(published_at DESC);
CREATE TABLE procurement.ingestion_runs(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),source text NOT NULL,started_at timestamptz NOT NULL DEFAULT now(),completed_at timestamptz,row_count integer CHECK(row_count>=0),status text NOT NULL CHECK(status IN ('running','succeeded','failed','partial')),details jsonb NOT NULL DEFAULT '{}');
CREATE TABLE bidding.bids(tenant_id uuid REFERENCES identity.organisations NOT NULL,id uuid DEFAULT gen_random_uuid(),ocid text,title text NOT NULL,status text NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','review','approved','archived')),version integer NOT NULL DEFAULT 1 CHECK(version>0),PRIMARY KEY(tenant_id,id));
CREATE TABLE bidding.requirements(tenant_id uuid NOT NULL,id uuid DEFAULT gen_random_uuid(),bid_id uuid NOT NULL,body text NOT NULL,source_locator text NOT NULL,PRIMARY KEY(tenant_id,id),FOREIGN KEY(tenant_id,bid_id) REFERENCES bidding.bids);
CREATE TABLE bidding.responses(tenant_id uuid NOT NULL,id uuid DEFAULT gen_random_uuid(),requirement_id uuid NOT NULL,version integer NOT NULL CHECK(version>0),body text NOT NULL,PRIMARY KEY(tenant_id,id),UNIQUE(tenant_id,requirement_id,version),FOREIGN KEY(tenant_id,requirement_id) REFERENCES bidding.requirements);
CREATE TABLE documents.files(tenant_id uuid REFERENCES identity.organisations NOT NULL,id uuid DEFAULT gen_random_uuid(),blob_key text NOT NULL,sha256 text NOT NULL CHECK(sha256 ~ '^[a-f0-9]{64}$'),scan_status text NOT NULL DEFAULT 'quarantine' CHECK(scan_status IN ('quarantine','clean','blocked','error')),cdr_status text NOT NULL DEFAULT 'pending' CHECK(cdr_status IN ('pending','sanitised','blocked','error')),PRIMARY KEY(tenant_id,id),UNIQUE(tenant_id,blob_key));
CREATE TABLE documents.extractions(tenant_id uuid NOT NULL,id uuid DEFAULT gen_random_uuid(),file_id uuid NOT NULL,engine text NOT NULL,engine_version text NOT NULL,content jsonb NOT NULL,PRIMARY KEY(tenant_id,id),FOREIGN KEY(tenant_id,file_id) REFERENCES documents.files);
CREATE TABLE evidence.items(tenant_id uuid NOT NULL,id uuid DEFAULT gen_random_uuid(),file_id uuid NOT NULL,locator text NOT NULL,claim text NOT NULL,status text NOT NULL DEFAULT 'unverified' CHECK(status IN ('unverified','verified','rejected')),PRIMARY KEY(tenant_id,id),FOREIGN KEY(tenant_id,file_id) REFERENCES documents.files);
CREATE TABLE evidence.citations(tenant_id uuid NOT NULL,response_id uuid NOT NULL,evidence_id uuid NOT NULL,PRIMARY KEY(tenant_id,response_id,evidence_id),FOREIGN KEY(tenant_id,response_id) REFERENCES bidding.responses,FOREIGN KEY(tenant_id,evidence_id) REFERENCES evidence.items);
CREATE TABLE compliance.sources(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),reference text NOT NULL,source_url text NOT NULL UNIQUE,jurisdiction text NOT NULL);
CREATE TABLE compliance.versions(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),source_id uuid REFERENCES compliance.sources NOT NULL,sha256 text NOT NULL CHECK(sha256 ~ '^[a-f0-9]{64}$'),published_at date,effective_from date,legal_status text NOT NULL,impact text,reviewed_at timestamptz,UNIQUE(source_id,sha256));
CREATE TABLE compliance.rules(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),version_id uuid REFERENCES compliance.versions NOT NULL,rule_key text NOT NULL,definition jsonb NOT NULL,enabled boolean NOT NULL DEFAULT false,UNIQUE(version_id,rule_key));
CREATE TABLE intelligence.runs(tenant_id uuid REFERENCES identity.organisations NOT NULL,id uuid DEFAULT gen_random_uuid(),deployment text NOT NULL,model_version text,task text NOT NULL,input_hash text NOT NULL,output_hash text,status text NOT NULL,input_tokens bigint CHECK(input_tokens>=0),output_tokens bigint CHECK(output_tokens>=0),created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(tenant_id,id));
CREATE TABLE workflow.reviews(tenant_id uuid NOT NULL,id uuid DEFAULT gen_random_uuid(),response_id uuid NOT NULL,reviewer_id uuid NOT NULL,decision text NOT NULL CHECK(decision IN ('approve','reject','revise')),created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(tenant_id,id),FOREIGN KEY(tenant_id,response_id) REFERENCES bidding.responses,FOREIGN KEY(tenant_id,reviewer_id) REFERENCES identity.memberships(tenant_id,user_id));
CREATE TABLE billing.subscriptions(tenant_id uuid REFERENCES identity.organisations NOT NULL,id uuid DEFAULT gen_random_uuid(),stripe_subscription_id text NOT NULL UNIQUE,status text NOT NULL,PRIMARY KEY(tenant_id,id));
CREATE TABLE billing.webhook_events(event_id text PRIMARY KEY,received_at timestamptz NOT NULL DEFAULT now(),processed_at timestamptz);
CREATE TABLE audit.events(tenant_id uuid REFERENCES identity.organisations NOT NULL,id uuid DEFAULT gen_random_uuid(),actor_id uuid,action text NOT NULL,target text NOT NULL,details jsonb NOT NULL DEFAULT '{}',created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(tenant_id,id));
-- Fail closed: no policies and no grants for runtime yet. Future policies must use verified membership and transaction context.
DO $$ DECLARE t text; BEGIN FOREACH t IN ARRAY ARRAY['identity.organisations','identity.users','identity.memberships','bidding.bids','bidding.requirements','bidding.responses','documents.files','documents.extractions','evidence.items','evidence.citations','intelligence.runs','workflow.reviews','billing.subscriptions','audit.events'] LOOP EXECUTE 'ALTER TABLE '||t||' ENABLE ROW LEVEL SECURITY'; EXECUTE 'ALTER TABLE '||t||' FORCE ROW LEVEL SECURITY'; END LOOP; END $$;
REVOKE ALL ON ALL TABLES IN SCHEMA identity,procurement,bidding,documents,evidence,compliance,intelligence,workflow,billing,audit FROM PUBLIC;
COMMIT;
