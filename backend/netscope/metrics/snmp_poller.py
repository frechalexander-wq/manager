"""SNMPv3 (authNoPriv, SHA) polling of 64-bit interface counters + FDB table."""
import time
from pysnmp.hlapi.asyncio import (
    SnmpEngine, UsmUserData, UdpTransportTarget, ContextData, ObjectType,
    ObjectIdentity, bulkWalkCmd, usmHMACSHAAuthProtocol, usmNoPrivProtocol)

OID_IF_NAME     = "1.3.6.1.2.1.31.1.1.1.1"
OID_IF_ALIAS    = "1.3.6.1.2.1.31.1.1.1.18"
OID_IF_HC_IN    = "1.3.6.1.2.1.31.1.1.1.6"
OID_IF_HC_OUT   = "1.3.6.1.2.1.31.1.1.1.10"
OID_IF_SPEED    = "1.3.6.1.2.1.31.1.1.1.15"
OID_IF_OPER     = "1.3.6.1.2.1.2.2.1.8"
OID_FDB_PORT    = "1.3.6.1.2.1.17.4.3.1.2"
OID_BASE_IFIDX  = "1.3.6.1.2.1.17.1.4.1.2"


class SnmpPoller:
    def __init__(self, host: str, user: str, auth_key: str,
                 priv_key: str | None = None, port: int = 161):
        self.host, self.port = host, port
        if priv_key:
            from pysnmp.hlapi.asyncio import usmAesCfb128Protocol
            self.auth = UsmUserData(user, auth_key, priv_key,
                                    authProtocol=usmHMACSHAAuthProtocol,
                                    privProtocol=usmAesCfb128Protocol)
        else:
            self.auth = UsmUserData(user, auth_key,
                                    authProtocol=usmHMACSHAAuthProtocol,
                                    privProtocol=usmNoPrivProtocol)
        self.engine = SnmpEngine()
        self._prev: dict[str, tuple[float, int, int]] = {}

    async def _walk(self, oid: str) -> dict[str, str]:
        result: dict[str, str] = {}
        target = UdpTransportTarget((self.host, self.port), timeout=5, retries=2)
        async for errInd, errStat, _, binds in bulkWalkCmd(
                self.engine, self.auth, target, ContextData(), 0, 25,
                ObjectType(ObjectIdentity(oid)), lexicographicMode=False):
            if errInd or errStat:
                raise RuntimeError(f"SNMP error: {errInd or errStat.prettyPrint()}")
            for name, val in binds:
                idx = str(name).replace(oid + ".", "")
                result[idx] = val.prettyPrint()
        return result

    async def interfaces(self) -> dict[str, dict]:
        names  = await self._walk(OID_IF_NAME)
        alias  = await self._walk(OID_IF_ALIAS)
        inb    = await self._walk(OID_IF_HC_IN)
        outb   = await self._walk(OID_IF_HC_OUT)
        speed  = await self._walk(OID_IF_SPEED)
        oper   = await self._walk(OID_IF_OPER)
        now    = time.time()

        out: dict[str, dict] = {}
        for idx, name in names.items():
            try:
                rx, tx = int(inb.get(idx, 0)), int(outb.get(idx, 0))
            except ValueError:
                continue
            rec = {"ifindex": idx, "name": name, "alias": alias.get(idx, ""),
                   "speed_mbps": int(speed.get(idx, 0) or 0),
                   "link_up": oper.get(idx) == "up",
                   "rx_bytes": rx, "tx_bytes": tx,
                   "rx_bps": None, "tx_bps": None}

            prev = self._prev.get(idx)
            if prev:
                pt, prx, ptx = prev
                dt = now - pt
                if dt > 0 and rx >= prx and tx >= ptx:   # counter wrap guard
                    rec["rx_bps"] = (rx - prx) * 8 / dt
                    rec["tx_bps"] = (tx - ptx) * 8 / dt
            self._prev[idx] = (now, rx, tx)
            out[idx] = rec
        return out

    async def fdb(self) -> dict[str, str]:
        """MAC -> ifIndex mapping via dot1dTpFdbPort + dot1dBasePortIfIndex."""
        base = {k: v for k, v in (await self._walk(OID_BASE_IFIDX)).items()}
        fdb = await self._walk(OID_FDB_PORT)
        out: dict[str, str] = {}
        for mac_oid, bridge_port in fdb.items():
            octets = mac_oid.split(".")
            if len(octets) != 6:
                continue
            mac = ":".join(f"{int(o):02x}" for o in octets)
            out[mac] = base.get(bridge_port, bridge_port)
        return out
