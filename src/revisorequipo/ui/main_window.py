"""Ventana principal de Revisor de Equipo (Windows 11 Fluent UI)."""

from __future__ import annotations

from datetime import datetime, time as dt_time

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QStatusBar,
    QTableView,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from revisorequipo import APP_NAME, __version__
from revisorequipo.exporters import export_csv, export_json, export_txt
from revisorequipo.models import TriageResult
from revisorequipo.ui.table_model import FindingsTableModel, MultiColumnFilterProxyModel
from revisorequipo.ui.theme import DARK_THEME_QSS, LIGHT_THEME_QSS
from revisorequipo.ui.worker import TriageWorker
from revisorequipo.utils import format_size, is_admin, relaunch_as_admin


class MainWindow(QMainWindow):
    """Interfaz principal para triaje rapido de seguridad en Windows 11."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{__version__} - Triaje de Seguridad Windows 11")
        self.setMinimumSize(1100, 720)
        self.resize(1280, 820)

        self._dark_mode = True
        self._worker: TriageWorker | None = None
        self._last_result: TriageResult | None = None
        self._last_focused_table: QTableView | None = None

        self._build_ui()
        self.apply_theme(dark=True)

    # ------------------------------------------------------------------
    # Construccion de la UI
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(14, 14, 14, 10)
        root_layout.setSpacing(10)

        # 1. Encabezado
        header_card = QFrame()
        header_card.setObjectName("HeaderCard")
        header_layout = QHBoxLayout(header_card)
        header_layout.setContentsMargins(16, 12, 16, 12)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title_lbl = QLabel(APP_NAME)
        title_lbl.setObjectName("AppTitle")
        subtitle_lbl = QLabel(
            "Herramienta portable de triaje inicial y deteccion de actividad reciente en Windows 11"
        )
        subtitle_lbl.setObjectName("AppSubtitle")
        title_col.addWidget(title_lbl)
        title_col.addWidget(subtitle_lbl)
        header_layout.addLayout(title_col, 1)

        admin_active = is_admin()
        self.admin_badge = QLabel(
            "Modo Administrador" if admin_active else "Usuario Estandar (Limitado)"
        )
        self.admin_badge.setObjectName(
            "AdminBadgeOk" if admin_active else "AdminBadgeWarn"
        )
        header_layout.addWidget(self.admin_badge)

        self.theme_btn = QPushButton("Tema Claro")
        self.theme_btn.setToolTip("Alternar entre tema oscuro y tema claro")
        self.theme_btn.clicked.connect(self._toggle_theme)
        header_layout.addWidget(self.theme_btn)

        root_layout.addWidget(header_card)

        # 2. Banner de aviso de privilegios (solo si NO es administrador)
        self.admin_banner = QFrame()
        self.admin_banner.setObjectName("AdminBanner")
        admin_layout = QHBoxLayout(self.admin_banner)
        admin_layout.setContentsMargins(12, 8, 12, 8)
        admin_text = QLabel(
            "Ejecutando sin privilegios de Administrador. Pueden quedar restringidos: "
            "Registro Security (Evento 1102), C:\\Windows\\Prefetch y rutas de procesos SYSTEM."
        )
        admin_text.setObjectName("BannerText")
        admin_text.setWordWrap(True)
        admin_layout.addWidget(admin_text, 1)

        self.elevate_btn = QPushButton("Relanzar como Administrador")
        self.elevate_btn.setObjectName("WarnActionButton")
        self.elevate_btn.clicked.connect(self._on_relaunch_admin)
        admin_layout.addWidget(self.elevate_btn)

        self.admin_banner.setVisible(not admin_active)
        root_layout.addWidget(self.admin_banner)

        # 3. Banner visible de descargo Live Response / Triaje Rapido
        disclaimer_banner = QFrame()
        disclaimer_banner.setObjectName("DisclaimerBanner")
        disc_layout = QHBoxLayout(disclaimer_banner)
        disc_layout.setContentsMargins(12, 7, 12, 7)
        disc_lbl = QLabel(
            "AVISO DE TRIAJE RAPIDO / LIVE RESPONSE: Esta aplicacion realiza una inspeccion en vivo "
            "para deteccion inicial. Para preservar evidencia forense formal se requiere adquisicion "
            "de imagen de disco/memoria y analisis offline."
        )
        disc_lbl.setObjectName("BannerText")
        disc_lbl.setWordWrap(True)
        disc_layout.addWidget(disc_lbl)
        root_layout.addWidget(disclaimer_banner)

        # 4. Panel de controles (Fecha, Ejecutar, Cancelar, Progreso, Exportar)
        control_card = QFrame()
        control_card.setObjectName("ControlCard")
        ctrl_vbox = QVBoxLayout(control_card)
        ctrl_vbox.setContentsMargins(14, 10, 14, 10)
        ctrl_vbox.setSpacing(8)

        row_top = QHBoxLayout()
        row_top.setSpacing(8)

        row_top.addWidget(QLabel("Revisar desde:"))
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.setDate(QDate.currentDate().addDays(-30))
        self.date_edit.setMaximumDate(QDate.currentDate())
        row_top.addWidget(self.date_edit)

        for days, label in ((7, "7d"), (30, "30d"), (90, "90d")):
            btn = QPushButton(label)
            btn.setToolTip(f"Establecer fecha hace {days} dias")
            btn.clicked.connect(lambda _checked=False, d=days: self._set_days_ago(d))
            row_top.addWidget(btn)

        row_top.addSpacing(12)

        self.run_btn = QPushButton("Ejecutar Triaje")
        self.run_btn.setObjectName("PrimaryButton")
        self.run_btn.clicked.connect(self._on_run_triage)
        row_top.addWidget(self.run_btn)

        self.cancel_btn = QPushButton("Cancelar")
        self.cancel_btn.setObjectName("DangerButton")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._on_cancel_triage)
        row_top.addWidget(self.cancel_btn)

        row_top.addStretch(1)

        row_top.addWidget(QLabel("Formato:"))
        self.export_format_combo = QComboBox()
        self.export_format_combo.addItems(["JSON", "TXT", "CSV", "Todos (JSON+TXT+CSV)"])
        row_top.addWidget(self.export_format_combo)

        self.export_btn = QPushButton("Exportar reporte...")
        self.export_btn.setEnabled(False)
        self.export_btn.clicked.connect(self._on_export_report)
        row_top.addWidget(self.export_btn)

        ctrl_vbox.addLayout(row_top)

        row_prog = QHBoxLayout()
        row_prog.setSpacing(10)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        row_prog.addWidget(self.progress_bar, 1)

        self.progress_label = QLabel("Listo para iniciar el triaje.")
        self.progress_label.setMinimumWidth(340)
        row_prog.addWidget(self.progress_label)
        ctrl_vbox.addLayout(row_prog)

        root_layout.addWidget(control_card)

        # 5. Barra de busqueda y Copiar hallazgo
        filter_row = QHBoxLayout()
        filter_row.setSpacing(8)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Buscar / filtrar hallazgos en la pestana actual..."
        )
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._apply_search_filter)
        filter_row.addWidget(self.search_input, 1)

        self.copy_btn = QPushButton("Copiar hallazgo")
        self.copy_btn.setToolTip(
            "Copia la(s) fila(s) seleccionada(s) de la tabla activa al portapapeles"
        )
        self.copy_btn.clicked.connect(self._on_copy_finding)
        filter_row.addWidget(self.copy_btn)
        root_layout.addLayout(filter_row)

        # 6. Pestanas de resultados
        self.tabs = QTabWidget()
        root_layout.addWidget(self.tabs, 1)

        self._build_tab_summary()
        self._build_tab_software()
        self._build_tab_persistence()
        self._build_tab_execution()
        self._build_tab_network()

        self.tabs.currentChanged.connect(
            lambda _idx: self._apply_search_filter(self.search_input.text())
        )

        # Barra de estado
        status = QStatusBar()
        status.showMessage("Listo.")
        self.setStatusBar(status)

    def _create_table_view(
        self, headers: list[str]
    ) -> tuple[QTableView, FindingsTableModel, MultiColumnFilterProxyModel]:
        model = FindingsTableModel(headers)
        proxy = MultiColumnFilterProxyModel()
        proxy.setSourceModel(model)

        view = QTableView()
        view.setModel(proxy)
        view.setSortingEnabled(True)
        view.setAlternatingRowColors(True)
        view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        view.verticalHeader().setVisible(False)
        view.horizontalHeader().setStretchLastSection(True)
        view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        view.clicked.connect(lambda _idx, v=view: self._set_focused_table(v))
        return view, model, proxy

    def _set_focused_table(self, view: QTableView) -> None:
        self._last_focused_table = view

    # --- Tab 1: Resumen y Sistema ---
    def _build_tab_summary(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(10)

        self.kpi_host = self._make_kpi_card("Hostname", "-")
        self.kpi_os = self._make_kpi_card("Version de Windows", "-")
        self.kpi_users = self._make_kpi_card("Usuarios Locales", "0")
        self.kpi_admins = self._make_kpi_card("Grupo Administradores", "0")
        self.kpi_logclear = self._make_kpi_card("Alertas Borrado Logs (1102/104)", "0")

        kpi_grid.addWidget(self.kpi_host[0], 0, 0)
        kpi_grid.addWidget(self.kpi_os[0], 0, 1)
        kpi_grid.addWidget(self.kpi_users[0], 0, 2)
        kpi_grid.addWidget(self.kpi_admins[0], 0, 3)
        kpi_grid.addWidget(self.kpi_logclear[0], 0, 4)
        layout.addLayout(kpi_grid)

        self.admins_list_label = QLabel("Miembros Administradores: -")
        self.admins_list_label.setWordWrap(True)
        layout.addWidget(self.admins_list_label)

        splitter = QSplitter(Qt.Orientation.Vertical)

        # Tabla usuarios locales
        users_box = QWidget()
        u_lay = QVBoxLayout(users_box)
        u_lay.setContentsMargins(0, 0, 0, 0)
        u_lbl = QLabel("Usuarios Locales")
        u_lbl.setObjectName("SectionTitle")
        u_lay.addWidget(u_lbl)
        self.users_table, self.users_model, self.users_proxy = self._create_table_view(
            ["Usuario", "Habilitado", "Es Admin", "Ultimo Inicio de Sesion", "Descripcion"]
        )
        u_lay.addWidget(self.users_table)
        splitter.addWidget(users_box)

        # Tabla borrado de logs
        logs_box = QWidget()
        l_lay = QVBoxLayout(logs_box)
        l_lay.setContentsMargins(0, 0, 0, 0)
        l_lbl = QLabel("Alertas de Borrado de Logs (Eventos 1102 / 104)")
        l_lbl.setObjectName("SectionTitle")
        l_lay.addWidget(l_lbl)
        self.logclear_table, self.logclear_model, self.logclear_proxy = self._create_table_view(
            ["Fecha", "Registro", "Event ID", "Cuenta", "Detalle"]
        )
        l_lay.addWidget(self.logclear_table)
        splitter.addWidget(logs_box)

        # Tabla avisos del triaje
        warn_box = QWidget()
        w_lay = QVBoxLayout(warn_box)
        w_lay.setContentsMargins(0, 0, 0, 0)
        w_lbl = QLabel("Avisos y Restricciones de Ejecucion")
        w_lbl.setObjectName("SectionTitle")
        w_lay.addWidget(w_lbl)
        self.warnings_table, self.warnings_model, self.warnings_proxy = self._create_table_view(
            ["Seccion", "Severidad", "Mensaje"]
        )
        w_lay.addWidget(self.warnings_table)
        splitter.addWidget(warn_box)

        splitter.setSizes([220, 170, 140])
        layout.addWidget(splitter, 1)

        self.tabs.addTab(tab, "1. Resumen y Sistema")

    def _make_kpi_card(self, title: str, initial_val: str) -> tuple[QFrame, QLabel]:
        card = QFrame()
        card.setObjectName("KpiCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(2)
        lbl = QLabel(title)
        lbl.setObjectName("KpiLabel")
        val = QLabel(initial_val)
        val.setObjectName("KpiValue")
        val.setWordWrap(True)
        lay.addWidget(lbl)
        lay.addWidget(val)
        return card, val

    # --- Tab 2: Software y MSI ---
    def _build_tab_software(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        top_opts = QHBoxLayout()
        self.recent_sw_only_cb = QCheckBox(
            "Mostrar solo programas recientes (instalados o modificados desde la fecha seleccionada)"
        )
        self.recent_sw_only_cb.toggled.connect(self._on_software_filter_changed)
        top_opts.addWidget(self.recent_sw_only_cb)
        top_opts.addStretch(1)
        layout.addLayout(top_opts)

        splitter = QSplitter(Qt.Orientation.Vertical)

        reg_box = QWidget()
        r_lay = QVBoxLayout(reg_box)
        r_lay.setContentsMargins(0, 0, 0, 0)
        r_lbl = QLabel("Programas Instalados en Registro (HKLM / WOW6432Node / HKCU)")
        r_lbl.setObjectName("SectionTitle")
        r_lay.addWidget(r_lbl)
        self.sw_table, self.sw_model, self.sw_proxy = self._create_table_view(
            [
                "Reciente",
                "Nombre",
                "Version",
                "Editor",
                "Fecha Instalacion",
                "Modificacion Clave",
                "Origen Registro",
                "Ubicacion",
                "Comando Desinstalacion",
            ]
        )
        r_lay.addWidget(self.sw_table)
        splitter.addWidget(reg_box)

        msi_box = QWidget()
        m_lay = QVBoxLayout(msi_box)
        m_lay.setContentsMargins(0, 0, 0, 0)
        m_lbl = QLabel("Eventos MsiInstaller (IDs 1033 y 11707)")
        m_lbl.setObjectName("SectionTitle")
        m_lay.addWidget(m_lbl)
        self.msi_table, self.msi_model, self.msi_proxy = self._create_table_view(
            ["Fecha", "Event ID", "Producto", "Usuario SID", "Detalle"]
        )
        m_lay.addWidget(self.msi_table)
        splitter.addWidget(msi_box)

        splitter.setSizes([340, 180])
        layout.addWidget(splitter, 1)

        self.tabs.addTab(tab, "2. Software y MSI")

    # --- Tab 3: Persistencia ---
    def _build_tab_persistence(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Categoria:"))
        self.persist_cat_combo = QComboBox()
        self.persist_cat_combo.addItems(
            ["Todos", "Run/RunOnce", "Servicio 7045", "Tarea Programada"]
        )
        self.persist_cat_combo.currentTextChanged.connect(self._on_persistence_cat_changed)
        bar.addWidget(self.persist_cat_combo)
        bar.addStretch(1)
        layout.addLayout(bar)

        self.persist_table, self.persist_model, self.persist_proxy = self._create_table_view(
            ["Categoria", "Nombre", "Fecha", "Ubicacion / Origen", "Comando / Ruta", "Cuenta", "Estado"]
        )
        layout.addWidget(self.persist_table, 1)

        self.tabs.addTab(tab, "3. Persistencia")

    # --- Tab 4: Ejecucion y Archivos Recientes ---
    def _build_tab_execution(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Tipo:"))
        self.exec_cat_combo = QComboBox()
        self.exec_cat_combo.addItems(["Todos", "Prefetch (.pf)", "Archivo/Script"])
        self.exec_cat_combo.currentTextChanged.connect(self._on_exec_cat_changed)
        bar.addWidget(self.exec_cat_combo)
        bar.addStretch(1)
        layout.addLayout(bar)

        self.exec_table, self.exec_model, self.exec_proxy = self._create_table_view(
            ["Categoria", "Nombre", "Modificado", "Creado", "Tamano", "Origen", "Ruta Completa"]
        )
        layout.addWidget(self.exec_table, 1)

        self.tabs.addTab(tab, "4. Ejecucion y Archivos")

    # --- Tab 5: Red ---
    def _build_tab_network(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        lbl = QLabel("Conexiones TCP Activas (ESTABLISHED)")
        lbl.setObjectName("SectionTitle")
        layout.addWidget(lbl)

        self.net_table, self.net_model, self.net_proxy = self._create_table_view(
            [
                "IP Local",
                "Puerto Local",
                "IP Remota",
                "Puerto Remoto",
                "Estado",
                "PID",
                "Proceso",
                "Ruta Ejecutable",
            ]
        )
        layout.addWidget(self.net_table, 1)

        self.tabs.addTab(tab, "5. Red")

    # ------------------------------------------------------------------
    # Tema y Acciones
    # ------------------------------------------------------------------
    def apply_theme(self, dark: bool) -> None:
        self._dark_mode = dark
        app = QGuiApplication.instance()
        qss = DARK_THEME_QSS if dark else LIGHT_THEME_QSS
        if app is not None:
            app.setStyleSheet(qss)
        else:
            self.setStyleSheet(qss)
        self.theme_btn.setText("Tema Claro" if dark else "Tema Oscuro")

    def _toggle_theme(self) -> None:
        self.apply_theme(not self._dark_mode)

    def _set_days_ago(self, days: int) -> None:
        self.date_edit.setDate(QDate.currentDate().addDays(-days))

    def _on_relaunch_admin(self) -> None:
        ok, err = relaunch_as_admin()
        if ok:
            self.close()
        else:
            QMessageBox.warning(
                self,
                "Elevacion UAC",
                f"No se pudo relanzar como Administrador.\nDetalle: {err}",
            )

    def _on_run_triage(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return

        qdate = self.date_edit.date()
        since_dt = datetime.combine(
            datetime(qdate.year(), qdate.month(), qdate.day()).date(),
            dt_time.min,
        )

        self.run_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.export_btn.setEnabled(False)
        self.progress_bar.setValue(0)
        self.progress_label.setText("Iniciando triaje...")
        self.statusBar().showMessage(f"Ejecutando triaje desde {since_dt.strftime('%Y-%m-%d')}...")

        self._worker = TriageWorker(since_dt=since_dt, parent=self)
        self._worker.progress.connect(self._on_worker_progress)
        self._worker.finished_result.connect(self._on_worker_finished)
        self._worker.failed.connect(self._on_worker_failed)
        self._worker.start()

    def _on_cancel_triage(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel()
            self.cancel_btn.setEnabled(False)
            self.progress_label.setText("Cancelando tareas en curso...")

    def _on_worker_progress(self, pct: int, msg: str) -> None:
        self.progress_bar.setValue(pct)
        self.progress_label.setText(msg)

    def _on_worker_finished(self, result: TriageResult) -> None:
        self._last_result = result
        self.populate_results(result)
        self.run_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.export_btn.setEnabled(True)

        estado = "cancelado" if result.cancelled else "completado"
        self.statusBar().showMessage(
            f"Triaje {estado} en {result.duration_seconds:.2f} s | "
            f"Avisos: {len(result.warnings)}"
        )

    def _on_worker_failed(self, err: str) -> None:
        self.run_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.progress_label.setText("Error durante el triaje.")
        QMessageBox.critical(self, "Error en Triaje", f"Ocurrio un error inesperado:\n{err}")

    def populate_results(self, result: TriageResult) -> None:
        """Carga los resultados de TriageResult en todas las vistas y tablas."""
        s = result.summary
        self.kpi_host[1].setText(s.hostname)
        self.kpi_os[1].setText(f"{s.os_version}\nBuild {s.os_build}")
        self.kpi_users[1].setText(str(len(s.local_users)))
        self.kpi_admins[1].setText(str(len(s.admin_members)))

        log_clear_count = len(s.log_clear_events)
        self.kpi_logclear[1].setText(str(log_clear_count))
        self.kpi_logclear[1].setObjectName(
            "KpiAlertValue" if log_clear_count > 0 else "KpiValue"
        )
        # Re-evaluar estilo si cambio objectName
        self.kpi_logclear[1].style().unpolish(self.kpi_logclear[1])
        self.kpi_logclear[1].style().polish(self.kpi_logclear[1])

        admins_str = ", ".join(s.admin_members) if s.admin_members else "No detectados"
        self.admins_list_label.setText(f"Miembros grupo Administradores: {admins_str}")

        self.users_model.set_rows(
            [
                [
                    u.name,
                    "Si" if u.enabled else "No",
                    "Si" if u.is_admin else "No",
                    u.last_logon,
                    u.description or "-",
                ]
                for u in s.local_users
            ]
        )
        self.logclear_model.set_rows(
            [
                [ev.timestamp, ev.log_name, ev.event_id, ev.account, ev.details]
                for ev in s.log_clear_events
            ]
        )
        self.warnings_model.set_rows(
            [[w.section, w.severity.upper(), w.message] for w in result.warnings]
        )

        # Software y MSI
        self.sw_model.set_rows(
            [
                [
                    "Si" if p.is_recent else "No",
                    p.name,
                    p.version,
                    p.publisher,
                    p.install_date,
                    p.key_last_write,
                    p.source_hive,
                    p.install_location,
                    p.uninstall_string,
                ]
                for p in result.installed_programs
            ]
        )
        self.msi_model.set_rows(
            [
                [m.timestamp, m.event_id, m.product, m.user, m.details]
                for m in result.msi_events
            ]
        )

        # Persistencia
        self.persist_model.set_rows(
            [
                [
                    item.category,
                    item.name,
                    item.timestamp,
                    item.location,
                    item.command,
                    item.account,
                    item.status,
                ]
                for item in result.persistence_items
            ]
        )

        # Ejecucion
        self.exec_model.set_rows(
            [
                [
                    ex.category,
                    ex.name,
                    ex.modified,
                    ex.created,
                    format_size(ex.size_bytes),
                    ex.source,
                    ex.path,
                ]
                for ex in result.execution_items
            ]
        )

        # Red
        self.net_model.set_rows(
            [
                [
                    n.local_ip,
                    n.local_port,
                    n.remote_ip,
                    n.remote_port,
                    n.status,
                    n.pid,
                    n.process_name,
                    n.exe_path,
                ]
                for n in result.network_items
            ]
        )

        # Actualizar conteos en titulos de pestanas
        self.tabs.setTabText(0, f"1. Resumen y Sistema ({len(result.warnings)} avisos)")
        self.tabs.setTabText(
            1,
            f"2. Software y MSI ({len(result.installed_programs)} / {len(result.msi_events)})",
        )
        self.tabs.setTabText(2, f"3. Persistencia ({len(result.persistence_items)})")
        self.tabs.setTabText(3, f"4. Ejecucion y Archivos ({len(result.execution_items)})")
        self.tabs.setTabText(4, f"5. Red ({len(result.network_items)})")

        for tv in (
            self.users_table,
            self.logclear_table,
            self.warnings_table,
            self.sw_table,
            self.msi_table,
            self.persist_table,
            self.exec_table,
            self.net_table,
        ):
            tv.resizeColumnsToContents()

    # ------------------------------------------------------------------
    # Filtros y Copiado
    # ------------------------------------------------------------------
    def _all_proxies(self) -> list[MultiColumnFilterProxyModel]:
        return [
            self.users_proxy,
            self.logclear_proxy,
            self.warnings_proxy,
            self.sw_proxy,
            self.msi_proxy,
            self.persist_proxy,
            self.exec_proxy,
            self.net_proxy,
        ]

    def _apply_search_filter(self, text: str) -> None:
        for proxy in self._all_proxies():
            proxy.set_search_text(text)

    def _on_software_filter_changed(self, checked: bool) -> None:
        if checked:
            self.sw_proxy.set_exact_filter(0, "Si")
        else:
            self.sw_proxy.set_exact_filter(None, None)

    def _on_persistence_cat_changed(self, cat: str) -> None:
        if cat == "Todos":
            self.persist_proxy.set_exact_filter(None, None)
        else:
            self.persist_proxy.set_exact_filter(0, cat)

    def _on_exec_cat_changed(self, cat: str) -> None:
        if cat == "Todos":
            self.exec_proxy.set_exact_filter(None, None)
        else:
            self.exec_proxy.set_exact_filter(0, cat)

    def _active_tables_in_current_tab(self) -> list[QTableView]:
        idx = self.tabs.currentIndex()
        mapping = {
            0: [self.users_table, self.logclear_table, self.warnings_table],
            1: [self.sw_table, self.msi_table],
            2: [self.persist_table],
            3: [self.exec_table],
            4: [self.net_table],
        }
        return mapping.get(idx, [])

    def _on_copy_finding(self) -> None:
        candidates = self._active_tables_in_current_tab()
        target_table: QTableView | None = None

        if self._last_focused_table in candidates and self._last_focused_table.selectionModel().hasSelection():
            target_table = self._last_focused_table
        else:
            for tv in candidates:
                if tv.selectionModel() and tv.selectionModel().hasSelection():
                    target_table = tv
                    break

        if target_table is None:
            QMessageBox.information(
                self,
                "Copiar hallazgo",
                "Seleccione al menos una fila en alguna tabla de la pestana actual.",
            )
            return

        proxy = target_table.model()
        source_model = proxy.sourceModel() if isinstance(proxy, MultiColumnFilterProxyModel) else proxy
        selected_rows = target_table.selectionModel().selectedRows()
        lines: list[str] = []

        for proxy_idx in selected_rows:
            if isinstance(proxy, MultiColumnFilterProxyModel):
                src_idx = proxy.mapToSource(proxy_idx)
                row_num = src_idx.row()
            else:
                row_num = proxy_idx.row()
            if isinstance(source_model, FindingsTableModel):
                lines.append(source_model.format_row_for_clipboard(row_num))

        text = "\n".join(line for line in lines if line)
        if text:
            QGuiApplication.clipboard().setText(text)
            self.statusBar().showMessage(
                f"Se copiaron {len(lines)} hallazgo(s) al portapapeles.", 5000
            )

    def _on_export_report(self) -> None:
        if self._last_result is None:
            return

        dest_dir = QFileDialog.getExistingDirectory(
            self,
            "Seleccionar carpeta de destino (ej. unidad USB externa)",
            "",
        )
        if not dest_dir:
            return

        fmt = self.export_format_combo.currentText()
        exported: list[str] = []
        try:
            if fmt in ("JSON", "Todos (JSON+TXT+CSV)"):
                exported.append(export_json(self._last_result, dest_dir))
            if fmt in ("TXT", "Todos (JSON+TXT+CSV)"):
                exported.append(export_txt(self._last_result, dest_dir))
            if fmt in ("CSV", "Todos (JSON+TXT+CSV)"):
                exported.append(export_csv(self._last_result, dest_dir))
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Error al exportar",
                f"No se pudo guardar el reporte en '{dest_dir}':\n{exc}",
            )
            return

        files_msg = "\n".join(exported)
        self.statusBar().showMessage(f"Reporte exportado en {dest_dir}", 6000)
        QMessageBox.information(
            self,
            "Exportacion completada",
            f"Reporte(s) guardado(s) correctamente:\n\n{files_msg}",
        )
