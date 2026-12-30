# src.interface.components.quick_entry
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QLineEdit, QDateEdit,
    QDateEdit, QCompleter, QStackedLayout,
    QMessageBox, QScrollArea, QSizePolicy
)
from PySide6.QtCore import (
    Qt, QDate, QRect, Property, Signal,
    QPropertyAnimation, QEasingCurve, QObject, QEvent,
    QPoint, QTimer
)
from PySide6.QtGui import QColor, QPainter, QPen, QCursor
from src.interface.styles import dark
from src.utils.save import save_counterparties, save_ledger
from uuid import uuid4
import logging


def create_quick_entry_panel(globs):
    """Creates the Quick Entry panel (ledger-only, no file)."""
    panel = QWidget(globs.window)
    panel.setFixedWidth(560)
    panel.setMinimumHeight(620)
    panel.setMaximumHeight(900)
    panel.setStyleSheet("""
        background-color: rgb(43, 43, 43);
        border-radius: 10px;
    """)
    panel.hide()
    globs.quick_refresh_submit_enabled = lambda: None

    layout = QVBoxLayout(panel)
    layout.setContentsMargins(20, 20, 20, 20)
    layout.setSpacing(12)

    # === HEADER ===
    header_layout = QHBoxLayout()
    title = QLabel("Quick Entry")
    title.setStyleSheet("font-size: 20px; font-weight: bold; color: white;")
    header_layout.addStretch()
    header_layout.addWidget(title)
    header_layout.addStretch()

    close_header_btn = QPushButton("×")
    close_header_btn.setFixedSize(30, 30)
    close_header_btn.setStyleSheet(
        "background-color: transparent; color: white; border: none; font-size: 18px;")
    close_header_btn.setCursor(QCursor(Qt.PointingHandCursor))
    close_header_btn.clicked.connect(lambda: toggle_quick_entry_panel(globs))
    header_layout.addWidget(close_header_btn)
    layout.addLayout(header_layout)

    def _recenter():
        parent_w = globs.window.width()
        parent_h = globs.window.height()
        panel.move((parent_w - panel.width()) // 2,
                   (parent_h - panel.height()) // 2)

    def _resize_panel():
        panel.adjustSize()
        _recenter()

    # === FORM ===
    form_container = QWidget()
    form_container.setStyleSheet("background: transparent;")
    form_layout = QVBoxLayout(form_container)
    form_layout.setContentsMargins(0, 5, 0, 0)
    form_layout.setSpacing(12)

    globs.quick_type_toggle = _QuickTypeToggle()
    globs.quick_type_toggle.setFixedHeight(34)
    globs.quick_type_toggle.setMaximumWidth(16777215)
    toggle_row = QHBoxLayout()
    toggle_row.addWidget(globs.quick_type_toggle)
    form_layout.addLayout(toggle_row)

    # Add Amount to Form
    amount_edit = QLineEdit()
    amount_edit.setPlaceholderText("0.00")
    amount_edit.setFixedHeight(36)
    amount_edit.setStyleSheet(dark.transaction_input + """
        QLineEdit { padding-left: 28px; }
    """)
    dollar = QLabel("$", amount_edit)
    dollar.setGeometry(8, 0, 14, 36)
    dollar.setStyleSheet(
        "color: #888888; font-size: 14px; border: none; background: transparent;")
    form_layout.addWidget(amount_edit)
    amount_edit.textEdited.connect(lambda _t: format_amount_live(amount_edit))
    amount_edit.editingFinished.connect(lambda: format_amount_final(amount_edit))
    amount_edit.textChanged.connect(
        lambda _t: getattr(globs, "quick_refresh_submit_enabled", lambda: None)())
    globs.quick_amount_edit = amount_edit

    # Date (left) + Counterparty (right) share one row
    date_row = QHBoxLayout()
    date_row.setSpacing(10)

    date_edit = QDateEdit()
    date_edit.setCalendarPopup(True)
    date_edit.setDisplayFormat("MM-dd-yy")
    date_edit.setDate(QDate.currentDate())
    date_edit.setButtonSymbols(QDateEdit.NoButtons)
    date_edit.setFixedHeight(36)
    date_edit.setFixedWidth(140)
    date_edit.setStyleSheet(dark.date_editor)

    cal_icon = QLabel("📅", date_edit)
    cal_icon.setGeometry(date_edit.width() - 32, 6, 24, 24)
    cal_icon.setStyleSheet("background: transparent; border: none; font-size: 13px;")
    cal_icon.setCursor(Qt.PointingHandCursor)
    cal_icon.mousePressEvent = lambda e, ed=date_edit: ed.mousePressEvent(e)

    date_row.addWidget(date_edit)

    counterparty_edit = QLineEdit()
    counterparty_edit.setPlaceholderText("Where did you spend this money?")
    counterparty_edit.setFixedHeight(36)
    counterparty_edit.setStyleSheet(dark.transaction_input)
    completer = QCompleter(list(globs.counterparties))
    completer.setCaseSensitivity(Qt.CaseInsensitive)
    completer.setCompletionMode(QCompleter.PopupCompletion)
    counterparty_edit.setCompleter(completer)
    counterparty_edit.textChanged.connect(
        lambda _t: getattr(globs, "quick_refresh_submit_enabled", lambda: None)())
    globs.quick_counterparty_completer = completer

    counterparty_stack = QStackedLayout()
    counterparty_stack.addWidget(counterparty_edit)

    btn_row = QWidget()
    btn_row.setStyleSheet("background: transparent;")
    btn_layout = QHBoxLayout(btn_row)
    btn_layout.setContentsMargins(0, 0, 0, 0)
    btn_layout.setSpacing(6)

    counterparty_button = QPushButton("")
    counterparty_button.setCursor(Qt.PointingHandCursor)
    counterparty_button.setFixedHeight(36)
    counterparty_button.setStyleSheet("""
        QPushButton {
            background-color: #2d4a3e; color: #dddddd;
            border: 1px solid #2ecc71; border-radius: 14px;
            padding: 4px 14px; font-size: 13px; text-align: left;
        }
        QPushButton:hover { background-color: #35604f; }
    """)
    btn_layout.addWidget(counterparty_button, stretch=1)

    trash_button = QPushButton("🗑")
    trash_button.setCursor(Qt.PointingHandCursor)
    trash_button.setFixedSize(28, 28)
    trash_button.setFocusPolicy(Qt.NoFocus)
    trash_button.setStyleSheet("""
        QPushButton {
            background-color: #3a3a3f; color: #e74c3c;
            border: 1px solid #505055; border-radius: 14px;
            font-size: 12px;
        }
        QPushButton:hover { color: white; background-color: #c0392b; border-color: #c0392b; }
    """)
    btn_layout.addWidget(trash_button)

    counterparty_stack.addWidget(btn_row)
    counterparty_stack.setCurrentIndex(0)

    counterparty_holder = QWidget()
    counterparty_holder.setFixedHeight(36)
    counterparty_holder.setLayout(counterparty_stack)
    date_row.addWidget(counterparty_holder, stretch=1)

    def _solidify():
        name = counterparty_edit.text().strip()
        if not name:
            return
        counterparty_button.setText(name.replace("&", "&&"))
        counterparty_stack.setCurrentIndex(1)

    counterparty_filter = _CounterpartyFilter(
        _solidify, is_popup_open=lambda: completer.popup().isVisible())
    counterparty_edit.installEventFilter(counterparty_filter)
    globs.quick_counterparty_filter = counterparty_filter

    def _reopen():
        counterparty_stack.setCurrentIndex(0)
        counterparty_edit.setFocus()
        counterparty_edit.selectAll()

    counterparty_button.clicked.connect(_reopen)

    def _delete():
        name = counterparty_button.text().replace("&&", "&")
        if not name:
            return
        confirm = QMessageBox.question(
            panel, "Remove Counterparty",
            f'Remove "{name}" from your saved counterparties?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if confirm != QMessageBox.StandardButton.Yes:
            return
        globs.counterparties.pop(name, None)
        save_counterparties(globs)
        counterparty_edit.clear()
        counterparty_button.setText("")
        counterparty_stack.setCurrentIndex(0)
        globs.quick_refresh_submit_enabled()

    trash_button.clicked.connect(_delete)

    form_layout.addLayout(date_row)

    # Account row
    account_row = QHBoxLayout()
    account_row.setSpacing(10)

    account_button = QPushButton("Select Account")
    account_button.setCursor(Qt.PointingHandCursor)
    account_button.setFixedHeight(36)
    account_button.setStyleSheet("""
        QPushButton {
            background-color: #2b2b2b; color: #888888;
            border: 1px solid #505055; border-radius: 14px;
            padding: 4px 14px; font-size: 13px; text-align: center;
        }
        QPushButton:hover { border-color: #6a6a70; }
    """)
    account_row.addWidget(account_button, stretch=1)

    form_layout.addLayout(account_row)

    globs.quick_account_button = account_button

    def _open_account_picker():
        picker = _QuickAccountPicker(globs, _on_account_picked)
        pos = account_button.mapToGlobal(
            QPoint(0, account_button.height()))
        picker.move(pos)
        globs.quick_account_picker = picker
        picker.show()

    def _on_account_picked(name):
        globs.quick_account = name
        account_button.setText(name.replace("&", "&&"))
        account_button.setStyleSheet("""
            QPushButton {
                background-color: #2d4a3e; color: #dddddd;
                border: 1px solid #2ecc71; border-radius: 14px;
                padding: 4px 14px; font-size: 13px; text-align: center;
            }
            QPushButton:hover { background-color: #35604f; }
        """)
        globs.quick_refresh_submit_enabled()

    account_button.clicked.connect(_open_account_picker)

    # === BUDGET ITEMS ===
    budget_header = QLabel("Budget Items")
    budget_header.setStyleSheet(dark.field_label)
    form_layout.addWidget(budget_header)

    split_rows = []
    split_container_layout = QVBoxLayout()
    split_container_layout.setContentsMargins(0, 0, 0, 0)
    split_container_layout.setSpacing(8)
    form_layout.addLayout(split_container_layout)

    split_footer = QHBoxLayout()
    split_footer.setContentsMargins(0, 0, 0, 0)
    split_footer.setSpacing(10)

    add_split_btn = QPushButton("+ Add Split")
    add_split_btn.setCursor(Qt.PointingHandCursor)
    add_split_btn.setFocusPolicy(Qt.NoFocus)
    add_split_btn.setStyleSheet(dark.add_buddy_button)
    split_footer.addWidget(add_split_btn)

    split_footer.addStretch()

    remaining_label = QLabel("$0.00 Remaining")
    remaining_label.setStyleSheet(
        "color: #888888; font-size: 12px; border: none;")
    split_footer.addWidget(remaining_label)

    form_layout.addLayout(split_footer)

    globs.quick_split_rows = split_rows
    globs.quick_split_container_layout = split_container_layout
    globs.quick_add_split_btn = add_split_btn
    globs.quick_remaining_label = remaining_label
    globs.quick_max_splits = 10

    def _refresh_split_mode():
        split = len(split_rows) > 1
        for row in split_rows:
            row.set_split_mode(split)
        remaining_label.setVisible(split)
        _refresh_split_remaining()
        getattr(globs, "quick_refresh_submit_enabled", lambda: None)()

    def _refresh_split_remaining():
        amount_edit = globs.quick_amount_edit
        if amount_edit is None or not split_rows:
            return
        try:
            parent = float(amount_edit.text().replace(",", "") or 0)
        except ValueError:
            parent = 0.0
        split_sum = 0.0
        for row in split_rows:
            try:
                split_sum += float(row.amount_input.text().replace(",", "") or 0)
            except ValueError:
                pass
        remaining_label.setText(f"${parent - split_sum:,.2f} Remaining")
        globs.quick_refresh_submit_enabled()

    def _add_split_row():
        if len(split_rows) >= globs.quick_max_splits:
            return
        row = _QuickSplitRow(globs, _remove_split_row, _refresh_split_remaining)
        split_rows.append(row)
        split_container_layout.addWidget(row)
        add_split_btn.setVisible(len(split_rows) < globs.quick_max_splits)
        _refresh_split_mode()
        QTimer.singleShot(0, _resize_panel)

    def _remove_split_row(row):
        if len(split_rows) <= 1:
            return
        split_rows.remove(row)
        row.setParent(None)
        row.deleteLater()
        add_split_btn.setVisible(len(split_rows) < globs.quick_max_splits)
        _refresh_split_mode()
        QTimer.singleShot(0, _resize_panel)

    add_split_btn.clicked.connect(_add_split_row)
    globs.quick_refresh_split_remaining = _refresh_split_remaining
    globs.quick_refresh_split_mode = _refresh_split_mode
    _add_split_row()

    # === MORE OPTIONS ===
    advanced_toggle = QPushButton("More Options  ▸")
    advanced_toggle.setCursor(Qt.PointingHandCursor)
    advanced_toggle.setFocusPolicy(Qt.NoFocus)
    advanced_toggle.setStyleSheet("""
        QPushButton {
            background-color: transparent; color: #888;
            border: none; font-size: 12px; text-align: left;
            padding: 4px 0;
        }
        QPushButton:hover { color: #dddddd; }
    """)
    form_layout.addWidget(advanced_toggle)

    advanced_frame = QFrame()
    advanced_frame.setStyleSheet("background-color: transparent;")
    adv_layout = QVBoxLayout(advanced_frame)
    adv_layout.setContentsMargins(0, 5, 0, 0)
    adv_layout.setSpacing(12)

    def _labeled_row(label_text, first_edit, second_edit):
        row = QHBoxLayout()
        row.setSpacing(10)
        label = QLabel(label_text)
        label.setFixedWidth(120)
        label.setStyleSheet(dark.field_label)
        row.addWidget(label)
        row.addWidget(first_edit, stretch=1)
        row.addWidget(second_edit, stretch=1)
        return row

    # Description (full width, placeholder only)
    desc_edit = QLineEdit()
    desc_edit.setPlaceholderText("Description")
    desc_edit.setFixedHeight(36)
    desc_edit.setStyleSheet(dark.transaction_input)
    adv_layout.addWidget(desc_edit)

    # Card Number / Invoice Number
    card_edit = QLineEdit()
    card_edit.setFixedHeight(36)
    card_edit.setStyleSheet(dark.transaction_input)
    invoice_edit = QLineEdit()
    invoice_edit.setFixedHeight(36)
    invoice_edit.setStyleSheet(dark.transaction_input)
    card_edit.setPlaceholderText("Card Number")
    invoice_edit.setPlaceholderText("Invoice Number")
    rows = QHBoxLayout()
    rows.setSpacing(10)
    rows.addWidget(card_edit, stretch=1)
    rows.addWidget(invoice_edit, stretch=1)
    adv_layout.addLayout(rows)

    # Terms / Tax
    terms_edit = QLineEdit()
    terms_edit.setPlaceholderText("Terms (Net)")
    terms_edit.setFixedHeight(36)
    terms_edit.setStyleSheet(dark.transaction_input)
    tax_edit = QLineEdit()
    tax_edit.setFixedHeight(36)
    tax_edit.setStyleSheet(dark.transaction_input + """
        QLineEdit { padding-left: 28px; }
    """)
    tax_dollar = QLabel("$", tax_edit)
    tax_dollar.setGeometry(8, 0, 14, 36)
    tax_dollar.setStyleSheet(
        "color: #888888; font-size: 14px; border: none; background: transparent;")
    tax_edit.textEdited.connect(lambda _t: format_amount_live(tax_edit))
    tax_edit.editingFinished.connect(lambda: format_amount_final(tax_edit))
    tax_row = QHBoxLayout()
    tax_row.setSpacing(10)
    tax_row.addWidget(terms_edit, stretch=1)
    tax_label = QLabel("Tax")
    tax_label.setStyleSheet(dark.field_label)
    tax_row.addWidget(tax_label)
    tax_edit.setFixedWidth(180)
    tax_row.addWidget(tax_edit)
    adv_layout.addLayout(tax_row)

    globs.quick_expense_only_widgets = [
        card_edit, invoice_edit, terms_edit, tax_label, tax_edit
    ]

    advanced_frame.setVisible(False)
    form_layout.addWidget(advanced_frame)

    def _toggle_advanced():
        advanced_frame.setVisible(not advanced_frame.isVisible())
        advanced_toggle.setText("More Options  ▾" if advanced_frame.isVisible()
                                else "More Options  ▸")
        QTimer.singleShot(0, _resize_panel)

    advanced_toggle.clicked.connect(_toggle_advanced)

    globs.quick_title = title
    globs.quick_description_edit = desc_edit
    globs.quick_card_edit = card_edit
    globs.quick_invoice_edit = invoice_edit
    globs.quick_terms_edit = terms_edit
    globs.quick_tax_edit = tax_edit

    globs.quick_date_edit = date_edit
    globs.quick_counterparty_edit = counterparty_edit
    globs.quick_counterparty_button = counterparty_button
    globs.quick_counterparty_stack = counterparty_stack

    # Pushes form elements upward
    form_layout.addStretch()

    layout.addWidget(form_container, stretch=1)

    # === ACTION ROW (button bottom-right) ===
    action_row = QHBoxLayout()
    action_row.addStretch()

    submit_btn = QPushButton("Add Expense")
    submit_btn.setCursor(QCursor(Qt.PointingHandCursor))
    submit_btn.setStyleSheet(dark.transaction_save_button + """
        QPushButton:disabled { background-color: #3a3a3f; color: #777; }
    """)
    def _submit():
        if _commit_quick_entry(globs):
            toggle_quick_entry_panel(globs)

    submit_btn.clicked.connect(_submit)

    # Cancel button
    cancel_btn = QPushButton("Cancel")
    cancel_btn.clicked.connect(lambda: toggle_quick_entry_panel(globs))

    delete_btn = QPushButton("Delete")
    delete_btn.setCursor(QCursor(Qt.PointingHandCursor))
    delete_btn.setStyleSheet("""
        QPushButton {
            background-color: transparent; color: #e74c3c;
            border: none; font-size: 13px; padding: 4px 10px;
        }
        QPushButton:hover { color: white; background-color: #c0392b; border-radius: 6px; }
    """)
    delete_btn.hide()
    action_row.insertWidget(0, delete_btn)
    globs.quick_delete_btn = delete_btn

    def _delete_ledger_entry():
        editing = getattr(globs, "quick_editing", None)
        if not editing:
            return
        acct, txn_uuid = editing
        confirm = QMessageBox.question(
            panel, "Delete Transaction",
            "Delete this transaction? This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if confirm != QMessageBox.StandardButton.Yes:
            return
        txns = globs.ledger.get(acct, {}).get("transactions", [])
        for i, existing in enumerate(txns):
            if existing.get("uuid") == txn_uuid:
                txns.pop(i)
                break
        save_ledger(globs)
        logging.debug(f"Quick Entry deleted {txn_uuid} from {acct}")
        if hasattr(globs, "transactions_page") and globs.transactions_page:
            globs.transactions_page.refresh()
        toggle_quick_entry_panel(globs)

    delete_btn.clicked.connect(_delete_ledger_entry)

    action_row.addWidget(submit_btn)

    def _refresh_submit_label(expense=None):
        if expense is None:
            expense = globs.quick_type_toggle.is_expense()
        editing = getattr(globs, "quick_editing", None) is not None
        if editing:
            submit_btn.setText("Edit Expense" if expense else "Edit Income")
        else:
            submit_btn.setText("Add Expense" if expense else "Add Income")
        globs.quick_counterparty_edit.setPlaceholderText(
            "Where did you spend this money?" if expense
            else "Where did this money come from?")

    def _refresh_income_fields(expense=None):
        if expense is None:
            expense = globs.quick_type_toggle.is_expense()
        for w in globs.quick_expense_only_widgets:
            w.setVisible(expense)

    globs.quick_refresh_income_fields = _refresh_income_fields

    globs.quick_type_toggle.toggled.connect(_refresh_submit_label)
    globs.quick_type_toggle.toggled.connect(_refresh_income_fields)
    _refresh_submit_label()
    _refresh_income_fields()
    layout.addLayout(action_row)

    def _refresh_submit_enabled():
        try:
            amount_value = float(amount_edit.text().replace(",", "") or 0)
        except ValueError:
            amount_value = 0.0
        amount_ok = amount_value != 0
        cp_ok = bool(globs.quick_counterparty_edit.text().strip()
                     or globs.quick_counterparty_button.text().strip())
        acct_ok = bool(getattr(globs, "quick_account", ""))
        budget_ok = any(r.category for r in split_rows)

        splits_ok = True
        if len(split_rows) > 1:
            split_sum = 0.0
            for r in split_rows:
                if not r.category or not r.amount_input.text().strip():
                    splits_ok = False
                    break
                try:
                    split_sum += float(r.amount_input.text().replace(",", "") or 0)
                except ValueError:
                    splits_ok = False
                    break
            if splits_ok and abs(amount_value - split_sum) > 0.005:
                splits_ok = False

        submit_btn.setEnabled(amount_ok and cp_ok and acct_ok and budget_ok and splits_ok)

    globs.quick_refresh_submit_enabled = _refresh_submit_enabled
    globs.quick_entry_panel = panel
    globs.quick_entry_form_layout = form_layout
    globs.quick_entry_submit_btn = submit_btn

    panel.adjustSize()
    _recenter()
    _refresh_submit_enabled()

    def _reset_form():
        globs.quick_amount_edit.clear()
        globs.quick_counterparty_edit.clear()
        globs.quick_counterparty_stack.setCurrentIndex(0)
        globs.quick_counterparty_button.setText("")
        globs.quick_account = ""
        globs.quick_account_button.setText("Select Account")
        globs.quick_account_button.setStyleSheet("""
            QPushButton {
                background-color: #2b2b2b; color: #888888;
                border: 1px solid #505055; border-radius: 14px;
                padding: 4px 14px; font-size: 13px; text-align: center;
            }
            QPushButton:hover { border-color: #6a6a70; }
        """)

        for row in split_rows[1:]:
            row.setParent(None)
            row.deleteLater()
        row0 = split_rows[0] if split_rows else None
        if row0 is not None:
            split_rows[:] = [row0]
            row0.category = ""
            row0.subcategory = ""
            row0.category_button.setText("Select Budget")
            row0.category_button.setStyleSheet("""
                QPushButton {
                    background-color: #2b2b2b; color: #888888;
                    border: 1px solid #505055; border-radius: 14px;
                    padding: 4px 14px; font-size: 13px; text-align: center;
                }
                QPushButton:hover { border-color: #6a6a70; }
            """)
            row0.amount_input.clear()
        globs.quick_add_split_btn.show()
        globs.quick_refresh_split_remaining()
        globs.quick_date_edit.setDate(QDate.currentDate())
        globs.quick_type_toggle.set_expense(True, animate=False)
        globs.quick_refresh_income_fields(True)
        globs.quick_description_edit.clear()
        globs.quick_card_edit.clear()
        globs.quick_invoice_edit.clear()
        globs.quick_terms_edit.clear()
        globs.quick_tax_edit.clear()
        globs.quick_refresh_submit_enabled()
        QTimer.singleShot(0, _resize_panel)

    globs.quick_reset_form = _reset_form

    return panel


def toggle_quick_entry_panel(globs, editing=None):
    """Shows or hides the quick entry panel, centered on the window."""
    if globs.quick_entry_panel.isVisible():
        globs.quick_entry_panel.hide()
        globs.dim_overlay.hide()
        globs.quick_reset_form()
    else:
        globs.quick_editing = editing
        logging.debug(f"Quick Entry opened, editing={editing}")
        # Close any active panels first
        for attr in ("settings_panel", "changelog_panel", "about_panel",
                     "report_panel", "docs_panel"):
            p = getattr(globs, attr, None)
            if p is not None and p.isVisible():
                p.hide()

        tb_h = globs.title_bar.height()
        globs.dim_overlay.resize(globs.window.width(), globs.window.height() - tb_h)
        globs.dim_overlay.move(0, tb_h)
        globs.dim_overlay.show()
        globs.dim_overlay.raise_()

        parent_w = globs.window.width()
        parent_h = globs.window.height()
        panel_w = globs.quick_entry_panel.width()
        panel_h = globs.quick_entry_panel.height()

        globs.quick_entry_panel.move((parent_w - panel_w) // 2,
                                     (parent_h - panel_h) // 2)
        globs.quick_entry_panel.show()
        globs.quick_entry_panel.raise_()

        if editing is not None:
            acct, txn_uuid = editing
            txn = None
            for t in globs.ledger.get(acct, {}).get("transactions", []):
                if t.get("uuid") == txn_uuid:
                    txn = t
                    break
            if txn is not None:
                globs.quick_title.setText("Edit Transaction")
                globs.quick_delete_btn.show()
                # Populate
                globs.quick_amount_edit.setText(f"{abs(txn.get('amount', 0)):,.2f}")
                is_expense = txn.get("amount", 0) < 0
                globs.quick_type_toggle.set_expense(is_expense, animate=False)
                globs.quick_refresh_income_fields(is_expense)
                y, m, d = (txn.get("date", "").split("-") + ["1", "1", "1"])[:3]
                globs.quick_date_edit.setDate(QDate(int(y), int(m), int(d)))
                cp = txn.get("counterparty", "")
                globs.quick_counterparty_edit.setText(cp)
                globs.quick_counterparty_button.setText(cp.replace("&", "&&"))
                globs.quick_counterparty_stack.setCurrentIndex(1)
                globs.quick_account = acct
                globs.quick_account_button.setText(acct.replace("&", "&&"))
                globs.quick_account_button.setStyleSheet("""
                    QPushButton {
                        background-color: #2d4a3e; color: #dddddd;
                        border: 1px solid #2ecc71; border-radius: 14px;
                        padding: 4px 14px; font-size: 13px; text-align: center;
                    }
                    QPushButton:hover { background-color: #35604f; }
                """)
                globs.quick_description_edit.setText(txn.get("description", ""))
                globs.quick_card_edit.setText(txn.get("card_number", ""))
                globs.quick_invoice_edit.setText(txn.get("invoice_number", ""))
                globs.quick_terms_edit.setText(txn.get("net_terms", ""))
                globs.quick_tax_edit.setText(txn.get("tax", ""))
                split_rows = globs.quick_split_rows
                splits = txn.get("split") or []
                if splits:
                    # Ensure enough rows exist
                    while len(split_rows) < len(splits):
                        globs.quick_add_split_btn.click()
                    for row, s in zip(split_rows, splits):
                        row._on_picked(s.get("category", ""), s.get("subcategory", ""))
                        row.amount_input.setText(f"{abs(s.get('amount', 0)):,.2f}")
                else:
                    row0 = split_rows[0]
                    row0._on_picked(txn.get("category", ""), txn.get("subcategory", ""))
                globs.quick_refresh_split_mode()
                globs.quick_entry_submit_btn.setText(
                    "Edit Expense" if is_expense else "Edit Income")
                globs.quick_refresh_submit_enabled()

class _CounterpartyFilter(QObject):
    """Enter or focus-out on the vendor box → turn it into the pill."""

    def __init__(self, on_solidify, is_popup_open=None):
        super().__init__()
        self.on_solidify = on_solidify
        self.is_popup_open = is_popup_open

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and obj.text().strip():
                self.on_solidify()
                return True
        elif event.type() == QEvent.Type.FocusOut:
            if self.is_popup_open and self.is_popup_open():
                return False
            if obj.text().strip():
                self.on_solidify()
        return False


def format_amount_live(edit):
    """Live formatting: reject bad chars, enforce 2 decimals, insert commas."""
    raw = edit.text().replace(",", "")

    if not raw:
        return

    if not raw.replace(".", "").isdigit():
        clean = "".join(c for c in raw if c.isdigit() or c == ".")
        pos = edit.cursorPosition()
        edit.blockSignals(True)
        edit.setText(clean)
        edit.setCursorPosition(max(0, min(pos - 1, len(clean))))
        edit.blockSignals(False)
        return

    if raw.count(".") > 1:
        pos = edit.cursorPosition()
        clean = raw[:pos]
        edit.blockSignals(True)
        edit.setText(clean)
        edit.setCursorPosition(len(clean))
        edit.blockSignals(False)
        return

    if "." in raw:
        whole, frac = raw.split(".", 1)
    else:
        whole, frac = raw, None

    if whole and len(whole) > 1 and whole[0] == "0":
        whole = whole.lstrip("0") or "0"

    if frac and len(frac) > 2:
        frac = frac[:2]

    formatted_whole = f"{int(whole):,}" if whole else ""
    new_text = formatted_whole + ("." + frac if frac is not None else "")

    if new_text != edit.text():
        pos = edit.cursorPosition()
        edit.blockSignals(True)
        edit.setText(new_text)
        offset = new_text.count(",")
        edit.setCursorPosition(min(pos + offset, len(new_text)))
        edit.blockSignals(False)


def format_amount_final(edit):
    """On blur/save: force exactly 2 decimal places."""
    raw = edit.text().replace(",", "")
    if not raw:
        return
    try:
        value = float(raw)
    except ValueError:
        return
    formatted = f"{value:,.2f}"
    if formatted != edit.text():
        edit.blockSignals(True)
        edit.setText(formatted)
        edit.blockSignals(False)


class _QuickTypeToggle(QWidget):
    """Segmented '- Expense | + Income' switch with a sliding highlight."""
    toggled = Signal(bool)  # True = expense

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(270)
        self.setFixedHeight(34)
        self.setCursor(Qt.PointingHandCursor)
        self._pos = 0.0  # 0 = expense, 1 = income
        self._anim = QPropertyAnimation(self, b"slidePos", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def get_slide_pos(self):
        return self._pos

    def set_slide_pos(self, value):
        self._pos = value
        self.update()

    slidePos = Property(float, get_slide_pos, set_slide_pos)

    def is_expense(self):
        return self._pos < 0.5

    def set_expense(self, expense, animate=True):
        target = 0.0 if expense else 1.0
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(target)
        if animate:
            self._anim.start()
        else:
            self._pos = target
            self.update()

    def mousePressEvent(self, event):
        expense = event.position().x() < self.width() / 2
        self.set_expense(expense)
        self.toggled.emit(expense)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(QPen(QColor("#505055"), 1))
        p.setBrush(QColor("#26262a"))
        p.drawRoundedRect(0, 0, w, h, 17, 17)
        hx = self._pos * (w / 2 - 2)
        accent = QColor("#e74c3c") if self.is_expense() else QColor("#3498db")
        p.setPen(QPen(accent, 1))
        p.setBrush(QColor("#3d2d30") if self.is_expense() else QColor("#28323d"))
        p.drawRoundedRect(2 + hx, 2, w / 2 - 4, h - 4, 15, 15)
        f = p.font()
        f.setPointSize(9)
        f.setBold(True)
        p.setFont(f)
        expense_color = QColor("#dddddd") if self.is_expense() else QColor("#777777")
        income_color = QColor("#777777") if self.is_expense() else QColor("#dddddd")
        p.setPen(expense_color)
        p.drawText(QRect(0, 0, w // 2, h), Qt.AlignCenter, "- Expense")
        p.setPen(income_color)
        p.drawText(QRect(w // 2, 0, w // 2, h), Qt.AlignCenter, "+ Income")
        p.end()


class _QuickAccountPicker(QWidget):
    """Floating menu listing ledger accounts."""

    def __init__(self, globs, on_pick, parent=None):
        super().__init__(parent)
        self.on_pick = on_pick
        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(220)

        container = QFrame()
        container.setStyleSheet("""
            QFrame {
                background-color: #2d2d30;
                border: 1px solid #444;
                border-radius: 8px;
            }
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(4)

        title = QLabel("Assign to Account")
        title.setStyleSheet(
            "color: white; font-size: 13px; font-weight: bold;"
            "margin-bottom: 4px; border: none;")
        layout.addWidget(title)

        for name in globs.ledger.keys():
            row = QFrame()
            row.setFixedHeight(34)
            row.setCursor(Qt.PointingHandCursor)
            row.setStyleSheet("""
                QFrame { background-color: transparent; border-radius: 4px; }
                QFrame:hover { background-color: #3a3a40; }
            """)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(8, 4, 8, 4)
            label = QLabel(name)
            label.setStyleSheet(
                "color: white; font-size: 13px;"
                "background-color: transparent; border: none;")
            row_layout.addWidget(label)
            row_layout.addStretch()
            row.mousePressEvent = lambda event, n=name: self._pick(n)
            layout.addWidget(row)

        layout.addStretch()
        main_layout.addWidget(container)

    def _pick(self, name):
        self.on_pick(name)
        self.close()


class _QuickSplitRow(QWidget):
    """One budget-item row: category pill + amount box + remove button."""

    def __init__(self, globs, on_remove, on_changed, parent=None):
        super().__init__(parent)
        self.globs = globs
        self.category = ""
        self.subcategory = ""

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.category_button = QPushButton("Select Budget")
        self.category_button.setCursor(Qt.PointingHandCursor)
        self.category_button.setFixedHeight(36)
        self.category_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.category_button.setStyleSheet("""
            QPushButton {
                background-color: #2b2b2b; color: #888888;
                border: 1px solid #505055; border-radius: 14px;
                padding: 4px 14px; font-size: 13px; text-align: center;
            }
            QPushButton:hover { border-color: #6a6a70; }
        """)
        self.category_button.clicked.connect(self._open_picker)
        layout.addWidget(self.category_button, stretch=1)

        self.amount_input = QLineEdit()
        self.amount_input.setFixedWidth(110)
        self.amount_input.setFixedHeight(36)
        self.amount_input.setStyleSheet(dark.transaction_input + """
            QLineEdit { padding-left: 28px; }
        """)
        dollar = QLabel("$", self.amount_input)
        dollar.setGeometry(8, 0, 14, 36)
        dollar.setStyleSheet(
            "color: #888888; font-size: 14px; border: none; background: transparent;")
        self.amount_input.textChanged.connect(lambda _t: on_changed())
        self.amount_input.textEdited.connect(
            lambda _t: format_amount_live(self.amount_input))
        self.amount_input.editingFinished.connect(
            lambda: format_amount_final(self.amount_input))
        layout.addWidget(self.amount_input)
        self.amount_input.hide()

        self.remove_btn = QPushButton("-")
        self.remove_btn.setFixedWidth(30)
        self.remove_btn.setFixedHeight(36)
        self.remove_btn.setCursor(Qt.PointingHandCursor)
        self.remove_btn.setStyleSheet(dark.minus_button)
        self.remove_btn.clicked.connect(lambda: on_remove(self))
        layout.addWidget(self.remove_btn)
        self.remove_btn.hide()

    def _open_picker(self):
        self.picker = _QuickCategoryPicker(self.globs, self._on_picked)
        pos = self.category_button.mapToGlobal(
            QPoint(0, self.category_button.height()))
        self.picker.move(pos)
        self.picker.show()

    def _on_picked(self, category, subcategory):
        self.category = category
        self.subcategory = subcategory
        self.category_button.setText(
            f"{category.replace('&', '&&')} > {subcategory.replace('&', '&&')}")
        self.category_button.setStyleSheet("""
            QPushButton {
                background-color: #2d4a3e; color: #dddddd;
                border: 1px solid #2ecc71; border-radius: 14px;
                padding: 4px 14px; font-size: 13px; text-align: center;
            }
            QPushButton:hover { background-color: #35604f; }
        """)
        self.globs.quick_refresh_submit_enabled()

    def set_split_mode(self, active):
        self.amount_input.setVisible(active)
        self.remove_btn.setVisible(active)


class _QuickCategoryPicker(QWidget):
    """Floating menu listing subcategories grouped under their categories."""

    def __init__(self, globs, on_pick, parent=None):
        super().__init__(parent)
        self.on_pick = on_pick
        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(260)

        container = QFrame()
        container.setStyleSheet("""
            QFrame {
                background-color: #2d2d30;
                border: 1px solid #444;
                border-radius: 8px;
            }
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        inner = QVBoxLayout(container)
        inner.setContentsMargins(8, 8, 8, 8)
        inner.setSpacing(0)

        rows = QWidget()
        rows.setStyleSheet("background-color: transparent;")
        inner_rows = QVBoxLayout(rows)
        inner_rows.setContentsMargins(0, 0, 0, 0)
        inner_rows.setSpacing(0)

        for category, data in globs.categories.items():
            header = QPushButton(category.replace("&", "&&"))
            header.setEnabled(False)
            header.setStyleSheet("""
                QPushButton {
                    background: transparent; border: none;
                    color: #2ecc71; font-size: 13px; font-weight: bold;
                    text-align: left; padding: 6px 4px 2px 4px;
                }
            """)
            inner_rows.addWidget(header)

            for sub in data.get("subcategories", []):
                btn = QPushButton("    " + sub.replace('&', '&&'))
                btn.setCursor(Qt.PointingHandCursor)
                btn.setStyleSheet("""
                    QPushButton {
                        background: transparent; border: none;
                        color: #dddddd; font-size: 13px; text-align: left;
                        padding: 4px 4px 4px 16px;
                    }
                    QPushButton:hover { color: #2ecc71; }
                """)
                btn.clicked.connect(
                    lambda _=False, c=category, s=sub: self._pick(c, s))
                inner_rows.addWidget(btn)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setMaximumHeight(400)
        scroll.setStyleSheet(
            "QScrollArea, QScrollArea > QWidget > QWidget { border: none; background-color: transparent; }"
            + dark.scrollbar)
        scroll.setWidget(rows)
        inner.addWidget(scroll)

        main_layout.addWidget(container)

    def _pick(self, category, subcategory):
        self.on_pick(category, subcategory)
        self.close()


def _commit_quick_entry(globs):
    """Build a ledger record from the panel fields and commit it."""
    account = getattr(globs, "quick_account", "")
    if not account or account not in globs.ledger:
        logging.warning("Quick Entry: no valid account selected")
        return False
    account_data = globs.ledger[account]
    account_data.setdefault("transactions", [])

    try:
        amount_value = abs(float(globs.quick_amount_edit.text().replace(",", "") or 0))
    except ValueError:
        amount_value = 0.0
    if amount_value == 0:
        logging.warning("Quick Entry: amount is zero")
        return False

    is_expense = globs.quick_type_toggle.is_expense()
    amount = -amount_value if is_expense else amount_value

    date_str = globs.quick_date_edit.date().toString("yyyy-MM-dd")

    editing = getattr(globs, "quick_editing", None)
    record_uuid = editing[1] if editing else str(uuid4())

    record = {
        "uuid": record_uuid,
        "date": date_str,
        "amount": amount,
        "counterparty": globs.quick_counterparty_button.text().strip()
            or globs.quick_counterparty_edit.text().strip(),
        "category": "",
        "subcategory": "",
        "description": globs.quick_description_edit.text().strip(),
        "card_number": globs.quick_card_edit.text().strip(),
        "invoice_number": globs.quick_invoice_edit.text().strip(),
        "net_terms": globs.quick_terms_edit.text().strip(),
        "tax": globs.quick_tax_edit.text().strip(),
    }

    split_rows = globs.quick_split_rows
    if len(split_rows) > 1:
        splits = []
        for row in split_rows:
            try:
                amt = float(row.amount_input.text().replace(",", "") or 0)
            except ValueError:
                amt = 0.0
            if is_expense:
                amt = -abs(amt)
            splits.append({
                "category": row.category,
                "subcategory": row.subcategory,
                "amount": amt,
            })
        record["split"] = splits
    else:
        row = split_rows[0]
        record["category"] = row.category
        record["subcategory"] = row.subcategory

    if editing:
        old_account, old_uuid = editing
        old_list = globs.ledger.get(old_account, {}).get("transactions", [])
        for i, existing in enumerate(old_list):
            if existing.get("uuid") == old_uuid:
                if old_account == account:
                    old_list[i] = record
                else:
                    # Account changed: remove from old, append to new
                    old_list.pop(i)
                    account_data["transactions"].append(record)
                break
        logging.debug(f"Quick Entry updated {record['uuid']}")
    else:
        account_data["transactions"].append(record)
        logging.debug(f"Quick Entry committed {record['uuid']} to {account}")

    save_ledger(globs)
    if hasattr(globs, "transactions_page") and globs.transactions_page:
        globs.transactions_page.refresh()
    return True
