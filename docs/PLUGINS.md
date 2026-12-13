# NetScope Plugin Architecture

Every external integration inherits from a base class in `backend/netscope/integrations/base.py` and registers itself with `@register`:

- `router/`: `RouterIntegration` (`omada.py`, `opnsense.py`, `unifi.py`, `generic_snmp.py`)
- `virt/`: `VirtIntegration` (`proxmox.py`)
- `identity/`: `IdentityIntegration` (`freeipa.py`)
- `remote/`: `RemoteIntegration` (`builtin_ssh.py`, `builtin_vnc.py`, `guacamole.py`)
- `exec/`: `ExecIntegration` (`ansible_ssh.py`)
- `vuln/`: `VulnIntegration` (`greenbone.py`, `nmap_nvd.py`)

Drop a new `.py` file into the matching subfolder, decorate the class with `@register`, and `autodiscover()` will automatically expose its `config_fields` and `secret_fields` in the UI and Setup Wizard.
