# src.interface.transactions
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QScrollArea, QFrame, QLabel, QListView,
    QTabWidget, QTabBar, QStyledItemDelegate, QStyle
)
from PySide6.QtCore import QAbstractListModel, Qt, QModelIndex
from PySide6.QtGui import QPainter, QColor
from src.interface.styles import dark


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

    def apply_filter(self, account_name):
        self.beginResetModel()
        self.filter_account = account_name
        if account_name != "All":
            self._rows = [r for r in self._master if r["account"] == account_name]
        else:
            self._rows = self._master
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return len(self._rows)

    def data(self, index, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and index.isValid():
            row = self._rows[index.row()]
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
        # Draw the normal row (date, counterparty, amount) as Qt would
        super().paint(painter, option, index)

        model = index.model()
        row = model._rows[index.row()]
        txn = row["txn"]
        label = "Total" if getattr(model, "filter_account", "All") == "All" else "Balance"
        if label == "Total":
            value = model._totals.get(txn.get("uuid"), 0)
        else:
            value = model._balances.get(txn.get("uuid"), 0)
        text = f"[{label}: ${value:,.2f}]"

        # Paint the items list
        painter.save()
        rect = option.rect
        painter.setPen(QColor("white"))
        painter.drawText(rect.adjusted(0, 0, -12, 0),
                         Qt.AlignRight | Qt.AlignVCenter, text)
        painter.restore()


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
        self.view.setItemDelegate(TransactionDelegate(self.view))
        self.view.setStyleSheet("""
            QListView { background-color: transparent; border: none; }
            QListView::item {
                color: white; font-size: 14px;
                padding: 8px;
                border-bottom: 1px solid #3a3a40;
            }
            QListView::item:selected { background-color: #3a3a3f; }
        """)
        layout.addWidget(self.view)

        # Adds All Accounts Tab
        self.tabs.addTab("All Accounts")
        self.rebuild_tabs()
        self.tabs.currentChanged.connect(self.on_tab_changed)

        layout.addStretch()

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