"""Recolector de Persistencia: Run/RunOnce, servicios nuevos (7045) y tareas programadas."""

from __future__ import annotations

import json
import threading
import winreg
from datetime import datetime

from revisorequipo.collectors.eventlog import query_event_log
from revisorequipo.models import PersistenceItem, WarningItem
from revisorequipo.utils import filetime_to_datetime, format_dt, run_command_cancellable


def _collect_run_keys(
    cancel_event: threading.Event,
) -> tuple[list[PersistenceItem], list[WarningItem]]:
    items: list[PersistenceItem] = []
    warnings: list[WarningItem] = []

    run_locations = [
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run",
            "HKLM\\...\\Run (64-bit)",
            winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
        ),
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce",
            "HKLM\\...\\RunOnce (64-bit)",
            winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
        ),
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run",
            "HKLM\\WOW6432Node\\...\\Run",
            winreg.KEY_READ | winreg.KEY_WOW64_32KEY,
        ),
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\RunOnce",
            "HKLM\\WOW6432Node\\...\\RunOnce",
            winreg.KEY_READ | winreg.KEY_WOW64_32KEY,
        ),
        (
            winreg.HKEY_CURRENT_USER,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run",
            "HKCU\\...\\Run",
            winreg.KEY_READ,
        ),
        (
            winreg.HKEY_CURRENT_USER,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce",
            "HKCU\\...\\RunOnce",
            winreg.KEY_READ,
        ),
    ]

    for hive, path, label, flags in run_locations:
        if cancel_event.is_set():
            break
        try:
            with winreg.OpenKey(hive, path, 0, flags) as key:
                _, num_values, last_write_ft = winreg.QueryInfoKey(key)
                key_ts = format_dt(filetime_to_datetime(last_write_ft))
                for idx in range(num_values):
                    if cancel_event.is_set():
                        break
                    try:
                        val_name, val_data, _ = winreg.EnumValue(key, idx)
                        items.append(
                            PersistenceItem(
                                category="Run/RunOnce",
                                name=str(val_name) or "(Predeterminado)",
                                location=label,
                                command=str(val_data),
                                timestamp=key_ts,
                                account="Sistema/Usuario",
                                status="Activo",
                            )
                        )
                    except OSError:
                        continue
        except FileNotFoundError:
            continue
        except PermissionError:
            warnings.append(
                WarningItem(
                    section="Persistencia",
                    severity="warning",
                    message=f"Acceso denegado a clave de inicio {label}.",
                )
            )
        except OSError as exc:
            warnings.append(
                WarningItem(
                    section="Persistencia",
                    severity="warning",
                    message=f"Error leyendo {label}: {exc}",
                )
            )

    return items, warnings


def _collect_new_services(
    since_dt: datetime, cancel_event: threading.Event
) -> tuple[list[PersistenceItem], list[WarningItem]]:
    items: list[PersistenceItem] = []
    warnings: list[WarningItem] = []

    events, err = query_event_log(
        log_name="System",
        event_ids=[7045],
        since_dt=since_dt,
        cancel_event=cancel_event,
        max_events=500,
        timeout_sec=25.0,
    )
    if err:
        warnings.append(
            WarningItem(
                section="Persistencia",
                severity="warning",
                message=f"Eventos 7045 (Servicios): {err}",
            )
        )
        return items, warnings

    for ev in events:
        data = ev.get("data") or {}
        pos = ev.get("positional") or []
        svc_name = data.get("ServiceName") or (pos[0] if len(pos) > 0 else "Servicio")
        img_path = data.get("ImagePath") or (pos[1] if len(pos) > 1 else "-")
        svc_type = data.get("ServiceType") or "-"
        start_type = data.get("StartType") or "-"
        account = data.get("AccountName") or "-"

        items.append(
            PersistenceItem(
                category="Servicio 7045",
                name=svc_name,
                location=f"System Log (7045) | {svc_type}",
                command=img_path,
                timestamp=ev.get("timestamp", "-"),
                account=account,
                status=start_type,
            )
        )

    return items, warnings


def _format_task_date(raw: object) -> str:
    if not raw:
        return "-"
    text = str(raw).strip()
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.astimezone().replace(tzinfo=None)
        return format_dt(dt)
    except Exception:
        return text


def _collect_scheduled_tasks(
    cancel_event: threading.Event,
) -> tuple[list[PersistenceItem], list[WarningItem]]:
    items: list[PersistenceItem] = []
    warnings: list[WarningItem] = []

    ps_script = (
        "$ErrorActionPreference='SilentlyContinue'; "
        "Get-ScheduledTask | Where-Object { $_.State -ne 'Disabled' -and $_.TaskPath -notlike '\\Microsoft\\*' } | "
        "ForEach-Object { "
        "$acts = @($_.Actions | ForEach-Object { "
        "if ($_.Execute) { ($_.Execute + ' ' + $_.Arguments).Trim() } "
        "elseif ($_.ClassId) { 'COM:' + $_.ClassId } "
        "else { $_.ToString() } "
        "}); "
        "[PSCustomObject]@{ "
        "TaskName=$_.TaskName; "
        "TaskPath=$_.TaskPath; "
        "State=[string]$_.State; "
        "Author=$_.Author; "
        "UserId=$_.Principal.UserId; "
        "Date=$_.Date; "
        "Command=($acts -join ' ; ') "
        "} } | ConvertTo-Json -Depth 3"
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
        args, timeout_sec=25.0, cancel_event=cancel_event
    )

    if cancel_event.is_set():
        return items, warnings

    if timed_out:
        warnings.append(
            WarningItem(
                section="Persistencia",
                severity="warning",
                message="Tiempo de espera agotado al enumerar tareas programadas.",
            )
        )
        return items, warnings

    if rc != 0 and not stdout.strip():
        warnings.append(
            WarningItem(
                section="Persistencia",
                severity="warning",
                message=f"Error al consultar tareas programadas: {stderr.strip() or f'codigo {rc}'}",
            )
        )
        return items, warnings

    raw_text = stdout.strip()
    if not raw_text:
        return items, warnings

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        warnings.append(
            WarningItem(
                section="Persistencia",
                severity="warning",
                message=f"No se pudo interpretar JSON de tareas programadas: {exc}",
            )
        )
        return items, warnings

    if isinstance(parsed, dict):
        parsed = [parsed]

    for task in parsed:
        if not isinstance(task, dict):
            continue
        name = str(task.get("TaskName") or "").strip()
        if not name:
            continue
        path = str(task.get("TaskPath") or "\\")
        state = str(task.get("State") or "-")
        user_id = str(task.get("UserId") or task.get("Author") or "-")
        date_str = _format_task_date(task.get("Date"))
        cmd = str(task.get("Command") or "-")

        items.append(
            PersistenceItem(
                category="Tarea Programada",
                name=name,
                location=path,
                command=cmd,
                timestamp=date_str,
                account=user_id,
                status=state,
            )
        )

    return items, warnings


def collect_persistence(
    since_dt: datetime, cancel_event: threading.Event
) -> tuple[list[PersistenceItem], list[WarningItem]]:
    """Recolecta mecanismos de persistencia: Run/RunOnce, Servicios 7045 y Tareas Programadas."""
    all_items: list[PersistenceItem] = []
    all_warnings: list[WarningItem] = []

    run_items, run_warn = _collect_run_keys(cancel_event)
    all_items.extend(run_items)
    all_warnings.extend(run_warn)

    if not cancel_event.is_set():
        svc_items, svc_warn = _collect_new_services(since_dt, cancel_event)
        all_items.extend(svc_items)
        all_warnings.extend(svc_warn)

    if not cancel_event.is_set():
        task_items, task_warn = _collect_scheduled_tasks(cancel_event)
        all_items.extend(task_items)
        all_warnings.extend(task_warn)

    return all_items, all_warnings
