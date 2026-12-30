# src.interface.transactions
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QScrollArea, QFrame, QLabel, QListView,
    QTabWidget, QTabBar, QStyledItemDelegate, QStyle, QHBoxLayout
)
from PySide6.QtCore import QAbstractListModel, Qt, QModelIndex, QSize
from PySide6.QtGui import QPainter, QColor
from datetime import datetime
from src.interface.styles import dark
from src.interface.components.quick_entry import toggle_quick_entry_panel


class TransactionsModel(QAbstractListModel):
    """Flat list of all ledger transactions across accounts."""

    def __init__(self, globs_obj, parent=None):
        super().__init__(parent)
        self.globs = globs_obj
        self._rows = []          # list of (account, transaction) dicts
        self.reload()

    def reload(self):
        self._master = [
            {"account": account, "txn": txn}
            for account, data in self.globs.ledger.items()
            for txn in data.get("transactions", [])
        ]
        self._master.sort(key=lambda r: r["txn"].get("date", ""))
        # Running balance per account, oldest -> newest
        self._balances = {}
        self._totals = {}
        for account in {r["account"] for r in self._master}:
            bal = self.globs.ledger.get(account, {}).get("starting_balance", 0)
            for r in (x for x in self._master if x["account"] == account):
                bal += r["txn"].get("amount", 0)
                self._balances[r["txn"].get("uuid")] = bal
        net = sum(data.get("starting_balance", 0)
                  for data in self.globs.ledger.values())
        for r in self._master:
            net += r["txn"].get("amount", 0)
            self._totals[r["txn"].get("uuid")] = net

        self._master.reverse()
        self.apply_filter(getattr(self, "filter_account", "All"))

    def _group(self, rows):
        """Build header + txn rows, newest month first. rows must be newest-first."""
        out = []
        current_month = None
        for r in rows:
            month_key = r["txn"].get("date", "")[:7]
            if month_key != current_month:
                current_month = month_key
                out.append({"type": "header", "month": month_key})
            out.append({"type": "txn", **r})
        return out

    def apply_filter(self, account_name):
        self.beginResetModel()
        self.filter_account = account_name
        if account_name != "All":
            filtered = [r for r in self._master if r["account"] == account_name]
        else:
            filtered = self._master
        self._rows = self._group(filtered)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return len(self._rows)

    def data(self, index, role=Qt.DisplayRole):
        if index.isValid():
            row = self._rows[index.row()]
            if role == Qt.SizeHintRole and row.get("type") == "header":
                return QSize(0, 40)
            if role == Qt.DisplayRole:
                if row["type"] == "header":
                    return row["month"]
                txn = row["txn"]
                date = txn.get("date", "?")
                party = txn.get("counterparty", "?")
                if len(party) > 30:
                    party = party[:29] + "…"
                return f'{date:<12}{party:<30}${abs(txn.get("amount", 0)):,.2f}'
        return None


class TransactionDelegate(QStyledItemDelegate):
    """Draws the Total/Balance value flush right on each row."""

    def paint(self, painter, option, index):
        return  # index widgets handle all rendering now

    def sizeHint(self, option, index):
        row = index.model()._rows[index.row()]
        if row.get("type") == "header":
            return QSize(200, 40)
        return QSize(200, 56)


class TransactionsPage(QWidget):
    """Full-width transactions page showing ledger history."""

    def __init__(self, globs_obj, parent=None):
        super().__init__(parent)
        self.globs = globs_obj

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("Transactions")
        title.setStyleSheet("color: white; font-size: 24px; font-weight: bold;")
        layout.addWidget(title)

        # Account Tabs
        self.tabs = QTabBar()
        self.tabs.setStyleSheet(dark.tabs)
        layout.addWidget(self.tabs)

        self.model = TransactionsModel(self.globs)
        self.view = QListView()
        self.view.setModel(self.model)
        self.view.verticalScrollBar().valueChanged.connect(self._apply_index_widgets)
        self.model.modelReset.connect(self._apply_index_widgets)
        self.view.setItemDelegate(TransactionDelegate(self.view))
        self.view.setStyleSheet(f"""
            QListView {{ background-color: transparent; border: none; }}
            QListView::item:selected {{ background-color: #3a3a3f; }}
            {dark.scrollbar}
        """)
        layout.addWidget(self.view)

        # Adds All Accounts Tab
        self.tabs.addTab("All Accounts")
        self.rebuild_tabs()
        self._apply_index_widgets()
        self.tabs.currentChanged.connect(self.on_tab_changed)

    def _apply_index_widgets(self):
        self.view.setItemDelegate(TransactionDelegate(self.view))
        for i, row in enumerate(self.model._rows):
            idx = self.model.index(i)
            if self.view.indexWidget(idx) is not None:
                continue
            if row.get("type") == "header":
                label = QLabel(datetime.strptime(row["month"], "%Y-%m").strftime("%B %Y"))
                label.setAlignment(Qt.AlignCenter)
                label.setStyleSheet("color: #888; font-size: 13px; font-weight: 700; letter-spacing: 1px;")
                self.view.setIndexWidget(idx, label)
            else:
                self.view.setIndexWidget(idx, TransactionRow(row, self.model))

    def rebuild_tabs(self):
        # Rebuild per-account tabs
        while self.tabs.count() > 1:
            self.tabs.removeTab(self.tabs.count() - 1)
        for account in self.globs.ledger.keys():
            self.tabs.addTab(account)

    def on_tab_changed(self, index):
        name = self.tabs.tabText(index)
        self.model.apply_filter("All" if index == 0 else name)

    def refresh(self):
        self.model.reload()


class TransactionRow(QWidget):
    """One ledger row: company + amount on top, category + date underneath."""

    def __init__(self, row, model, parent=None):
        super().__init__(parent)
        txn = row["txn"]
        self._hovered = False
        self.setAttribute(Qt.WA_Hover, True)
        self.setStyleSheet("background: transparent;")

        # Show each row is clickable
        self.txn = txn
        self.account = row["account"]
        self.model = model
        self.setCursor(Qt.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(12)

        self.txn = txn
        self.account = row["account"]
        self.model = model
        self.setCursor(Qt.PointingHandCursor)

        # Left column: company / category · date
        left = QVBoxLayout()
        left.setSpacing(2)

        company = QLabel(txn.get("counterparty", "?"))
        company.setStyleSheet("color: white; font-size: 14px; font-weight: 700;")
        company.setToolTip(company.text())  # tooltip only if elided — see note
        left.addWidget(company)

        # Handle splits
        cat_text = ""
        splits = txn.get("split") or []
        if splits:
            labels = []
            for s in splits:
                label = " · ".join(p for p in (s.get("category", ""), s.get("subcategory", "")) if p)
                if label and label not in labels:
                    labels.append(label)
            cat_text = ", ".join(labels)
        else:
            category = txn.get("category", "")
            subcategory = txn.get("subcategory", "")
            cat_text = " · ".join(p for p in (category, subcategory) if p)
        date = txn.get("date", "?")

        sub_line = QLabel("  •  ".join(p for p in (cat_text, date) if p))
        sub_line.setStyleSheet("color: #8a8a92; font-size: 12px;")
        left.addWidget(sub_line)

        layout.addLayout(left, 1)

        # Right column: amount / total
        right = QVBoxLayout()
        right.setSpacing(2)

        amount = txn.get("amount", 0)
        amount_label = QLabel(f"${amount:,.2f}" if amount < 0 else f"+${amount:,.2f}")
        color = "#ff6b6b" if amount < 0 else "#2ecc71"
        amount_label.setStyleSheet(
            f"color: {color}; font-size: 16px; font-weight: 700;")
        amount_label.setAlignment(Qt.AlignRight)
        right.addWidget(amount_label)

        label = "Total" if getattr(model, "filter_account", "All") == "All" else "Balance"
        value = (model._totals if label == "Total" else model._balances).get(
            txn.get("uuid"), 0)
        total_label = QLabel(f"{label}: ${value:,.2f}")
        total_label.setStyleSheet("color: #6a6a72; font-size: 11px;")
        total_label.setAlignment(Qt.AlignRight)
        right.addWidget(total_label)

        layout.addLayout(right)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            toggle_quick_entry_panel(
                self.model.globs,
                editing=(self.account, self.txn.get("uuid")))

    def enterEvent(self, event):
        self._hovered = True
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self.update()

    def paintEvent(self, event):
        if self._hovered:
            p = QPainter(self)
            p.fillRect(self.rect(), QColor("#3d3d44"))
            p.end()
