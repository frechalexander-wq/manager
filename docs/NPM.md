# Nginx Proxy Manager (NPM) Configuration

Because NetScope uses WebSockets for the SSH terminal (`xterm.js`), VNC proxy (`noVNC`), and live Ansible logs, WebSockets **must** be enabled in NPM.

## Proxy Host Settings
- **Domain Names:** `manager.malex.fun`
- **Scheme:** `http`
- **Forward Hostname / IP:** `<IP-of-your-NetScope-VM>`
- **Forward Port:** `8081` (the `ui` Nginx container automatically proxies `/api/` and WebSockets to `api:8080`)
- **Block Common Exploits:** ON
- **Websockets Support:** **ON** (Required!)

## SSL Tab
- Select your existing `*.malex.fun` wildcard certificate (issued via DNS-01 challenge).
- Enable **Force SSL** and **HTTP/2 Support**.

## AdGuard Home DNS
- Your existing wildcard rewrite `*.malex.fun → <NPM-IP>` automatically routes `manager.malex.fun` locally without exposing port 80/443 externally.
