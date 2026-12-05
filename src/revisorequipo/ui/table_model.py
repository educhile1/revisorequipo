"""Modelos de tabla y filtro multicriterio para hallazgos de triaje."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt


class FindingsTableModel(QAbstractTableModel):
    """Modelo tabular generico de solo lectura con soporte para copiar filas."""

    def __init__(self, headers: list[str], rows: list[list[Any]] | None = None, parent=None) -> None:
        super().__init__(parent)
        self._headers = headers
        self._rows: list[list[Any]] = rows or []

    def set_rows(self, rows: list[list[Any]]) -> None:
        self.beginResetModel()
        self._rows = rows
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._headers)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        row = self._rows[index.row()]
        val = row[index.column()]
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return str(val)
        if role == Qt.ItemDataRole.UserRole:
            return val
        return None

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            if 0 <= section < len(self._headers):
                return self._headers[section]
        return None

    def format_row_for_clipboard(self, row_idx: int) -> str:
        if row_idx < 0 or row_idx >= len(self._rows):
            return ""
        row = self._rows[row_idx]
        parts = [f"{h}: {v}" for h, v in zip(self._headers, row)]
        return " | ".join(parts)


class MultiColumnFilterProxyModel(QSortFilterProxyModel):
    """Proxy que filtra por texto en todas las columnas y por predicado exacto opcional."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._search_text = ""
        self._exact_column: int | None = None
        self._exact_value: str | None = None
        self.setSortCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

    def _refresh_filter(self) -> None:
        if hasattr(self, "beginFilterChange") and hasattr(self, "endFilterChange"):
            self.beginFilterChange()
            self.endFilterChange(QSortFilterProxyModel.Direction.Rows)
        elif hasattr(self, "invalidateRowsFilter"):
            self.invalidateRowsFilter()
        else:
            self.invalidateFilter()

    def set_search_text(self, text: str) -> None:
        self._search_text = text.strip().lower()
        self._refresh_filter()

    def set_exact_filter(self, column: int | None, value: str | None) -> None:
        self._exact_column = column
        self._exact_value = value
        self._refresh_filter()

    def filterAcceptsRow(self, source_row: int, source_parent: QModelIndex) -> bool:
        model = self.sourceModel()
        if model is None:
            return True

        if self._exact_column is not None and self._exact_value is not None:
            idx = model.index(source_row, self._exact_column, source_parent)
            cell = str(model.data(idx, Qt.ItemDataRole.DisplayRole) or "")
            if cell != self._exact_value:
                return False

        if self._search_text:
            cols = model.columnCount(source_parent)
            matched = False
            for col in range(cols):
                idx = model.index(source_row, col, source_parent)
                cell = str(model.data(idx, Qt.ItemDataRole.DisplayRole) or "").lower()
                if self._search_text in cell:
                    matched = True
                    break
            if not matched:
                return False

        return True
