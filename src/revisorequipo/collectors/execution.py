"""Recolector de Ejecucion y Archivos Recientes: Prefetch (.pf) y binarios/scripts."""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime

from revisorequipo.models import ExecutionItem, WarningItem
from revisorequipo.utils import format_dt

TARGET_EXTENSIONS = {".exe", ".dll", ".ps1", ".bat", ".vbs", ".msi"}


def _default_suspicious_roots() -> list[tuple[str, str]]:
    roots: list[tuple[str, str]] = [("C:\\Users\\Public", "C:\\Users\\Public")]

    temp_dir = os.environ.get("TEMP") or os.environ.get("TMP")
    if temp_dir:
        roots.append((temp_dir, "%TEMP%"))

    appdata = os.environ.get("APPDATA")
    if appdata:
        roots.append((appdata, "%APPDATA%"))

    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        roots.append((os.path.join(local_appdata, "Programs"), "%LOCALAPPDATA%\\Programs"))

    # Deduplicar por ruta normalizada preservando orden
    seen: set[str] = set()
    unique: list[tuple[str, str]] = []
    for path, label in roots:
        norm = os.path.normcase(os.path.abspath(path))
        if norm not in seen:
            seen.add(norm)
            unique.append((path, label))
    return unique


def _scan_prefetch(
    since_ts: float,
    prefetch_dir: str,
    cancel_event: threading.Event,
) -> tuple[list[ExecutionItem], list[WarningItem]]:
    items: list[ExecutionItem] = []
    warnings: list[WarningItem] = []

    if not os.path.isdir(prefetch_dir):
        warnings.append(
            WarningItem(
                section="Ejecucion y Archivos",
                severity="info",
                message=f"Directorio Prefetch no encontrado ({prefetch_dir}).",
            )
        )
        return items, warnings

    try:
        with os.scandir(prefetch_dir) as it:
            for entry in it:
                if cancel_event.is_set():
                    break
                if not entry.name.lower().endswith(".pf"):
                    continue
                try:
                    if not entry.is_file(follow_symlinks=False):
                        continue
                    st = entry.stat(follow_symlinks=False)
                    if st.st_mtime >= since_ts:
                        items.append(
                            ExecutionItem(
                                category="Prefetch (.pf)",
                                name=entry.name,
                                path=entry.path,
                                modified=format_dt(datetime.fromtimestamp(st.st_mtime)),
                                created=format_dt(datetime.fromtimestamp(st.st_ctime)),
                                size_bytes=st.st_size,
                                source="Prefetch",
                            )
                        )
                except OSError:
                    continue
    except PermissionError:
        warnings.append(
            WarningItem(
                section="Ejecucion y Archivos",
                severity="warning",
                message="Acceso denegado a C:\\Windows\\Prefetch (requiere ejecutar como Administrador).",
            )
        )
    except OSError as exc:
        warnings.append(
            WarningItem(
                section="Ejecucion y Archivos",
                severity="warning",
                message=f"No se pudo leer {prefetch_dir}: {exc}",
            )
        )

    return items, warnings


def _scan_directory_tree(
    root_path: str,
    source_label: str,
    since_ts: float,
    cancel_event: threading.Event,
    timeout_sec: float,
    max_files: int,
) -> tuple[list[ExecutionItem], list[WarningItem]]:
    items: list[ExecutionItem] = []
    warnings: list[WarningItem] = []

    if not os.path.isdir(root_path):
        return items, warnings

    deadline = time.monotonic() + timeout_sec
    stack: list[str] = [root_path]
    scanned_count = 0
    timed_out = False
    limit_reached = False

    while stack:
        if cancel_event.is_set():
            break
        if time.monotonic() >= deadline:
            timed_out = True
            break

        current_dir = stack.pop()
        try:
            with os.scandir(current_dir) as it:
                for entry in it:
                    if cancel_event.is_set():
                        break
                    if time.monotonic() >= deadline:
                        timed_out = True
                        break

                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                            continue
                        if not entry.is_file(follow_symlinks=False):
                            continue
                    except OSError:
                        continue

                    scanned_count += 1
                    if scanned_count > max_files:
                        limit_reached = True
                        break

                    _, ext = os.path.splitext(entry.name)
                    if ext.lower() not in TARGET_EXTENSIONS:
                        continue

                    try:
                        st = entry.stat(follow_symlinks=False)
                        if st.st_mtime >= since_ts or st.st_ctime >= since_ts:
                            items.append(
                                ExecutionItem(
                                    category="Archivo/Script",
                                    name=entry.name,
                                    path=entry.path,
                                    modified=format_dt(
                                        datetime.fromtimestamp(st.st_mtime)
                                    ),
                                    created=format_dt(
                                        datetime.fromtimestamp(st.st_ctime)
                                    ),
                                    size_bytes=st.st_size,
                                    source=source_label,
                                )
                            )
                    except OSError:
                        continue
        except (PermissionError, FileNotFoundError, OSError):
            continue

        if timed_out or limit_reached:
            break

    if timed_out:
        warnings.append(
            WarningItem(
                section="Ejecucion y Archivos",
                severity="warning",
                message=f"Escaneo de '{source_label}' detenido por limite de tiempo ({timeout_sec:.0f}s).",
            )
        )
    elif limit_reached:
        warnings.append(
            WarningItem(
                section="Ejecucion y Archivos",
                severity="info",
                message=f"Escaneo de '{source_label}' alcanzo el maximo de {max_files} archivos inspeccionados.",
            )
        )

    return items, warnings


def collect_execution(
    since_dt: datetime,
    cancel_event: threading.Event,
    per_dir_timeout_sec: float = 20.0,
    max_files_per_root: int = 5000,
    prefetch_dir: str = r"C:\Windows\Prefetch",
    scan_roots: list[tuple[str, str]] | None = None,
) -> tuple[list[ExecutionItem], list[WarningItem]]:
    """Recolecta archivos Prefetch recientes y binarios/scripts en rutas sensibles."""
    all_items: list[ExecutionItem] = []
    all_warnings: list[WarningItem] = []
    since_ts = since_dt.timestamp()

    pf_items, pf_warn = _scan_prefetch(since_ts, prefetch_dir, cancel_event)
    all_items.extend(pf_items)
    all_warnings.extend(pf_warn)

    roots = scan_roots if scan_roots is not None else _default_suspicious_roots()
    for root_path, label in roots:
        if cancel_event.is_set():
            break
        dir_items, dir_warn = _scan_directory_tree(
            root_path=root_path,
            source_label=label,
            since_ts=since_ts,
            cancel_event=cancel_event,
            timeout_sec=per_dir_timeout_sec,
            max_files=max_files_per_root,
        )
        all_items.extend(dir_items)
        all_warnings.extend(dir_warn)

    all_items.sort(key=lambda item: item.modified, reverse=True)
    return all_items, all_warnings
