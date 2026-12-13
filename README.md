# NetScope

Self-hosted network inventory, vulnerability scanner, throughput monitor, remote-access hub (SSH/VNC/RDP), and Ansible update manager with a customizable bilingual (DE/EN) dashboard.

## Features
- **Discovery & Inventory:** Nmap (`safe` / `full` profiles), TP-Link Omada v5 API, Proxmox VE API, FreeIPA LDAP, and HTTP firmware probing.
- **Security:** Greenbone/OpenVAS integration (full mode), Nmap+NVD (lite mode), built-in misconfiguration checks (Telnet, SMBv1, weak TLS, SNMP public), HTML/JSON reports.
- **Updates:** Dynamic Ansible inventory generation + playbooks for Debian/Ubuntu (`apt`), RHEL/Fedora (`dnf`), Windows (`PSWindowsUpdate` + `winget` over WinRM/NTLM), and macOS (read-only status).
- **Remote Access:** Built-in SSH (`xterm.js`), built-in VNC (`noVNC` WebSocket proxy), and Apache Guacamole REST API for RDP.
- **Monitoring:** SNMPv3 (`authNoPriv` / `authPriv`) switch counter polling, Proxmox guest RRD metrics, VictoriaMetrics TSDB, and on-demand `iperf3` tests.
- **Dashboard:** Drag & Drop widgets (`react-grid-layout`), multiple views, Dark/Light mode, DE/EN language switch, and an 8-step Setup Wizard.

## Quickstart
```bash
cp .env.example .env
make keygen   # paste generated keys into .env
make up       # full mode (with Greenbone/OpenVAS)
# or: make up-lite  (lightweight mode without Greenbone)
```

## Documentation
- [Installation Guide](docs/INSTALL.md)
- [Keycloak OIDC & MFA Setup](docs/KEYCLOAK.md)
- [Omada SG2428LP SNMPv3 Setup](docs/OMADA-SNMP.md)
- [Nginx Proxy Manager (NPM) & WebSockets](docs/NPM.md)
- [Plugin Architecture](docs/PLUGINS.md)

## License
GNU Affero General Public License v3.0 (AGPLv3). See `LICENSE` and `NOTICE`.
