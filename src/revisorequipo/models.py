"""Modelos de datos para los resultados del triaje de seguridad."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class WarningItem:
    section: str
    severity: str  # "warning" | "error" | "info"
    message: str


@dataclass
class LocalUser:
    name: str
    enabled: bool
    is_admin: bool
    last_logon: str
    description: str


@dataclass
class LogClearEvent:
    log_name: str
    event_id: int
    timestamp: str
    account: str
    details: str


@dataclass
class SystemSummary:
    hostname: str
    os_version: str
    os_build: str
    architecture: str
    is_admin: bool
    current_user: str
    triage_started: str
    since_date: str
    local_users: list[LocalUser] = field(default_factory=list)
    admin_members: list[str] = field(default_factory=list)
    log_clear_events: list[LogClearEvent] = field(default_factory=list)


@dataclass
class InstalledProgram:
    name: str
    version: str
    publisher: str
    install_date: str
    key_last_write: str
    install_location: str
    uninstall_string: str
    source_hive: str
    is_recent: bool


@dataclass
class MsiEvent:
    timestamp: str
    event_id: int
    product: str
    user: str
    details: str


@dataclass
class PersistenceItem:
    category: str
    name: str
    location: str
    command: str
    timestamp: str
    account: str
    status: str


@dataclass
class ExecutionItem:
    category: str
    name: str
    path: str
    modified: str
    created: str
    size_bytes: int
    source: str


@dataclass
class NetworkItem:
    local_ip: str
    local_port: int
    remote_ip: str
    remote_port: int
    status: str
    pid: int
    process_name: str
    exe_path: str


@dataclass
class TriageResult:
    summary: SystemSummary
    installed_programs: list[InstalledProgram] = field(default_factory=list)
    msi_events: list[MsiEvent] = field(default_factory=list)
    persistence_items: list[PersistenceItem] = field(default_factory=list)
    execution_items: list[ExecutionItem] = field(default_factory=list)
    network_items: list[NetworkItem] = field(default_factory=list)
    warnings: list[WarningItem] = field(default_factory=list)
    cancelled: bool = False
    duration_seconds: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
