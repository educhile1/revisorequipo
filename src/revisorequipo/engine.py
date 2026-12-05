"""Motor de orquestacion de triaje de seguridad."""

from __future__ import annotations

import os
import platform
import socket
import threading
import time
from datetime import datetime
from typing import Callable

from revisorequipo.collectors.execution import collect_execution
from revisorequipo.collectors.network import collect_network
from revisorequipo.collectors.persistence import collect_persistence
from revisorequipo.collectors.software import collect_software
from revisorequipo.collectors.system_info import collect_system_summary
from revisorequipo.models import (
    ExecutionItem,
    InstalledProgram,
    MsiEvent,
    NetworkItem,
    PersistenceItem,
    SystemSummary,
    TriageResult,
    WarningItem,
)
from revisorequipo.utils import format_dt, is_admin


class TriageEngine:
    """Ejecuta las 5 etapas del triaje de seguridad con cancelacion y tolerancia a fallos."""

    def run(
        self,
        since_dt: datetime,
        cancel_event: threading.Event,
        progress_cb: Callable[[int, str], None] | None = None,
    ) -> TriageResult:
        started_monotonic = time.monotonic()

        def notify(pct: int, msg: str) -> None:
            if progress_cb is not None:
                progress_cb(pct, msg)

        warnings: list[WarningItem] = []

        # Resumen fallback en caso de error critico en etapa 1
        summary = SystemSummary(
            hostname=socket.gethostname(),
            os_version=platform.platform(),
            os_build=platform.version(),
            architecture=platform.machine() or "AMD64",
            is_admin=is_admin(),
            current_user=os.environ.get("USERNAME", "-"),
            triage_started=format_dt(datetime.now()),
            since_date=since_dt.strftime("%Y-%m-%d"),
        )
        installed_programs: list[InstalledProgram] = []
        msi_events: list[MsiEvent] = []
        persistence_items: list[PersistenceItem] = []
        execution_items: list[ExecutionItem] = []
        network_items: list[NetworkItem] = []

        # Etapa 1: Resumen y Sistema
        notify(5, "Recolectando resumen del sistema, usuarios y alertas de logs...")
        try:
            summary, w = collect_system_summary(since_dt, cancel_event)
            warnings.extend(w)
        except Exception as exc:
            warnings.append(
                WarningItem("Resumen y Sistema", "error", f"Fallo inesperado: {exc}")
            )

        # Etapa 2: Software y MSI
        if not cancel_event.is_set():
            notify(25, "Analizando software instalado y eventos MsiInstaller...")
            try:
                installed_programs, msi_events, w = collect_software(
                    since_dt, cancel_event
                )
                warnings.extend(w)
            except Exception as exc:
                warnings.append(
                    WarningItem("Software y MSI", "error", f"Fallo inesperado: {exc}")
                )

        # Etapa 3: Persistencia
        if not cancel_event.is_set():
            notify(48, "Revisando claves Run/RunOnce, servicios 7045 y tareas programadas...")
            try:
                persistence_items, w = collect_persistence(since_dt, cancel_event)
                warnings.extend(w)
            except Exception as exc:
                warnings.append(
                    WarningItem("Persistencia", "error", f"Fallo inesperado: {exc}")
                )

        # Etapa 4: Ejecucion y Archivos Recientes
        if not cancel_event.is_set():
            notify(70, "Escaneando Prefetch y archivos recientes en rutas de riesgo...")
            try:
                execution_items, w = collect_execution(since_dt, cancel_event)
                warnings.extend(w)
            except Exception as exc:
                warnings.append(
                    WarningItem(
                        "Ejecucion y Archivos", "error", f"Fallo inesperado: {exc}"
                    )
                )

        # Etapa 5: Red
        if not cancel_event.is_set():
            notify(90, "Inspeccionando conexiones TCP ESTABLISHED y procesos...")
            try:
                network_items, w = collect_network(cancel_event)
                warnings.extend(w)
            except Exception as exc:
                warnings.append(
                    WarningItem("Red", "error", f"Fallo inesperado: {exc}")
                )

        cancelled = cancel_event.is_set()
        duration = round(time.monotonic() - started_monotonic, 2)
        if cancelled:
            warnings.append(
                WarningItem(
                    "General",
                    "warning",
                    "El triaje fue cancelado antes de finalizar; los resultados pueden estar incompletos.",
                )
            )
            notify(100, f"Triaje cancelado ({duration:.1f} s).")
        else:
            notify(100, f"Triaje completado en {duration:.1f} s.")

        return TriageResult(
            summary=summary,
            installed_programs=installed_programs,
            msi_events=msi_events,
            persistence_items=persistence_items,
            execution_items=execution_items,
            network_items=network_items,
            warnings=warnings,
            cancelled=cancelled,
            duration_seconds=duration,
        )
