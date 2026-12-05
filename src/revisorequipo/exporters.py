"""Exportadores de reportes de triaje a JSON, TXT y CSV."""

from __future__ import annotations

import csv
import json
import os
import re
from datetime import datetime

from revisorequipo.models import TriageResult
from revisorequipo.utils import format_size

DISCLAIMER_TEXT = (
    "AVISO: Herramienta de triaje rapido / live response. "
    "No sustituye la adquisicion forense formal (imagen de disco/memoria y analisis offline)."
)


def _safe_filename_part(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", name.strip() or "EQUIPO")
    return cleaned[:48]


def _build_output_path(result: TriageResult, output_dir: str, ext: str) -> str:
    os.makedirs(output_dir, exist_ok=True)
    host = _safe_filename_part(result.summary.hostname)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"triaje_{host}_{stamp}.{ext}"
    return os.path.join(output_dir, filename)


def export_json(result: TriageResult, output_dir: str) -> str:
    """Exporta el resultado completo a JSON UTF-8 indentado."""
    path = _build_output_path(result, output_dir, "json")
    payload = {
        "disclaimer": DISCLAIMER_TEXT,
        **result.to_dict(),
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    return path


def export_txt(result: TriageResult, output_dir: str) -> str:
    """Exporta un reporte legible en texto plano UTF-8."""
    path = _build_output_path(result, output_dir, "txt")
    s = result.summary
    lines: list[str] = [
        "=" * 80,
        "REPORTE DE TRIAJE INICIAL DE SEGURIDAD - REVISOR DE EQUIPO",
        "=" * 80,
        DISCLAIMER_TEXT,
        "",
        f"Hostname          : {s.hostname}",
        f"Sistema Operativo : {s.os_version} (Build {s.os_build}, {s.architecture})",
        f"Usuario Actual    : {s.current_user}",
        f"Privilegios Admin : {'Si' if s.is_admin else 'No (Usuario Estandar)'}",
        f"Fecha Revision    : Desde {s.since_date}",
        f"Inicio Triaje     : {s.triage_started}",
        f"Duracion          : {result.duration_seconds:.2f} s",
        f"Cancelado         : {'Si' if result.cancelled else 'No'}",
        "",
        "--- 1. RESUMEN Y SISTEMA ---",
        f"Miembros grupo Administradores ({len(s.admin_members)}):",
    ]
    for adm in s.admin_members:
        lines.append(f"  - {adm}")

    lines.append(f"\nUsuarios Locales ({len(s.local_users)}):")
    for u in s.local_users:
        estado = "Habilitado" if u.enabled else "Deshabilitado"
        rol = "Admin" if u.is_admin else "Estandar"
        lines.append(
            f"  - {u.name} [{estado} | {rol}] Ultimo inicio: {u.last_logon} | {u.description}"
        )

    lines.append(f"\nAlertas de Borrado de Logs (1102/104) ({len(s.log_clear_events)}):")
    if not s.log_clear_events:
        lines.append("  (Sin eventos detectados desde la fecha indicada)")
    for ev in s.log_clear_events:
        lines.append(
            f"  - [{ev.timestamp}] {ev.log_name} ID {ev.event_id} | Cuenta: {ev.account} | {ev.details}"
        )

    lines.append("\n--- 2. SOFTWARE Y MSI ---")
    recent_sw = [p for p in result.installed_programs if p.is_recent]
    lines.append(
        f"Programas en Registro: {len(result.installed_programs)} total ({len(recent_sw)} recientes desde {s.since_date})"
    )
    for p in result.installed_programs:
        tag = "[RECIENTE] " if p.is_recent else ""
        lines.append(
            f"  - {tag}{p.name} ({p.version}) | {p.publisher} | Fecha: {p.install_date} | ClaveMod: {p.key_last_write} | {p.source_hive}"
        )

    lines.append(f"\nEventos MsiInstaller 1033/11707 ({len(result.msi_events)}):")
    for m in result.msi_events:
        lines.append(
            f"  - [{m.timestamp}] ID {m.event_id} | {m.product} | Usuario: {m.user} | {m.details}"
        )

    lines.append("\n--- 3. PERSISTENCIA ---")
    lines.append(f"Total hallazgos de persistencia: {len(result.persistence_items)}")
    for item in result.persistence_items:
        lines.append(
            f"  - [{item.category}] {item.name} | {item.location} | Cmd: {item.command} | Fecha: {item.timestamp} | Cuenta: {item.account} | Estado: {item.status}"
        )

    lines.append("\n--- 4. EJECUCION Y ARCHIVOS RECIENTES ---")
    lines.append(f"Total elementos recientes: {len(result.execution_items)}")
    for ex in result.execution_items:
        lines.append(
            f"  - [{ex.category}] {ex.name} | Mod: {ex.modified} | Cre: {ex.created} | Tam: {format_size(ex.size_bytes)} | Ruta: {ex.path}"
        )

    lines.append("\n--- 5. RED (TCP ESTABLISHED) ---")
    lines.append(f"Conexiones establecidas: {len(result.network_items)}")
    for net in result.network_items:
        lines.append(
            f"  - {net.local_ip}:{net.local_port} -> {net.remote_ip}:{net.remote_port} | PID {net.pid} ({net.process_name}) | {net.exe_path}"
        )

    lines.append("\n--- AVISOS Y RESTRICCIONES ---")
    if not result.warnings:
        lines.append("  (Sin avisos)")
    for w in result.warnings:
        lines.append(f"  - [{w.severity.upper()}] ({w.section}) {w.message}")

    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return path


def export_csv(result: TriageResult, output_dir: str) -> str:
    """Exporta todos los hallazgos a un CSV unificado con BOM UTF-8 (utf-8-sig)."""
    path = _build_output_path(result, output_dir, "csv")
    headers = [
        "Seccion",
        "Subcategoria",
        "Fecha",
        "Nombre",
        "Detalle",
        "Ruta_o_Destino",
        "Extra",
    ]
    rows: list[list[str]] = []
    s = result.summary

    rows.append(
        [
            "Resumen y Sistema",
            "Sistema",
            s.triage_started,
            s.hostname,
            f"{s.os_version} (Build {s.os_build})",
            f"Admin={'Si' if s.is_admin else 'No'}",
            f"Usuario={s.current_user}; Desde={s.since_date}",
        ]
    )

    for u in s.local_users:
        rows.append(
            [
                "Resumen y Sistema",
                "Usuario Local",
                u.last_logon,
                u.name,
                f"Habilitado={'Si' if u.enabled else 'No'}; Admin={'Si' if u.is_admin else 'No'}",
                "-",
                u.description,
            ]
        )

    for ev in s.log_clear_events:
        rows.append(
            [
                "Resumen y Sistema",
                f"Borrado Log ({ev.log_name} {ev.event_id})",
                ev.timestamp,
                ev.account,
                ev.details,
                ev.log_name,
                f"EventID={ev.event_id}",
            ]
        )

    for p in result.installed_programs:
        rows.append(
            [
                "Software y MSI",
                f"Registro ({'Reciente' if p.is_recent else 'Existente'})",
                p.install_date if p.install_date != "-" else p.key_last_write,
                p.name,
                f"v{p.version} | {p.publisher}",
                p.install_location,
                f"{p.source_hive}; KeyWrite={p.key_last_write}",
            ]
        )

    for m in result.msi_events:
        rows.append(
            [
                "Software y MSI",
                f"MsiInstaller ({m.event_id})",
                m.timestamp,
                m.product,
                m.details,
                "-",
                f"Usuario={m.user}",
            ]
        )

    for item in result.persistence_items:
        rows.append(
            [
                "Persistencia",
                item.category,
                item.timestamp,
                item.name,
                f"Estado={item.status}; Cuenta={item.account}",
                item.command,
                item.location,
            ]
        )

    for ex in result.execution_items:
        rows.append(
            [
                "Ejecucion y Archivos",
                ex.category,
                ex.modified,
                ex.name,
                f"Creado={ex.created}; Tam={format_size(ex.size_bytes)}",
                ex.path,
                ex.source,
            ]
        )

    for net in result.network_items:
        rows.append(
            [
                "Red",
                f"TCP {net.status}",
                s.triage_started,
                net.process_name,
                f"{net.local_ip}:{net.local_port} -> {net.remote_ip}:{net.remote_port}",
                net.exe_path,
                f"PID={net.pid}",
            ]
        )

    for w in result.warnings:
        rows.append(
            [
                "Avisos",
                w.severity.upper(),
                s.triage_started,
                w.section,
                w.message,
                "-",
                "-",
            ]
        )

    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(headers)
        writer.writerows(rows)

    return path
