"""Utilidades generales para Windows, elevacion UAC, fechas y subprocesos."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

_FILETIME_EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)


def is_admin() -> bool:
    """Retorna True si el proceso actual tiene privilegios de Administrador."""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin() != 0)
    except Exception:
        return False


def relaunch_as_admin() -> tuple[bool, str]:
    """Relanza la aplicacion actual solicitando elevacion UAC."""
    try:
        shell32 = ctypes.windll.shell32
        if getattr(sys, "frozen", False):
            exe_path = sys.executable
            params = ""
        else:
            exe_path = sys.executable
            params = subprocess.list2cmdline(sys.argv)

        rc = shell32.ShellExecuteW(None, "runas", exe_path, params, os.getcwd(), 1)
        if rc <= 32:
            return False, f"ShellExecuteW fallo con codigo {rc}."
        return True, ""
    except Exception as exc:
        return False, str(exc)


def filetime_to_datetime(filetime: int) -> datetime | None:
    """Convierte un Windows FILETIME (100-ns desde 1601-01-01 UTC) a datetime local naive."""
    if not filetime or filetime <= 0:
        return None
    try:
        utc_dt = _FILETIME_EPOCH + timedelta(microseconds=filetime // 10)
        return utc_dt.astimezone().replace(tzinfo=None)
    except (OverflowError, OSError, ValueError):
        return None


def format_dt(dt: datetime | None) -> str:
    """Formatea un datetime a 'YYYY-MM-DD HH:MM:SS' o '-' si es None."""
    if dt is None:
        return "-"
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def format_size(num_bytes: int) -> str:
    """Formatea bytes a una cadena legible (B, KB, MB, GB)."""
    if num_bytes < 0:
        return "-"
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024.0 or unit == "TB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1024.0
    return f"{num_bytes} B"


def _kill_process_tree(pid: int) -> None:
    """Termina un proceso y sus hijos de forma segura en Windows."""
    try:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            timeout=5,
        )
    except Exception:
        pass


def run_command_cancellable(
    args: list[str],
    timeout_sec: float,
    cancel_event: threading.Event,
) -> tuple[int, str, str, bool]:
    """Ejecuta un subproceso con soporte de timeout y cancelacion cooperativa.

    Retorna: (returncode, stdout, stderr, timed_out)
    """
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.Popen(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=creationflags,
    )
    deadline = time.monotonic() + timeout_sec
    timed_out = False

    while True:
        if cancel_event.is_set():
            _kill_process_tree(proc.pid)
            try:
                proc.kill()
            except Exception:
                pass
            try:
                out_b, err_b = proc.communicate(timeout=2)
            except Exception:
                out_b, err_b = b"", b""
            return (
                -1,
                out_b.decode("utf-8", errors="replace"),
                err_b.decode("utf-8", errors="replace"),
                False,
            )

        ret = proc.poll()
        if ret is not None:
            out_b, err_b = proc.communicate()
            return (
                ret,
                out_b.decode("utf-8", errors="replace"),
                err_b.decode("utf-8", errors="replace"),
                False,
            )

        if time.monotonic() >= deadline:
            timed_out = True
            _kill_process_tree(proc.pid)
            try:
                proc.kill()
            except Exception:
                pass
            try:
                out_b, err_b = proc.communicate(timeout=2)
            except Exception:
                out_b, err_b = b"", b""
            return (
                -2,
                out_b.decode("utf-8", errors="replace"),
                err_b.decode("utf-8", errors="replace"),
                timed_out,
            )

        time.sleep(0.15)
