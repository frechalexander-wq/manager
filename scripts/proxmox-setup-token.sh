#!/usr/bin/env bash
# Run directly on your Proxmox VE host to create the NetScope API user & token.
set -euo pipefail

USER_ID="netscope@pve"
TOKEN_NAME="netscope"
ROLE_NAME="NetScopeRole"

echo "==> Creating role ${ROLE_NAME} (read metrics + VM/LXC inventory + APT check)"
pveum role add "${ROLE_NAME}" -privs "VM.Audit Sys.Audit Datastore.Audit Sys.Modify" 2>/dev/null ||   pveum role modify "${ROLE_NAME}" -privs "VM.Audit Sys.Audit Datastore.Audit Sys.Modify"

echo "==> Creating user ${USER_ID}"
pveum user add "${USER_ID}" --comment "NetScope monitoring & update inventory" 2>/dev/null || true

echo "==> Assigning permissions on /"
pveum aclmod / -user "${USER_ID}" -role "${ROLE_NAME}"

echo "==> Generating API token (save the secret shown below!):"
pveum user token add "${USER_ID}" "${TOKEN_NAME}" --privsep 0
