"""Pruebas unitarias, de integracion ligera y UI headless para Revisor de Equipo."""

from __future__ import annotations

import csv
import json
import os
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from revisorequipo.collectors.eventlog import parse_wevtutil_xml
from revisorequipo.collectors.execution import collect_execution
from revisorequipo.collectors.network import collect_network
from revisorequipo.collectors.persistence import collect_persistence
from revisorequipo.collectors.software import collect_software
from revisorequipo.collectors.system_info import collect_system_summary
from revisorequipo.exporters import export_csv, export_json, export_txt
from revisorequipo.models import (
    ExecutionItem,
    InstalledProgram,
    LocalUser,
    LogClearEvent,
    MsiEvent,
    NetworkItem,
    PersistenceItem,
    SystemSummary,
    TriageResult,
    WarningItem,
)
from revisorequipo.utils import filetime_to_datetime, format_size


SAMPLE_EVENTS_XML = """
<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event">
  <System>
    <Provider Name="Microsoft-Windows-Eventlog" />
    <EventID>1102</EventID>
    <TimeCreated SystemTime="2026-12-01T15:30:00.1234567Z" />
    <Computer>TEST-PC</Computer>
    <Security UserID="S-1-5-21-1001" />
  </System>
  <UserData>
    <LogFileCleared xmlns="http://manifests.microsoft.com/win/2004/08/windows/eventlog">
      <SubjectUserName>admin_test</SubjectUserName>
      <SubjectDomainName>TEST-PC</SubjectDomainName>
    </LogFileCleared>
  </UserData>
</Event>
<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event">
  <System>
    <Provider Name="Microsoft-Windows-Eventlog" />
    <EventID>104</EventID>
    <TimeCreated SystemTime="2026-12-02T10:00:00.000Z" />
    <Computer>TEST-PC</Computer>
  </System>
  <UserData>
    <LogFileCleared>
      <SubjectUserName>tester</SubjectUserName>
      <Channel>System</Channel>
    </LogFileCleared>
  </UserData>
</Event>
<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event">
  <System>
    <Provider Name="MsiInstaller" />
    <EventID>1033</EventID>
    <TimeCreated SystemTime="2026-12-03T12:00:00.000Z" />
    <Computer>TEST-PC</Computer>
    <Security UserID="S-1-5-18" />
  </System>
  <EventData>
    <Data>Herramienta Demo</Data>
    <Data>1.2.0</Data>
  </EventData>
</Event>
<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event">
  <System>
    <Provider Name="MsiInstaller" />
    <EventID>11707</EventID>
    <TimeCreated SystemTime="2026-12-03T12:01:00.000Z" />
    <Computer>TEST-PC</Computer>
  </System>
  <EventData>
    <Data>Product: Herramienta Demo -- Installation completed successfully.</Data>
  </EventData>
</Event>
<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event">
  <System>
    <Provider Name="Service Control Manager" />
    <EventID>7045</EventID>
    <TimeCreated SystemTime="2026-12-04T09:15:00.000Z" />
    <Computer>TEST-PC</Computer>
  </System>
  <EventData>
    <Data Name="ServiceName">SvcSospechoso</Data>
    <Data Name="ImagePath">C:\\Users\\Public\\svc.exe</Data>
    <Data Name="ServiceType">user mode service</Data>
    <Data Name="StartType">auto start</Data>
    <Data Name="AccountName">LocalSystem</Data>
  </EventData>
</Event>
"""


class TestUtilsAndEventLog(unittest.TestCase):
    def test_parse_wevtutil_xml_all_event_types(self) -> None:
        events = parse_wevtutil_xml(SAMPLE_EVENTS_XML)
        self.assertEqual(len(events), 5)
        ids = [e["event_id"] for e in events]
        self.assertEqual(ids, [1102, 104, 1033, 11707, 7045])

        ev1102 = events[0]
        self.assertEqual(ev1102["user_data"]["SubjectUserName"], "admin_test")
        self.assertNotEqual(ev1102["timestamp"], "-")

        ev1033 = events[2]
        self.assertEqual(ev1033["positional"][0], "Herramienta Demo")

        ev7045 = events[4]
        self.assertEqual(ev7045["data"]["ServiceName"], "SvcSospechoso")
        self.assertEqual(ev7045["data"]["AccountName"], "LocalSystem")

    def test_filetime_and_size(self) -> None:
        self.assertIsNone(filetime_to_datetime(0))
        # 2020-01-01 00:00:00 UTC en FILETIME = 132223104000000000
        dt = filetime_to_datetime(132223104000000000)
        self.assertIsNotNone(dt)
        self.assertIn(dt.year, (2019, 2020))

        self.assertEqual(format_size(512), "512 B")
        self.assertEqual(format_size(2048), "2.0 KB")


class TestExecutionCollector(unittest.TestCase):
    def test_execution_filters_by_extension_and_date(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            pf_dir = os.path.join(tmpdir, "Prefetch")
            scan_dir = os.path.join(tmpdir, "Public")
            os.makedirs(pf_dir)
            os.makedirs(scan_dir)

            recent_pf = os.path.join(pf_dir, "CMD.EXE-1234.pf")
            old_pf = os.path.join(pf_dir, "OLD.EXE-9999.pf")
            recent_ps1 = os.path.join(scan_dir, "run.ps1")
            ignored_txt = os.path.join(scan_dir, "notes.txt")
            old_exe = os.path.join(scan_dir, "old.exe")

            for p in (recent_pf, old_pf, recent_ps1, ignored_txt, old_exe):
                with open(p, "wb") as fh:
                    fh.write(b"data")

            now = time.time()
            old_ts = now - 60 * 60 * 24 * 60  # 60 dias atras
            os.utime(old_pf, (old_ts, old_ts))
            os.utime(old_exe, (old_ts, old_ts))

            since_dt = datetime.now() - timedelta(days=7)
            cancel = threading.Event()
            items, warnings = collect_execution(
                since_dt=since_dt,
                cancel_event=cancel,
                prefetch_dir=pf_dir,
                scan_roots=[(scan_dir, "PublicTest")],
            )
            self.assertEqual(warnings, [])
            names = {it.name for it in items}
            self.assertIn("CMD.EXE-1234.pf", names)
            self.assertIn("run.ps1", names)
            self.assertNotIn("OLD.EXE-9999.pf", names)
            self.assertNotIn("notes.txt", names)

    def test_execution_respects_cancel_event(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            f = os.path.join(tmpdir, "a.exe")
            with open(f, "wb") as fh:
                fh.write(b"x")
            cancel = threading.Event()
            cancel.set()
            items, _ = collect_execution(
                since_dt=datetime.now() - timedelta(days=7),
                cancel_event=cancel,
                prefetch_dir=tmpdir,
                scan_roots=[(tmpdir, "Test")],
            )
            self.assertEqual(items, [])


class TestLiveCollectorsSmoke(unittest.TestCase):
    def test_collectors_smoke_no_crash(self) -> None:
        since_dt = datetime.now() - timedelta(days=1)
        cancel = threading.Event()

        summary, w1 = collect_system_summary(since_dt, cancel)
        self.assertTrue(bool(summary.hostname))
        self.assertIsInstance(w1, list)

        progs, msi, w2 = collect_software(since_dt, cancel)
        self.assertIsInstance(progs, list)
        self.assertIsInstance(msi, list)
        self.assertIsInstance(w2, list)

        pers, w3 = collect_persistence(since_dt, cancel)
        self.assertIsInstance(pers, list)
        self.assertIsInstance(w3, list)

        nets, w4 = collect_network(cancel)
        self.assertIsInstance(nets, list)
        self.assertIsInstance(w4, list)


class TestExportersAndUI(unittest.TestCase):
    def _sample_result(self) -> TriageResult:
        summary = SystemSummary(
            hostname="WIN11-TEST",
            os_version="Windows 11 Pro (23H2)",
            os_build="22631.1",
            architecture="AMD64",
            is_admin=False,
            current_user="analista",
            triage_started="2026-12-05 15:00:00",
            since_date="2026-11-05",
            local_users=[
                LocalUser("analista", True, True, "2026-12-05 14:00:00", "Cuenta local")
            ],
            admin_members=["WIN11-TEST\\analista (Local)"],
            log_clear_events=[
                LogClearEvent("System", 104, "2026-12-04 10:00:00", "analista", "Canal System")
            ],
        )
        return TriageResult(
            summary=summary,
            installed_programs=[
                InstalledProgram(
                    "App Demo",
                    "1.0",
                    "Demo Corp",
                    "2026-12-01",
                    "2026-12-01 12:00:00",
                    "C:\\Program Files\\Demo",
                    "msiexec /x {1}",
                    "HKLM (64-bit)",
                    True,
                )
            ],
            msi_events=[
                MsiEvent("2026-12-01 12:00:00", 1033, "App Demo", "S-1-5-18", "OK")
            ],
            persistence_items=[
                PersistenceItem(
                    "Run/RunOnce",
                    "Updater",
                    "HKCU\\...\\Run",
                    "C:\\Users\\Public\\upd.exe",
                    "2026-12-02 09:00:00",
                    "analista",
                    "Activo",
                )
            ],
            execution_items=[
                ExecutionItem(
                    "Archivo/Script",
                    "upd.exe",
                    "C:\\Users\\Public\\upd.exe",
                    "2026-12-02 09:00:00",
                    "2026-12-02 09:00:00",
                    4096,
                    "C:\\Users\\Public",
                )
            ],
            network_items=[
                NetworkItem(
                    "192.168.1.10",
                    55123,
                    "93.184.216.34",
                    443,
                    "ESTABLISHED",
                    4321,
                    "upd.exe",
                    "C:\\Users\\Public\\upd.exe",
                )
            ],
            warnings=[WarningItem("Resumen y Sistema", "warning", "Prueba de aviso")],
            cancelled=False,
            duration_seconds=1.25,
        )

    def test_exporters(self) -> None:
        res = self._sample_result()
        with tempfile.TemporaryDirectory() as tmpdir:
            j_path = export_json(res, tmpdir)
            t_path = export_txt(res, tmpdir)
            c_path = export_csv(res, tmpdir)

            with open(j_path, "r", encoding="utf-8") as fh:
                j_data = json.load(fh)
            self.assertEqual(j_data["summary"]["hostname"], "WIN11-TEST")
            self.assertIn("live response", j_data["disclaimer"].lower())

            with open(t_path, "r", encoding="utf-8") as fh:
                t_text = fh.read()
            self.assertIn("WIN11-TEST", t_text)
            self.assertIn("App Demo", t_text)

            with open(c_path, "r", encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.reader(fh))
            self.assertGreater(len(rows), 5)
            self.assertEqual(rows[0][0], "Seccion")

    def test_main_window_headless(self) -> None:
        from PySide6.QtWidgets import QApplication
        from revisorequipo.ui.main_window import MainWindow

        app = QApplication.instance() or QApplication([])
        self.assertIsNotNone(app)

        win = MainWindow()
        res = self._sample_result()
        win.populate_results(res)

        self.assertEqual(win.kpi_host[1].text(), "WIN11-TEST")
        self.assertEqual(win.sw_proxy.rowCount(), 1)
        self.assertEqual(win.persist_proxy.rowCount(), 1)
        self.assertEqual(win.net_proxy.rowCount(), 1)

        win.search_input.setText("NO_EXISTE_XYZ")
        self.assertEqual(win.persist_proxy.rowCount(), 0)
        win.search_input.setText("Updater")
        self.assertEqual(win.persist_proxy.rowCount(), 1)

        win.apply_theme(dark=False)
        win.apply_theme(dark=True)
        win.close()


if __name__ == "__main__":
    unittest.main()
