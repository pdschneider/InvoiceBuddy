# src.interface.settings.paths
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QLineEdit, QMessageBox
)
from PySide6.QtCore import Qt, QEvent, QObject
from src.utils.load_settings import load_data_path
from src.managers.file_management import browse_directory, browse_file
from src.interface.styles import dark
import os


def create_paths_settings_tab(globs):
    """
    Create the General Settings tab for Qt interface.
    Returns a QWidget that can be added directly to the tab widget.
    """

    # Create the main widget that will BE the tab
    tab_widget = QWidget()
    tab_widget.setStyleSheet("color: #d0d0d0;")
    layout = QVBoxLayout(tab_widget)
    layout.setContentsMargins(20, 20, 20, 20)  # More padding
    layout.setSpacing(20)  # More space between elements
    layout.setAlignment(Qt.AlignTop)  # Align everything to top

    # Title
    title = QLabel("Paths")
    title.setStyleSheet("font-size: 18px; font-weight: bold; color: white; margin-bottom: 10px;")
    layout.addWidget(title)

    # Default Paths
    default_inbox = os.path.normpath(load_data_path("local", "Inbox"))
    default_archive = os.path.normpath(load_data_path("local", "Archive"))

    # Inbox Entry Box
    inbox_entry_layout = QHBoxLayout()

    inbox_label = QLabel("Inbox")
    inbox_label.setFixedWidth(110)
    inbox_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    inbox_label.setStyleSheet("color: #c8c8c8; font-size: 13px; font-weight: 700; border: none;")
    inbox_entry_layout.addWidget(inbox_label)

    globs.inbox_entry_box = QLineEdit()
    if globs.inbox:
        globs.inbox_entry_box.setPlaceholderText(globs.inbox)
    else:
        globs.inbox_entry_box.setPlaceholderText(default_inbox)
    globs.inbox_entry_box.setStyleSheet(dark.line_edit_attached)
    attach_focus_label(inbox_label, globs.inbox_entry_box)
    inbox_entry_layout.addWidget(globs.inbox_entry_box)

    inbox_browse = QPushButton()
    inbox_browse.setText("Browse")
    inbox_browse.setStyleSheet(dark.browse_button_attached)
    inbox_browse.clicked.connect(lambda: browse_directory(globs, globs.inbox_entry_box))
    inbox_entry_layout.addWidget(inbox_browse)
    inbox_browse.setFixedWidth(150)

    layout.addLayout(inbox_entry_layout)
    inbox_entry_layout.setSpacing(0)

    # Ledger Entry Box
    ledger_entry_layout = QHBoxLayout()

    ledger_label = QLabel("Ledger")
    ledger_label.setFixedWidth(110)
    ledger_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    ledger_label.setStyleSheet("color: #c8c8c8; font-size: 13px; font-weight: 700; border: none;")
    ledger_entry_layout.addWidget(ledger_label)

    globs.ledger_entry_box = QLineEdit()
    if globs.ledger_path:
        globs.ledger_entry_box.setPlaceholderText(globs.ledger_path)
    else:
        globs.ledger_entry_box.setPlaceholderText(os.path.normpath(load_data_path("local", "ledger.json")))
    globs.ledger_entry_box.setStyleSheet(dark.line_edit_attached)
    attach_focus_label(ledger_label, globs.ledger_entry_box)
    ledger_entry_layout.addWidget(globs.ledger_entry_box)

    ledger_browse = QPushButton()
    ledger_browse.setText("Browse")
    ledger_browse.setStyleSheet(dark.browse_button_attached)
    ledger_browse.clicked.connect(lambda: browse_file(globs, globs.ledger_entry_box, _type="data"))
    ledger_entry_layout.addWidget(ledger_browse)
    ledger_browse.setFixedWidth(150)

    layout.addLayout(ledger_entry_layout)
    ledger_entry_layout.setSpacing(0)

    # Archive Entry Box
    archive_entry_layout = QHBoxLayout()

    archive_label = QLabel("Archive")
    archive_label.setFixedWidth(110)
    inbox_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    archive_label.setStyleSheet("color: #c8c8c8; font-size: 13px; font-weight: 700; border: none;")
    archive_entry_layout.addWidget(archive_label)

    globs.archive_entry_box = QLineEdit()
    if globs.archive:
        globs.archive_entry_box.setPlaceholderText(globs.archive)
    else:
        globs.archive_entry_box.setPlaceholderText(default_archive)
    globs.archive_entry_box.setStyleSheet(dark.line_edit_attached)
    attach_focus_label(archive_label, globs.archive_entry_box)
    archive_entry_layout.addWidget(globs.archive_entry_box)

    archive_browse = QPushButton()
    archive_browse.setText("Browse")
    archive_browse.setStyleSheet(dark.browse_button_attached)
    archive_browse.clicked.connect(lambda: browse_directory(globs, globs.archive_entry_box))
    archive_entry_layout.addWidget(archive_browse)
    archive_browse.setFixedWidth(150)

    layout.addLayout(archive_entry_layout)
    archive_entry_layout.setSpacing(0)

    # Buddies Title
    buddies_title = QLabel("Buddies")
    buddies_title.setStyleSheet("font-size: 18px; font-weight: bold; color: white; margin-bottom: 10px;")
    layout.addWidget(buddies_title)

    # Buddies container: rows get inserted here
    globs.buddy_container = QWidget()
    globs.buddy_container_layout = QVBoxLayout(globs.buddy_container)
    globs.buddy_container_layout.setContentsMargins(0, 0, 0, 0)
    globs.buddy_container_layout.setSpacing(8)
    globs.buddy_container_layout.setAlignment(Qt.AlignTop)
    layout.addWidget(globs.buddy_container)

    # Initialize buddy tracking lists for Qt mode
    if not hasattr(globs, 'buddy_entries'):
        globs.buddy_entries = []
    if not hasattr(globs, 'max_buddies'):
        globs.max_buddies = 3

    # Add Buddy Button
    globs.buddy_add_btn = QPushButton("+ Add Buddy")
    globs.buddy_add_btn.setFixedWidth(120)
    globs.buddy_add_btn.setStyleSheet(dark.add_buddy_button)
    globs.buddy_add_btn.setCursor(Qt.PointingHandCursor)
    layout.addWidget(globs.buddy_add_btn)

    def add_buddy():
        """Create a new buddy row with name, path, browse, and remove button."""
        if len(globs.buddy_entries) >= globs.max_buddies:
            return

        row = QWidget()
        row.setStyleSheet("background-color: transparent;")
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(8)

        # Name field
        name_input = QLineEdit()
        name_input.setPlaceholderText("Buddy name")
        name_input.setFixedWidth(120)
        name_input.setStyleSheet(dark.line_edit)
        row_layout.addWidget(name_input)

        # Path field + Browse button as one seamless unit
        path_input = QLineEdit()
        path_input.setPlaceholderText("Folder path...")
        path_input.setStyleSheet(dark.line_edit_attached)

        browse_btn = QPushButton("Browse")
        browse_btn.setStyleSheet(dark.browse_button_attached)
        browse_btn.clicked.connect(lambda: browse_directory(globs, path_input))

        path_unit = QWidget()
        path_unit.setStyleSheet("background-color: transparent;")
        path_layout = QHBoxLayout(path_unit)
        path_layout.setContentsMargins(0, 0, 0, 0)
        path_layout.setSpacing(0)
        path_layout.addWidget(path_input)
        path_layout.addWidget(browse_btn)
        row_layout.addWidget(path_unit)

        # Remove button
        remove_btn = QPushButton("-")
        remove_btn.setFixedWidth(30)
        remove_btn.setStyleSheet(dark.minus_button)
        remove_btn.clicked.connect(lambda checked, r=row: remove_buddy(r))
        row_layout.addWidget(remove_btn)

        # Insert at the top of the container (before the stretch)
        globs.buddy_container_layout.addWidget(row)

        # Track it
        globs.buddy_entries.append({
            "frame": row,
            "name_input": name_input,
            "path_input": path_input
        })

        # Hide add button if at max
        if len(globs.buddy_entries) >= globs.max_buddies:
            globs.buddy_add_btn.hide()

    def remove_buddy(row):
        """Remove a buddy row and clean up."""

        # Gate keep deletion behind a message box
        confirm = QMessageBox.question(
            row, "Remove Buddy",
            "Remove this buddy row?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if confirm != QMessageBox.StandardButton.Yes:
            return

        for entry in globs.buddy_entries[:]:
            if entry["frame"] == row:
                row.deleteLater()
                globs.buddy_entries.remove(entry)
                break

        if len(globs.buddy_entries) < globs.max_buddies:
            globs.buddy_add_btn.show()

    # Connect the add button
    globs.buddy_add_btn.clicked.connect(add_buddy)

    # Populate existing buddies from saved config
    if hasattr(globs, 'buddies') and globs.buddies:
        candidates = [(k, v) for k, v in globs.buddies.items() if k != "inbox"][:globs.max_buddies]
        for name, path in candidates:
            add_buddy()
            latest = globs.buddy_entries[-1]
            latest["name_input"].setText("")
            latest["name_input"].setPlaceholderText(name)
            latest["path_input"].setText("")
            latest["path_input"].setPlaceholderText(path)

    # Add some spacer at the bottom so it doesn't hug the edge
    layout.addStretch()

    return tab_widget


def attach_focus_label(label, edit):
    """Turn the label green while its line edit has focus or content."""
    def refresh(*_):
        active = edit.hasFocus() or bool(edit.text().strip())
        color = "#2ecc71" if active else "#c8c8c8"
        label.setStyleSheet(
            f"color: {color}; font-size: 13px; font-weight: 700; border: none;")
    class _Filter(QObject):
        def eventFilter(self, obj, event):
            if event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
                refresh()
            return False
    filt = _Filter(label)
    edit.installEventFilter(filt)
    edit.textChanged.connect(refresh)
