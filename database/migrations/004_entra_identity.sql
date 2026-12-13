-- Stage08: allow the verified Entra callback to register only its own stable OIDC identity.
-- No automatic tenant membership is granted. Tenant membership must be provisioned separately.
CREATE POLICY bs_entra_user_insert ON identity.users
 FOR INSERT TO "id-bidsmith-api"
 WITH CHECK (
   encode(sha256(convert_to(issuer||'|'||subject,'UTF8')),'hex')
   = current_setting('bidsmith.actor',true)
 );
GRANT INSERT ON identity.users TO "id-bidsmith-api";
