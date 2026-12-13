# TP-Link Omada Controller v5 & SG2428LP SNMPv3 Setup

## 1. Local Viewer Account (Omada API)
Cloud accounts do not work reliably with the local Omada v5 API.
1. Open Omada Controller → **Settings → Admins → Add New Admin**.
2. Role: **Viewer** (Read-only).
3. Account Type: **Local User** (e.g. `netscope-viewer`).
4. Enter these credentials in NetScope Setup Wizard Step 3.

## 2. SNMPv3 (`authNoPriv` / SHA) on SG2428LP
1. Open Omada Controller → **Settings → Services → SNMP**.
2. Enable **SNMPv3**.
3. Create a Read-Only View (`netscope-ro`) for OID subtree `1.3.6.1`.
4. Create an SNMPv3 User:
   - Security Level: `authNoPriv` (or `authPriv` if supported by firmware)
   - Auth Protocol: **SHA** (avoid MD5)
   - Generate a strong auth password via `openssl rand -hex 16`.
5. Restrict access via **SNMP ACL** to the IP address of your NetScope VM.
