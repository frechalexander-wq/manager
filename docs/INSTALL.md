# NetScope Installation Guide (Debian 12 VM)

## 1. Prerequisites
- Proxmox VM: Debian 12, 4 vCPU, 6 GB RAM, 80 GB disk (`full` mode) or 2 GB RAM (`lite` mode).
- Docker Engine & Docker Compose plugin.

```bash
sudo apt update && sudo apt install -y git curl ca-certificates make
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
newgrp docker
```

## 2. Clone & Configure
```bash
sudo mkdir -p /opt/netscope && sudo chown $USER:$USER /opt/netscope
git clone https://github.com/frechalexander-wq/manager.git /opt/netscope
cd /opt/netscope
cp .env.example .env
make keygen
nano .env
```

## 3. Start Stack
```bash
make up          # Full stack including Greenbone/OpenVAS
# make up-lite   # Lite stack without Greenbone
```

Open `https://manager.malex.fun` (or `http://<vm-ip>:8081`), choose your language (DE/EN), and walk through the 8-step Setup Wizard.

## 4. Daily Backups (Cron)
```bash
chmod +x /opt/netscope/scripts/*.sh
(crontab -l 2>/dev/null; echo "0 2 * * * cd /opt/netscope && ./scripts/backup.sh") | crontab -
```
