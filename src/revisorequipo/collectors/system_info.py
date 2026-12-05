"""Recolector de Resumen y Sistema: hostname, OS, usuarios locales, admins y borrado de logs."""

from __future__ import annotations

import json
import os
import platform
import socket
import threading
import winreg
from datetime import datetime

from revisorequipo.collectors.eventlog import query_event_log
from revisorequipo.models import LocalUser, LogClearEvent, SystemSummary, WarningItem
from revisorequipo.utils import format_dt, is_admin, run_command_cancellable


def _get_windows_version_info() -> tuple[str, str]:
    """Obtiene la version legible de Windows y su build desde el Registro."""
    product_name = platform.system() + " " + platform.release()
    display_version = ""
    build = platform.version()
    ubr = ""

    try:
        key_path = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            key_path,
            0,
            winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
        ) as key:
            try:
                product_name = str(winreg.QueryValueEx(key, "ProductName")[0])
            except OSError:
                pass
            try:
                display_version = str(winreg.QueryValueEx(key, "DisplayVersion")[0])
            except OSError:
                pass
            try:
                build = str(winreg.QueryValueEx(key, "CurrentBuildNumber")[0])
            except OSError:
                pass
            try:
                ubr = str(winreg.QueryValueEx(key, "UBR")[0])
            except OSError:
                pass
    except OSError:
        pass

    # En Windows 11 Microsoft mantuvo "Windows 10" en ProductName del registro en varias compilaciones
    try:
        if build.isdigit() and int(build) >= 22000 and "Windows 10" in product_name:
            product_name = product_name.replace("Windows 10", "Windows 11")
    except Exception:
        pass

    full_version = product_name
    if display_version:
        full_version = f"{full_version} ({display_version})"
    full_build = f"{build}.{ubr}" if ubr else build
    return full_version, full_build


def _parse_ps_json_list(raw_text: str) -> list[dict]:
    text = raw_text.strip()
    if not text:
        return []
    data = json.loads(text)
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    return []


def _format_ps_last_logon(val: object) -> str:
    if val is None or val == "":
        return "Nunca"
    text = str(val).strip()
    # PowerShell ConvertTo-Json puede devolver '/Date(1700000000000)/' o ISO-8601
    if text.startswith("/Date(") and text.endswith(")/"):
        try:
            ms = int(text[6:-2].split("+")[0].split("-")[0])
            dt = datetime.fromtimestamp(ms / 1000.0)
            return format_dt(dt)
        except Exception:
            return text
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.astimezone().replace(tzinfo=None)
        return format_dt(dt)
    except Exception:
        return text


def _collect_users_and_admins(
    cancel_event: threading.Event,
) -> tuple[list[LocalUser], list[str], list[WarningItem]]:
    warnings: list[WarningItem] = []
    local_users: list[LocalUser] = []
    admin_members: list[str] = []

    ps_script = (
        "$ErrorActionPreference='SilentlyContinue'; "
        "$u = @(Get-LocalUser | Select-Object Name, Enabled, "
        "@{N='LastLogon';E={if($_.LastLogon){$_.LastLogon.ToString('o')}else{''}}}, Description); "
        "$a = @(Get-LocalGroupMember -SID 'S-1-5-32-544' | Select-Object Name, PrincipalSource, ObjectClass); "
        "@{users=$u; admins=$a} | ConvertTo-Json -Depth 4"
    )
    args = [
        "powershell.exe",
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-Command",
        ps_script,
    ]
    rc, stdout, stderr, timed_out = run_command_cancellable(
        args, timeout_sec=20.0, cancel_event=cancel_event
    )

    if cancel_event.is_set():
        return [], [], warnings

    if timed_out:
        warnings.append(
            WarningItem(
                section="Resumen y Sistema",
                severity="warning",
                message="Tiempo de espera agotado al consultar usuarios locales y grupo Administradores.",
            )
        )
        return [], [], warnings

    if rc != 0 and not stdout.strip():
        warnings.append(
            WarningItem(
                section="Resumen y Sistema",
                severity="warning",
                message=f"No se pudieron consultar usuarios locales: {stderr.strip() or f'codigo {rc}'}",
            )
        )
        return [], [], warnings

    try:
        payload = json.loads(stdout.strip() or "{}")
    except json.JSONDecodeError as exc:
        warnings.append(
            WarningItem(
                section="Resumen y Sistema",
                severity="warning",
                message=f"Error al interpretar salida de usuarios locales: {exc}",
            )
        )
        return [], [], warnings

    raw_admins = payload.get("admins") or []
    if isinstance(raw_admins, dict):
        raw_admins = [raw_admins]

    admin_short_names: set[str] = set()
    for item in raw_admins:
        if not isinstance(item, dict):
            continue
        full_name = str(item.get("Name") or "").strip()
        if not full_name:
            continue
        source = str(item.get("PrincipalSource") or "").strip()
        display = f"{full_name} ({source})" if source else full_name
        admin_members.append(display)
        short = full_name.split("\\")[-1].lower()
        admin_short_names.add(short)

    raw_users = payload.get("users") or []
    if isinstance(raw_users, dict):
        raw_users = [raw_users]

    for item in raw_users:
        if not isinstance(item, dict):
            continue
        name = str(item.get("Name") or "").strip()
        if not name:
            continue
        enabled = bool(item.get("Enabled", False))
        last_logon = _format_ps_last_logon(item.get("LastLogon"))
        desc = str(item.get("Description") or "").strip()
        is_adm = name.lower() in admin_short_names
        local_users.append(
            LocalUser(
                name=name,
                enabled=enabled,
                is_admin=is_adm,
                last_logon=last_logon,
                description=desc,
            )
        )

    return local_users, admin_members, warnings


def _format_log_clear_account(ev: dict) -> tuple[str, str]:
    data = ev.get("data") or {}
    udata = ev.get("user_data") or {}
    domain = data.get("SubjectDomainName") or udata.get("SubjectDomainName") or ""
    user = data.get("SubjectUserName") or udata.get("SubjectUserName") or ""
    if domain and user:
        account = f"{domain}\\{user}"
    else:
        account = user or ev.get("user_id") or "-"

    channel = data.get("Channel") or udata.get("Channel") or ""
    details = f"Canal afectado: {channel}" if channel else "Registro limpiado"
    return account, details


def collect_system_summary(
    since_dt: datetime, cancel_event: threading.Event
) -> tuple[SystemSummary, list[WarningItem]]:
    """Recolecta informacion general del sistema, usuarios y eventos de borrado de logs."""
    warnings: list[WarningItem] = []

    hostname = socket.gethostname()
    current_user = os.environ.get("USERNAME") or os.getlogin()
    admin_flag = is_admin()
    os_version, os_build = _get_windows_version_info()
    arch = platform.machine() or "AMD64"

    local_users, admin_members, user_warnings = _collect_users_and_admins(cancel_event)
    warnings.extend(user_warnings)

    log_clear_events: list[LogClearEvent] = []

    # Evento 1102 en registro Security
    if not cancel_event.is_set():
        sec_events, sec_err = query_event_log(
            log_name="Security",
            event_ids=[1102],
            since_dt=since_dt,
            cancel_event=cancel_event,
            timeout_sec=20.0,
        )
        if sec_err:
            warnings.append(
                WarningItem(
                    section="Resumen y Sistema",
                    severity="warning",
                    message=sec_err,
                )
            )
        for ev in sec_events:
            account, details = _format_log_clear_account(ev)
            log_clear_events.append(
                LogClearEvent(
                    log_name="Security",
                    event_id=ev.get("event_id", 1102),
                    timestamp=ev.get("timestamp", "-"),
                    account=account,
                    details=details,
                )
            )

    # Evento 104 en registro System
    if not cancel_event.is_set():
        sys_events, sys_err = query_event_log(
            log_name="System",
            event_ids=[104],
            since_dt=since_dt,
            cancel_event=cancel_event,
            timeout_sec=20.0,
        )
        if sys_err:
            warnings.append(
                WarningItem(
                    section="Resumen y Sistema",
                    severity="warning",
                    message=sys_err,
                )
            )
        for ev in sys_events:
            account, details = _format_log_clear_account(ev)
            log_clear_events.append(
                LogClearEvent(
                    log_name="System",
                    event_id=ev.get("event_id", 104),
                    timestamp=ev.get("timestamp", "-"),
                    account=account,
                    details=details,
                )
            )

    log_clear_events.sort(key=lambda e: e.timestamp, reverse=True)

    summary = SystemSummary(
        hostname=hostname,
        os_version=os_version,
        os_build=os_build,
        architecture=arch,
        is_admin=admin_flag,
        current_user=current_user,
        triage_started=format_dt(datetime.now()),
        since_date=since_dt.strftime("%Y-%m-%d"),
        local_users=local_users,
        admin_members=admin_members,
        log_clear_events=log_clear_events,
    )
    return summary, warnings
