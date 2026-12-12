-- Run inside database bidsmith as an authorised Entra database administrator, from a private-network host.
-- Prerequisite: provision id-bidsmith-api as a non-admin Entra principal in postgres first.
-- Not applied automatically. Review before running. Do not grant runtime administrator rights.
BEGIN;
CREATE TABLE IF NOT EXISTS bs_records(id varchar(64) PRIMARY KEY, owner varchar(64) NOT NULL, kind varchar(32) NOT NULL, payload text NOT NULL);
CREATE INDEX IF NOT EXISTS ix_bs_records_owner ON bs_records(owner);
CREATE TABLE IF NOT EXISTS bs_sessions(id varchar(64) PRIMARY KEY, owner varchar(64) NOT NULL, expires bigint NOT NULL);
CREATE TABLE IF NOT EXISTS bs_flows(id varchar(64) PRIMARY KEY, payload text NOT NULL, expires bigint NOT NULL);
CREATE TABLE IF NOT EXISTS bs_audit(id varchar(64) PRIMARY KEY, owner varchar(64) NOT NULL, action varchar(64) NOT NULL, target varchar(64) NOT NULL, created varchar(40) NOT NULL);
GRANT SELECT, INSERT, UPDATE, DELETE ON bs_records, bs_sessions, bs_flows TO "id-bidsmith-api";
GRANT INSERT ON bs_audit TO "id-bidsmith-api";
COMMIT;
-- Application-layer owner isolation only; PostgreSQL RLS and organisation RBAC remain launch blockers.
