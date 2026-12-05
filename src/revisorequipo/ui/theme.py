"""Hojas de estilo QSS estilo Windows 11 Fluent (Modo Oscuro y Modo Claro)."""

DARK_THEME_QSS = """
QMainWindow, QWidget {
    background-color: #181A20;
    color: #F3F4F6;
    font-family: "Segoe UI", "Segoe UI Variable", Arial, sans-serif;
    font-size: 13px;
}

QFrame#HeaderCard, QFrame#ControlCard, QFrame#KpiCard {
    background-color: #20232B;
    border: 1px solid #2E3340;
    border-radius: 10px;
}

QFrame#DisclaimerBanner {
    background-color: #1B2838;
    border: 1px solid #2B4C7E;
    border-radius: 8px;
}

QFrame#AdminBanner {
    background-color: #332613;
    border: 1px solid #8A5A12;
    border-radius: 8px;
}

QLabel#AppTitle {
    font-size: 20px;
    font-weight: 700;
    color: #FFFFFF;
}

QLabel#AppSubtitle {
    font-size: 12px;
    color: #9CA3AF;
}

QLabel#SectionTitle {
    font-size: 13px;
    font-weight: 600;
    color: #E5E7EB;
    padding: 2px 0px;
}

QLabel#KpiLabel {
    font-size: 11px;
    color: #9CA3AF;
    font-weight: 600;
    text-transform: uppercase;
}

QLabel#KpiValue {
    font-size: 15px;
    font-weight: 700;
    color: #F9FAFB;
}

QLabel#KpiAlertValue {
    font-size: 15px;
    font-weight: 700;
    color: #F87171;
}

QLabel#AdminBadgeOk {
    background-color: #143325;
    color: #4ADE80;
    border: 1px solid #226B48;
    border-radius: 12px;
    padding: 4px 12px;
    font-weight: 600;
    font-size: 12px;
}

QLabel#AdminBadgeWarn {
    background-color: #3B2810;
    color: #FBBF24;
    border: 1px solid #8A5A12;
    border-radius: 12px;
    padding: 4px 12px;
    font-weight: 600;
    font-size: 12px;
}

QLabel#BannerText {
    color: #E5E7EB;
    font-size: 12px;
}

QPushButton {
    background-color: #2A2E39;
    color: #F3F4F6;
    border: 1px solid #3D4352;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #343947;
    border-color: #525A6E;
}

QPushButton:pressed {
    background-color: #232731;
}

QPushButton:disabled {
    background-color: #1E2129;
    color: #6B7280;
    border-color: #2A2E39;
}

QPushButton#PrimaryButton {
    background-color: #0078D4;
    color: #FFFFFF;
    border: 1px solid #1A88DF;
    font-weight: 600;
    padding: 7px 18px;
}

QPushButton#PrimaryButton:hover {
    background-color: #1484DA;
}

QPushButton#PrimaryButton:pressed {
    background-color: #0066B5;
}

QPushButton#PrimaryButton:disabled {
    background-color: #1E3A54;
    color: #93B8D8;
    border-color: #254868;
}

QPushButton#DangerButton {
    background-color: #7F1D1D;
    color: #FEE2E2;
    border: 1px solid #991B1B;
    font-weight: 600;
}

QPushButton#DangerButton:hover {
    background-color: #991B1B;
}

QPushButton#DangerButton:disabled {
    background-color: #261C1E;
    color: #6B7280;
    border-color: #362528;
}

QPushButton#WarnActionButton {
    background-color: #D97706;
    color: #FFFFFF;
    border: 1px solid #F59E0B;
    font-weight: 600;
}

QPushButton#WarnActionButton:hover {
    background-color: #E08612;
}

QLineEdit, QDateEdit, QComboBox {
    background-color: #14161B;
    color: #F3F4F6;
    border: 1px solid #353B49;
    border-radius: 6px;
    padding: 5px 10px;
    min-height: 22px;
}

QLineEdit:focus, QDateEdit:focus, QComboBox:focus {
    border: 1px solid #4CC2FF;
}

QComboBox QAbstractItemView {
    background-color: #20232B;
    color: #F3F4F6;
    selection-background-color: #0078D4;
    border: 1px solid #3D4352;
}

QCheckBox {
    spacing: 8px;
    color: #E5E7EB;
}

QProgressBar {
    background-color: #14161B;
    border: 1px solid #2E3340;
    border-radius: 5px;
    height: 10px;
    text-align: center;
}

QProgressBar::chunk {
    background-color: #4CC2FF;
    border-radius: 4px;
}

QTabWidget::pane {
    border: 1px solid #2E3340;
    background-color: #20232B;
    border-radius: 8px;
    top: -1px;
}

QTabBar::tab {
    background-color: #181A20;
    color: #9CA3AF;
    border: 1px solid transparent;
    padding: 8px 16px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 500;
}

QTabBar::tab:hover {
    background-color: #232731;
    color: #F3F4F6;
}

QTabBar::tab:selected {
    background-color: #20232B;
    color: #4CC2FF;
    border: 1px solid #2E3340;
    border-bottom-color: #20232B;
    font-weight: 600;
}

QTableView {
    background-color: #16181E;
    alternate-background-color: #1C1F27;
    color: #F3F4F6;
    gridline-color: #272C38;
    border: 1px solid #2E3340;
    border-radius: 6px;
    selection-background-color: #005A9E;
    selection-color: #FFFFFF;
}

QHeaderView::section {
    background-color: #252934;
    color: #D1D5DB;
    padding: 6px 10px;
    border: none;
    border-right: 1px solid #323746;
    border-bottom: 1px solid #323746;
    font-weight: 600;
}

QStatusBar {
    background-color: #14161B;
    color: #9CA3AF;
    border-top: 1px solid #2E3340;
}
"""

LIGHT_THEME_QSS = """
QMainWindow, QWidget {
    background-color: #F3F5F9;
    color: #111827;
    font-family: "Segoe UI", "Segoe UI Variable", Arial, sans-serif;
    font-size: 13px;
}

QFrame#HeaderCard, QFrame#ControlCard, QFrame#KpiCard {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
}

QFrame#DisclaimerBanner {
    background-color: #EFF6FF;
    border: 1px solid #93C5FD;
    border-radius: 8px;
}

QFrame#AdminBanner {
    background-color: #FFFBEB;
    border: 1px solid #F59E0B;
    border-radius: 8px;
}

QLabel#AppTitle {
    font-size: 20px;
    font-weight: 700;
    color: #0F172A;
}

QLabel#AppSubtitle {
    font-size: 12px;
    color: #475569;
}

QLabel#SectionTitle {
    font-size: 13px;
    font-weight: 600;
    color: #1E293B;
    padding: 2px 0px;
}

QLabel#KpiLabel {
    font-size: 11px;
    color: #64748B;
    font-weight: 600;
    text-transform: uppercase;
}

QLabel#KpiValue {
    font-size: 15px;
    font-weight: 700;
    color: #0F172A;
}

QLabel#KpiAlertValue {
    font-size: 15px;
    font-weight: 700;
    color: #DC2626;
}

QLabel#AdminBadgeOk {
    background-color: #DCFCE7;
    color: #166534;
    border: 1px solid #86EFAC;
    border-radius: 12px;
    padding: 4px 12px;
    font-weight: 600;
    font-size: 12px;
}

QLabel#AdminBadgeWarn {
    background-color: #FEF3C7;
    color: #92400E;
    border: 1px solid #FCD34D;
    border-radius: 12px;
    padding: 4px 12px;
    font-weight: 600;
    font-size: 12px;
}

QLabel#BannerText {
    color: #1E293B;
    font-size: 12px;
}

QPushButton {
    background-color: #FFFFFF;
    color: #1E293B;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #F8FAFC;
    border-color: #94A3B8;
}

QPushButton:pressed {
    background-color: #E2E8F0;
}

QPushButton:disabled {
    background-color: #F1F5F9;
    color: #94A3B8;
    border-color: #E2E8F0;
}

QPushButton#PrimaryButton {
    background-color: #0078D4;
    color: #FFFFFF;
    border: 1px solid #006CBE;
    font-weight: 600;
    padding: 7px 18px;
}

QPushButton#PrimaryButton:hover {
    background-color: #006CBE;
}

QPushButton#PrimaryButton:pressed {
    background-color: #005A9E;
}

QPushButton#PrimaryButton:disabled {
    background-color: #93C5FD;
    color: #EFF6FF;
    border-color: #93C5FD;
}

QPushButton#DangerButton {
    background-color: #DC2626;
    color: #FFFFFF;
    border: 1px solid #B91C1C;
    font-weight: 600;
}

QPushButton#DangerButton:hover {
    background-color: #B91C1C;
}

QPushButton#DangerButton:disabled {
    background-color: #FEE2E2;
    color: #FCA5A5;
    border-color: #FECACA;
}

QPushButton#WarnActionButton {
    background-color: #D97706;
    color: #FFFFFF;
    border: 1px solid #B45309;
    font-weight: 600;
}

QPushButton#WarnActionButton:hover {
    background-color: #B45309;
}

QLineEdit, QDateEdit, QComboBox {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 5px 10px;
    min-height: 22px;
}

QLineEdit:focus, QDateEdit:focus, QComboBox:focus {
    border: 1px solid #0078D4;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #0F172A;
    selection-background-color: #0078D4;
    selection-color: #FFFFFF;
    border: 1px solid #CBD5E1;
}

QCheckBox {
    spacing: 8px;
    color: #1E293B;
}

QProgressBar {
    background-color: #E2E8F0;
    border: 1px solid #CBD5E1;
    border-radius: 5px;
    height: 10px;
    text-align: center;
}

QProgressBar::chunk {
    background-color: #0078D4;
    border-radius: 4px;
}

QTabWidget::pane {
    border: 1px solid #CBD5E1;
    background-color: #FFFFFF;
    border-radius: 8px;
    top: -1px;
}

QTabBar::tab {
    background-color: #E2E8F0;
    color: #475569;
    border: 1px solid transparent;
    padding: 8px 16px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 500;
}

QTabBar::tab:hover {
    background-color: #F1F5F9;
    color: #0F172A;
}

QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #0078D4;
    border: 1px solid #CBD5E1;
    border-bottom-color: #FFFFFF;
    font-weight: 600;
}

QTableView {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    color: #0F172A;
    gridline-color: #E2E8F0;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    selection-background-color: #0078D4;
    selection-color: #FFFFFF;
}

QHeaderView::section {
    background-color: #F1F5F9;
    color: #334155;
    padding: 6px 10px;
    border: none;
    border-right: 1px solid #E2E8F0;
    border-bottom: 1px solid #CBD5E1;
    font-weight: 600;
}

QStatusBar {
    background-color: #E2E8F0;
    color: #334155;
    border-top: 1px solid #CBD5E1;
}
"""
