#!/usr/bin/env bash
# Creates or updates the NetScope OIDC client & roles in Keycloak via REST API.
set -euo pipefail

KEYCLOAK_URL="${KEYCLOAK_URL:-https://auth.malex.fun}"
REALM="${REALM:-malex}"
PUBLIC_URL="${PUBLIC_URL:-https://manager.malex.fun}"
ADMIN_USER="${ADMIN_USER:-admin}"

read -rsp "Keycloak admin password: " ADMIN_PASS
echo

TOKEN=$(curl -sf -X POST "${KEYCLOAK_URL}/realms/master/protocol/openid-connect/token"   -d "client_id=admin-cli"   -d "username=${ADMIN_USER}"   -d "password=${ADMIN_PASS}"   -d "grant_type=password" | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

echo "==> Creating Realm roles (netscope-user, netscope-operator, netscope-emergency-admin)"
for ROLE in netscope-user netscope-operator netscope-emergency-admin; do
  curl -sf -X POST "${KEYCLOAK_URL}/admin/realms/${REALM}/roles"     -H "Authorization: Bearer ${TOKEN}"     -H "Content-Type: application/json"     -d "{"name":"${ROLE}"}" >/dev/null || true
done

echo "==> Creating OIDC client 'netscope' with Redirect URI ${PUBLIC_URL}/*"
curl -sf -X POST "${KEYCLOAK_URL}/admin/realms/${REALM}/clients"   -H "Authorization: Bearer ${TOKEN}"   -H "Content-Type: application/json"   -d "{
    "clientId": "netscope",
    "enabled": true,
    "protocol": "openid-connect",
    "publicClient": false,
    "standardFlowEnabled": true,
    "redirectUris": ["${PUBLIC_URL}/*"],
    "webOrigins": ["${PUBLIC_URL}"]
  }" >/dev/null || echo "Client already exists — verify redirect URIs in Keycloak UI."

echo "Done. Copy the client secret from Keycloak -> Clients -> netscope -> Credentials into your .env."
