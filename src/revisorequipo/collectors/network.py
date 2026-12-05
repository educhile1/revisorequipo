"""Recolector de Red: conexiones TCP ESTABLISHED con PID, nombre y ruta del proceso."""

from __future__ import annotations

import threading

import psutil

from revisorequipo.models import NetworkItem, WarningItem


def collect_network(
    cancel_event: threading.Event,
) -> tuple[list[NetworkItem], list[WarningItem]]:
    """Recolecta conexiones TCP en estado ESTABLISHED y resuelve su proceso."""
    items: list[NetworkItem] = []
    warnings: list[WarningItem] = []

    try:
        conns = psutil.net_connections(kind="tcp")
    except psutil.AccessDenied:
        warnings.append(
            WarningItem(
                section="Red",
                severity="warning",
                message="Acceso denegado al enumerar conexiones TCP (ejecute como Administrador para visibilidad completa).",
            )
        )
        return items, warnings
    except Exception as exc:
        warnings.append(
            WarningItem(
                section="Red",
                severity="warning",
                message=f"Error al consultar conexiones de red: {exc}",
            )
        )
        return items, warnings

    proc_cache: dict[int, tuple[str, str]] = {}

    for conn in conns:
        if cancel_event.is_set():
            break
        if conn.status != psutil.CONN_ESTABLISHED:
            continue

        local_ip = conn.laddr.ip if conn.laddr else "-"
        local_port = conn.laddr.port if conn.laddr else 0
        remote_ip = conn.raddr.ip if conn.raddr else "-"
        remote_port = conn.raddr.port if conn.raddr else 0
        pid = conn.pid or 0

        if pid in proc_cache:
            proc_name, exe_path = proc_cache[pid]
        else:
            if pid <= 0:
                proc_name, exe_path = "System / Idle", "-"
            else:
                try:
                    proc = psutil.Process(pid)
                    proc_name = proc.name()
                    try:
                        exe_path = proc.exe() or "-"
                    except psutil.AccessDenied:
                        exe_path = "Acceso restringido (requiere Admin)"
                    except psutil.NoSuchProcess:
                        exe_path = "Proceso finalizado"
                except psutil.NoSuchProcess:
                    proc_name, exe_path = "Proceso finalizado", "-"
                except psutil.AccessDenied:
                    proc_name = "Acceso restringido"
                    exe_path = "Acceso restringido (requiere Admin)"
                except Exception:
                    proc_name, exe_path = "Desconocido", "-"
            proc_cache[pid] = (proc_name, exe_path)

        items.append(
            NetworkItem(
                local_ip=local_ip,
                local_port=local_port,
                remote_ip=remote_ip,
                remote_port=remote_port,
                status=str(conn.status),
                pid=pid,
                process_name=proc_name,
                exe_path=exe_path,
            )
        )

    items.sort(key=lambda c: (c.process_name.lower(), c.remote_ip, c.remote_port))
    return items, warnings
