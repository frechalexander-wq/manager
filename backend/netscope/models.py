"""SQLAlchemy ORM models harmonized across Parts 1-4."""
import uuid
import datetime as dt
from sqlalchemy import (
    String, Integer, Float, Boolean, DateTime, ForeignKey, Text,
    JSON, UniqueConstraint, Index,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, INET, MACADDR
from .crypto import get_store


class Base(DeclarativeBase):
    pass


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Network(Base):
    __tablename__ = "networks"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(100))
    cidr: Mapped[str] = mapped_column(String(50))
    vlan_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    scan_profile: Mapped[str] = mapped_column(String(30), default="auto")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class Device(Base):
    __tablename__ = "devices"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    network_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("networks.id", ondelete="SET NULL"), nullable=True
    )
    hostname: Mapped[str | None] = mapped_column(String(255))
    fqdn: Mapped[str | None] = mapped_column(String(255))
    display_name: Mapped[str | None] = mapped_column(String(255))
    ip: Mapped[str | None] = mapped_column(String(64), index=True)
    mac: Mapped[str | None] = mapped_column(String(32), index=True, unique=True)
    vendor: Mapped[str | None] = mapped_column(String(200))
    device_type: Mapped[str] = mapped_column(String(40), default="unknown")
    type_locked: Mapped[bool] = mapped_column(Boolean, default=False)
    os_family: Mapped[str | None] = mapped_column(String(40))
    os_version: Mapped[str | None] = mapped_column(String(160))
    os_accuracy: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(40), default="nmap")
    managed: Mapped[bool] = mapped_column(Boolean, default=False)
    exec_backend: Mapped[str | None] = mapped_column(String(30))
    ssh_port: Mapped[int] = mapped_column(Integer, default=22)
    become_method: Mapped[str | None] = mapped_column(String(20), default="sudo")
    netscope_key_installed: Mapped[bool] = mapped_column(Boolean, default=False)
    iperf3_available: Mapped[bool] = mapped_column(Boolean, default=False)
    directory_managed: Mapped[bool] = mapped_column(Boolean, default=False)
    switch_port: Mapped[str | None] = mapped_column(String(40))
    uplink_mac: Mapped[str | None] = mapped_column(String(32))
    ssid: Mapped[str | None] = mapped_column(String(120))
    connection: Mapped[str | None] = mapped_column(String(20))
    port_shared: Mapped[bool] = mapped_column(Boolean, default=False)
    virt_type: Mapped[str | None] = mapped_column(String(20))
    virt_vmid: Mapped[str | None] = mapped_column(String(40))
    virt_node: Mapped[str | None] = mapped_column(String(80))
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("devices.id", ondelete="SET NULL"), nullable=True
    )
    scan_profile: Mapped[str | None] = mapped_column(String(20), nullable=True)
    scan_excluded: Mapped[bool] = mapped_column(Boolean, default=False)
    tags: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[str | None] = mapped_column(Text)
    firmware_checked_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    firmware_version: Mapped[str | None] = mapped_column(String(120))
    firmware_source: Mapped[str | None] = mapped_column(String(60))
    first_seen: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_seen: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_offline: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    online: Mapped[bool] = mapped_column(Boolean, default=True)
    risk_score: Mapped[int] = mapped_column(Integer, default=0)
    extra: Mapped[dict] = mapped_column(JSON, default=dict)

    services = relationship("Service", back_populates="device", cascade="all, delete-orphan")
    findings = relationship("Finding", back_populates="device", cascade="all, delete-orphan")
    update_state = relationship("UpdateState", uselist=False, back_populates="device", cascade="all, delete-orphan")
    credential = relationship("Credential", uselist=False, cascade="all, delete-orphan")


class Service(Base):
    __tablename__ = "services"
    __table_args__ = (UniqueConstraint("device_id", "port", "protocol"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    port: Mapped[int] = mapped_column(Integer)
    protocol: Mapped[str] = mapped_column(String(10), default="tcp")
    name: Mapped[str | None] = mapped_column(String(80))
    product: Mapped[str | None] = mapped_column(String(160))
    version: Mapped[str | None] = mapped_column(String(80))
    cpe: Mapped[str | None] = mapped_column(String(200))
    state: Mapped[str] = mapped_column(String(20), default="open")
    last_seen: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)
    device = relationship("Device", back_populates="services")


class Finding(Base):
    __tablename__ = "findings"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(20), default="vuln")
    source: Mapped[str] = mapped_column(String(30))
    identifier: Mapped[str | None] = mapped_column(String(120))
    title: Mapped[str] = mapped_column(String(300))
    title_de: Mapped[str | None] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(20))
    cvss: Mapped[float | None] = mapped_column(Float, nullable=True)
    port: Mapped[str | None] = mapped_column(String(40))
    cves: Mapped[list | None] = mapped_column(JSON, default=list)
    remediation: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")
    first_seen: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_seen: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)
    resolved_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    device = relationship("Device", back_populates="findings")


Index("ix_findings_sev", Finding.severity, Finding.status)


class UpdateState(Base):
    __tablename__ = "update_states"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    device_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("devices.id", ondelete="CASCADE"), unique=True
    )
    manager: Mapped[str | None] = mapped_column(String(40))
    pending_total: Mapped[int] = mapped_column(Integer, default=0)
    pending_security: Mapped[int] = mapped_column(Integer, default=0)
    reboot_required: Mapped[bool] = mapped_column(Boolean, default=False)
    read_only: Mapped[bool] = mapped_column(Boolean, default=False)
    packages: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[str | None] = mapped_column(Text)
    checked_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    last_applied_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    device = relationship("Device", back_populates="update_state")


class JobRun(Base):
    __tablename__ = "job_runs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uuid.uuid4().hex)
    job_type: Mapped[str] = mapped_column(String(40), default="playbook")
    playbook: Mapped[str | None] = mapped_column(String(120))
    limit: Mapped[str | None] = mapped_column(Text)
    check_mode: Mapped[bool] = mapped_column(Boolean, default=False)
    target_ids: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    rc: Mapped[int | None] = mapped_column(Integer)
    recap: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    log: Mapped[str] = mapped_column(Text, default="")
    started_by: Mapped[str | None] = mapped_column(String(120))


class Credential(Base):
    __tablename__ = "credentials"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    device_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("devices.id", ondelete="CASCADE"), unique=True
    )
    name: Mapped[str] = mapped_column(String(120), default="default")
    username: Mapped[str | None] = mapped_column(String(120))
    cred_type: Mapped[str] = mapped_column(String(30))
    blob: Mapped[str] = mapped_column(Text)
    cert_fingerprint: Mapped[str | None] = mapped_column(String(128))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)

    def decrypted(self) -> dict:
        aad = f"device:{self.device_id}" if self.device_id else "global"
        return get_store().decrypt_dict(self.blob, aad=aad)


class Integration(Base):
    __tablename__ = "integrations"
    __table_args__ = (UniqueConstraint("category", "name"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    category: Mapped[str] = mapped_column(String(30))
    kind: Mapped[str | None] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(40))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    secret_blob: Mapped[str | None] = mapped_column(Text)
    last_ok: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    last_error_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))

    async def decrypted_secrets(self) -> dict:
        if not self.secret_blob:
            return {}
        return get_store().decrypt_dict(self.secret_blob, aad=f"integration:{self.category}:{self.name}")


class Dashboard(Base):
    __tablename__ = "dashboards"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(120))
    owner: Mapped[str | None] = mapped_column(String(120))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    layout: Mapped[list] = mapped_column(JSON, default=list)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    ts: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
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
