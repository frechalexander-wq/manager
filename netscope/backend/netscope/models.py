import uuid, datetime as dt
from sqlalchemy import (String, Integer, Boolean, DateTime, ForeignKey, Text,
                        JSON, UniqueConstraint, Index)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, INET, MACADDR


class Base(DeclarativeBase):
    pass


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


# ── Netze & Geräte ───────────────────────────────────────────────────────
class Network(Base):
    __tablename__ = "networks"
    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(100))
    cidr: Mapped[str] = mapped_column(String(50))
    vlan_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    scan_profile: Mapped[str] = mapped_column(String(30), default="auto")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class Device(Base):
    __tablename__ = "devices"
    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=_uuid)
    hostname: Mapped[str | None] = mapped_column(String(255))
    display_name: Mapped[str | None] = mapped_column(String(255))
    ip: Mapped[str | None] = mapped_column(INET, index=True)
    mac: Mapped[str | None] = mapped_column(MACADDR, index=True, unique=True)
    vendor: Mapped[str | None] = mapped_column(String(200))
    device_type: Mapped[str] = mapped_column(String(40), default="unknown")
    # pc | server | nas | printer | camera | iot | ap | switch | router | vm | lxc
    os_family: Mapped[str | None] = mapped_column(String(40))
    os_version: Mapped[str | None] = mapped_column(String(120))
    source: Mapped[str] = mapped_column(String(40), default="nmap")
    # nmap | omada | proxmox | freeipa | manual
    managed: Mapped[bool] = mapped_column(Boolean, default=False)
    exec_backend: Mapped[str | None] = mapped_column(String(30))
    # ansible_ssh | winrm | none
    switch_port: Mapped[str | None] = mapped_column(String(40))
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("devices.id", ondelete="SET NULL"))
    tags: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[str | None] = mapped_column(Text)
    firmware_checked_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    firmware_version: Mapped[str | None] = mapped_column(String(120))
    first_seen: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_seen: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)
    online: Mapped[bool] = mapped_column(Boolean, default=True)
    risk_score: Mapped[int] = mapped_column(Integer, default=0)
    extra: Mapped[dict] = mapped_column(JSON, default=dict)

    services = relationship("Service", back_populates="device",
                            cascade="all, delete-orphan")
    findings = relationship("Finding", back_populates="device",
                            cascade="all, delete-orphan")
    credential = relationship("Credential", uselist=False,
                              cascade="all, delete-orphan")


class Service(Base):
    __tablename__ = "services"
    __table_args__ = (UniqueConstraint("device_id", "port", "protocol"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=_uuid)
    device_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("devices.id", ondelete="CASCADE"))
    port: Mapped[int] = mapped_column(Integer)
    protocol: Mapped[str] = mapped_column(String(10), default="tcp")
    name: Mapped[str | None] = mapped_column(String(80))
    product: Mapped[str | None] = mapped_column(String(160))
    version: Mapped[str | None] = mapped_column(String(80))
    cpe: Mapped[str | None] = mapped_column(String(200))
    state: Mapped[str] = mapped_column(String(20), default="open")
    device = relationship("Device", back_populates="services")


# ── Befunde ──────────────────────────────────────────────────────────────
class Finding(Base):
    __tablename__ = "findings"
    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=_uuid)
    device_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("devices.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(20))      # cve | misconfig | policy
    source: Mapped[str] = mapped_column(String(30))    # greenbone | nvd | builtin
    identifier: Mapped[str | None] = mapped_column(String(80))   # CVE-ID / OID
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(20))  # critical|high|medium|low|info
    cvss: Mapped[float | None]
    remediation: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")
    # open | acknowledged | fixed | false_positive
    first_seen: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_seen: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)
    device = relationship("Device", back_populates="findings")


Index("ix_findings_sev", Finding.severity, Finding.status)


# ── Updates ──────────────────────────────────────────────────────────────
class PackageUpdate(Base):
    __tablename__ = "package_updates"
    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=_uuid)
    device_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("devices.id", ondelete="CASCADE"))
    manager: Mapped[str] = mapped_column(String(20))   # apt|dnf|winget|wsus|brew|docker
    package: Mapped[str] = mapped_column(String(200))
    current_version: Mapped[str | None] = mapped_column(String(80))
    available_version: Mapped[str | None] = mapped_column(String(80))
    security: Mapped[bool] = mapped_column(Boolean, default=False)
    detected_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)


class JobRun(Base):
    __tablename__ = "job_runs"
    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=_uuid)
    job_type: Mapped[str] = mapped_column(String(40))
    # discovery | vuln_scan | update_check | update_apply | reboot | iperf
    target_ids: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    dry_run: Mapped[bool] = mapped_column(Boolean, default=False)
    started_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    log: Mapped[str] = mapped_column(Text, default="")
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    triggered_by: Mapped[str | None] = mapped_column(String(120))


# ── Credentials & Integrationen ──────────────────────────────────────────
class Credential(Base):
    __tablename__ = "credentials"
    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=_uuid)
    device_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("devices.id", ondelete="CASCADE"), unique=True)
    name: Mapped[str] = mapped_column(String(120), default="default")
    cred_type: Mapped[str] = mapped_column(String(30))
    # ssh_key | ssh_password | winrm_ntlm | vnc | rdp | snmp_v3 | http_basic
    blob: Mapped[str] = mapped_column(Text)            # AES-GCM, AAD = device:<id>
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Integration(Base):
    __tablename__ = "integrations"
    __table_args__ = (UniqueConstraint("category", "name"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=_uuid)
    category: Mapped[str] = mapped_column(String(30))
    # router | virt | identity | remote | exec | vuln
    name: Mapped[str] = mapped_column(String(40))      # omada, proxmox, ...
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    config: Mapped[dict] = mapped_column(JSON, default=dict)   # ohne Secrets
    secret_blob: Mapped[str | None] = mapped_column(Text)
    last_ok: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)


# ── Dashboards & System ──────────────────────────────────────────────────
class Dashboard(Base):
    __tablename__ = "dashboards"
    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(120))
    owner: Mapped[str | None] = mapped_column(String(120))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    layout: Mapped[list] = mapped_column(JSON, default=list)
    # [{i, x, y, w, h, widget, options}]


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=_uuid)
    ts: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True),
                                            default=_now, index=True)
    actor: Mapped[str] = mapped_column(String(120))
    role: Mapped[str | None] = mapped_column(String(60))
    action: Mapped[str] = mapped_column(String(80))
    target: Mapped[str | None] = mapped_column(String(200))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    ip: Mapped[str | None] = mapped_column(String(60))
    success: Mapped[bool] = mapped_column(Boolean, default=True)


class AppSetting(Base):
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON, default=dict)
