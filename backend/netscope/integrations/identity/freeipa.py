from ldap3 import Server, Connection, SUBTREE, Tls
import ssl, asyncio
from ..base import IdentityIntegration, ConfigField, TestResult
from ..registry import register


@register
class FreeIPAIntegration(IdentityIntegration):
    name = "freeipa"
    display_name = "FreeIPA (LDAP host inventory)"
    config_fields = [
        ConfigField("server", "LDAP URL", "LDAP-URL",
                    default="ldaps://dc01.malex.fun"),
        ConfigField("base_dn", "Base DN", "Base DN", default="dc=malex,dc=fun"),
        ConfigField("verify_tls", "Verify TLS", "TLS prüfen", type="bool",
                    default=True, required=False),
    ]
    secret_fields = [
        ConfigField("bind_dn", "Bind DN", "Bind DN",
                    default="uid=netscope,cn=users,cn=accounts,dc=malex,dc=fun"),
        ConfigField("bind_pw", "Bind password", "Bind-Passwort", type="password"),
    ]

    def _conn(self) -> Connection:
        tls = Tls(validate=ssl.CERT_REQUIRED if self.config.get("verify_tls", True)
                  else ssl.CERT_NONE)
        srv = Server(self.config["server"], use_ssl=True, tls=tls, get_info="ALL")
        return Connection(srv, self.secrets["bind_dn"],
                          self.secrets["bind_pw"], auto_bind=True)

    async def test(self) -> TestResult:
        try:
            hosts = await self.list_hosts()
            return TestResult(True, f"{len(hosts)} host entries found")
        except Exception as e:
            return TestResult(False, str(e))

    async def list_hosts(self) -> list[dict]:
        def _fetch():
            base = self.config["base_dn"]
            with self._conn() as c:
                c.search(f"cn=computers,cn=accounts,{base}",
                         "(objectClass=ipaHost)", SUBTREE,
                         attributes=["fqdn", "description",
                                     "nsHostLocation", "macAddress"])
                out = []
                for e in c.entries:
                    out.append({
                        "hostname": str(e.fqdn) if "fqdn" in e else None,
                        "description": str(e.description)
                                       if "description" in e else None,
                        "mac": str(e.macAddress).lower()
                               if "macAddress" in e else None,
                        "source": "freeipa",
                    })
                return out
        return await asyncio.to_thread(_fetch)
