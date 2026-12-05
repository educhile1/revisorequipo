"""Recolector de software instalado (Registro) y eventos MsiInstaller (1033/11707)."""

from __future__ import annotations

import threading
import winreg
from datetime import datetime

from revisorequipo.collectors.eventlog import query_event_log
from revisorequipo.models import InstalledProgram, MsiEvent, WarningItem
from revisorequipo.utils import filetime_to_datetime, format_dt


def _read_reg_str(key: winreg.HKEYType, name: str) -> str:
    try:
        val, _ = winreg.QueryValueEx(key, name)
        return str(val).strip()
    except OSError:
        return ""


def _parse_install_date(raw_date: str) -> tuple[str, datetime | None]:
    """Convierte InstallDate del Registro (usualmente YYYYMMDD) a YYYY-MM-DD."""
    text = raw_date.strip()
    if not text:
        return "-", None
    if len(text) == 8 and text.isdigit():
        try:
            dt = datetime.strptime(text, "%Y%m%d")
            return dt.strftime("%Y-%m-%d"), dt
        except ValueError:
            pass
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            dt = datetime.strptime(text, fmt)
            return dt.strftime("%Y-%m-%d"), dt
        except ValueError:
            continue
    return text, None


def collect_software(
    since_dt: datetime, cancel_event: threading.Event
) -> tuple[list[InstalledProgram], list[MsiEvent], list[WarningItem]]:
    """Recolecta programas instalados desde Registro y eventos MsiInstaller."""
    programs: list[InstalledProgram] = []
    msi_events: list[MsiEvent] = []
    warnings: list[WarningItem] = []

    roots = [
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
            "HKLM (64-bit)",
            winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
        ),
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
            "HKLM (WOW6432Node)",
            winreg.KEY_READ | winreg.KEY_WOW64_32KEY,
        ),
        (
            winreg.HKEY_CURRENT_USER,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
            "HKCU",
            winreg.KEY_READ,
        ),
    ]

    since_date_only = since_dt.replace(hour=0, minute=0, second=0, microsecond=0)

    for hive, sub_path, label, flags in roots:
        if cancel_event.is_set():
            break
        try:
            with winreg.OpenKey(hive, sub_path, 0, flags) as root_key:
                num_subkeys = winreg.QueryInfoKey(root_key)[0]
                for idx in range(num_subkeys):
                    if cancel_event.is_set():
                        break
                    try:
                        sub_name = winreg.EnumKey(root_key, idx)
                        with winreg.OpenKey(root_key, sub_name, 0, flags) as item_key:
                            display_name = _read_reg_str(item_key, "DisplayName")
                            if not display_name:
                                continue

                            version = _read_reg_str(item_key, "DisplayVersion") or "-"
                            publisher = _read_reg_str(item_key, "Publisher") or "-"
                            raw_install_date = _read_reg_str(item_key, "InstallDate")
                            install_date_str, install_dt = _parse_install_date(
                                raw_install_date
                            )
                            location = _read_reg_str(item_key, "InstallLocation") or "-"
                            uninstall = (
                                _read_reg_str(item_key, "UninstallString") or "-"
                            )

                            last_write_ft = winreg.QueryInfoKey(item_key)[2]
                            last_write_dt = filetime_to_datetime(last_write_ft)
                            last_write_str = format_dt(last_write_dt)

                            is_recent = False
                            if install_dt is not None and install_dt >= since_date_only:
                                is_recent = True
                            if last_write_dt is not None and last_write_dt >= since_dt:
                                is_recent = True

                            programs.append(
                                InstalledProgram(
                                    name=display_name,
                                    version=version,
                                    publisher=publisher,
                                    install_date=install_date_str,
                                    key_last_write=last_write_str,
                                    install_location=location,
                                    uninstall_string=uninstall,
                                    source_hive=label,
                                    is_recent=is_recent,
                                )
                            )
                    except OSError:
                        continue
        except FileNotFoundError:
            continue
        except PermissionError:
            warnings.append(
                WarningItem(
                    section="Software y MSI",
                    severity="warning",
                    message=f"Acceso restringido al leer clave de desinstalacion en {label}.",
                )
            )
        except OSError as exc:
            warnings.append(
                WarningItem(
                    section="Software y MSI",
                    severity="warning",
                    message=f"Error al consultar Registro ({label}): {exc}",
                )
            )

    # Ordenar recientes primero, luego por nombre
    programs.sort(key=lambda p: (not p.is_recent, p.name.lower()))

    if not cancel_event.is_set():
        raw_msi, msi_err = query_event_log(
            log_name="Application",
            event_ids=[1033, 11707],
            since_dt=since_dt,
            cancel_event=cancel_event,
            provider="MsiInstaller",
            max_events=500,
            timeout_sec=25.0,
        )
        if msi_err:
            warnings.append(
                WarningItem(
                    section="Software y MSI",
                    severity="warning",
                    message=f"Eventos MsiInstaller: {msi_err}",
                )
            )

        for ev in raw_msi:
            pos = ev.get("positional") or []
            named = ev.get("data") or {}
            product = (
                named.get("ProductName")
                or (pos[0] if len(pos) > 0 else "")
                or "Producto MSI"
            )
            details = " | ".join(pos) if pos else ", ".join(
                f"{k}={v}" for k, v in named.items() if v
            )
            msi_events.append(
                MsiEvent(
                    timestamp=ev.get("timestamp", "-"),
                    event_id=ev.get("event_id", 0),
                    product=product,
                    user=ev.get("user_id") or "-",
                    details=details or "-",
                )
            )

    return programs, msi_events, warnings
