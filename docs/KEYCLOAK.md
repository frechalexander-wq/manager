# Keycloak OIDC & MFA Setup (Realm `malex`)

1. Open Keycloak Admin Console and select realm **`malex`**.
2. Create three Realm Roles:
   - `netscope-user` (Read-only default: inventory, graphs, findings)
   - `netscope-operator` (Can trigger scans, updates, and remote sessions)
   - `netscope-emergency-admin` (Full access: credentials, integrations, audit logs)
3. Go to **Clients → Create client**:
   - Client ID: `netscope`
   - Client authentication: **ON**
   - Standard flow: **ON**
   - Valid redirect URIs: `https://manager.malex.fun/*`
   - Web origins: `https://manager.malex.fun`
4. Copy the secret from **Credentials** into `.env` (`OIDC_CLIENT_SECRET`).
5. Enforce MFA (OTP / WebAuthn) under **Authentication → Required Actions → Configure OTP**.
6. Assign your regular user `netscope-user` (and `netscope-operator` if desired) and create a separate break-glass account with `netscope-emergency-admin`.

Alternatively run `./scripts/keycloak-setup.sh`.
