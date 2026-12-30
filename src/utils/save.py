# src.utils.save
from src.utils.load_settings import load_settings, load_paths
from src.utils.load_settings import load_data_path
from pypdf import PdfReader, PdfWriter
from PySide6.QtCore import Qt
import json
import uuid
import logging
import os


def save_qt_settings(globs):
    """
    Save Qt-specific settings to JSON.
    Currently handles only the GitHub check setting.
    """

    # Read settings states
    new_github_check = globs.github_check_checkbox.isChecked()
    new_beta = globs.beta_checkbox.isChecked()
    new_window_size = globs.window_checkbox.isChecked()
    new_printer = globs.printer_combo.currentText()
    new_logging_level = globs.logging_level_box.currentText().upper()

    # Read Inbox Path
    if str(globs.inbox_entry_box.text()):
        new_inbox = str(globs.inbox_entry_box.text())
    elif globs.inbox:
        new_inbox = globs.inbox
    else:
        new_inbox = str(globs.inbox_entry_box.placeholderText())
    if not os.path.isdir(new_inbox):
        try:
            os.makedirs(new_inbox)
        except Exception as e:
            logging.error(f"Unable to make inbox path due to: {e}")

    # Read Archive Path
    if str(globs.archive_entry_box.text()):
        new_archive = str(globs.archive_entry_box.text())
    elif globs.archive:
        new_archive = globs.archive
    else:
        new_archive = str(globs.archive_entry_box.placeholderText())
    if not os.path.isdir(new_archive):
        try:
            os.makedirs(new_archive)
        except Exception as e:
            logging.error(f"Unable to make archive path due to: {e}")

    # Read Ledger Path
    if str(globs.ledger_entry_box.text()):
        new_ledger = str(globs.ledger_entry_box.text())
    elif globs.ledger_path:
        new_ledger = globs.ledger_path
    else:
        new_ledger = str(globs.ledger_entry_box.placeholderText())

    # Update the globs object immediately
    globs.github_check = new_github_check
    globs.beta = new_beta
    globs.dynamic_window_size = new_window_size
    globs.default_printer = new_printer
    globs.logging_level = new_logging_level
    globs.inbox = new_inbox
    globs.ledger_path = new_ledger
    globs.archive = new_archive

    # Load current settings to merge with new values
    current_settings = load_settings()
    current_settings["github_check"] = new_github_check
    current_settings["beta"] = new_beta
    current_settings["dynamic_window_size"] = new_window_size
    current_settings["default_printer"] = new_printer
    current_settings["logging_level"] = new_logging_level
    current_settings["previous_version"] = globs.current_version
    current_settings["simple_entry"] = globs.simple_entry
    current_settings["google_auth"] = globs.google_auth

    # Load current paths to merge with new values
    current_paths, current_buddies = load_paths()
    current_paths["inbox"] = new_inbox
    current_paths["ledger"] = new_ledger
    current_paths["archive"] = new_archive

    # Gather buddy entries from Qt UI
    new_buddies = {}
    buddy_counter = 0
    for entry in globs.buddy_entries:
        name_raw = entry["name_input"].text().strip() or \
            entry["name_input"].placeholderText()
        name = name_raw[:9]
        path = entry["path_input"].text().strip() or \
            str(entry["path_input"].placeholderText())

        if name.lower() == "inbox":
            buddy_counter += 1
            name = f"inbox-{buddy_counter}"
            logging.warning("Buddy name cannot be 'inbox'. Sanitizing...")

        if name and path and os.path.isdir(path):
            new_buddies[name] = path

    def save_window_placement(globs):
        if globs.window.windowState() != Qt.WindowState.WindowMaximized:  # don't save if maximized
            try:
                current_geometry = globs.window.geometry()
                current_width = current_geometry.width()
                current_height = current_geometry.height()
                current_horizontal_placement = current_geometry.x()
                current_vertical_placement = current_geometry.y()
                
                logging.debug(f"Window size: {current_width}x{current_height}")
                logging.debug(f"Window position: ({current_horizontal_placement}, {current_vertical_placement})")
                
                # Store geometry in current_settings so it gets saved
                current_settings["saved_x"] = current_horizontal_placement
                current_settings["saved_y"] = current_vertical_placement
                current_settings["saved_width"] = current_width
                current_settings["saved_height"] = current_height
                globs.saved_x = current_horizontal_placement
                globs.saved_y = current_vertical_placement
                globs.saved_width = current_width
                globs.saved_height = current_height

            except Exception as e:
                logging.debug(f"Could not save window placement due to {e}")
        else:
            logging.debug("Window is maximized, skipping placement save")

    # Save geometry
    save_window_placement(globs)

    # Save to JSON files
    try:
        save_settings(**current_settings)
        save_paths(globs, sources=current_paths, buddies=new_buddies)
        logging.info(f"Setting Saved!")
    except Exception as e:
        logging.error(f"Failed to save settings: {e}")

    # Clear text boxes and update placeholders to show saved values
    globs.inbox_entry_box.clear()
    globs.inbox_entry_box.setPlaceholderText(globs.inbox)

    globs.ledger_entry_box.clear()
    globs.ledger_entry_box.setPlaceholderText(globs.ledger_path)

    globs.archive_entry_box.clear()
    globs.archive_entry_box.setPlaceholderText(globs.archive)

    # Save sheet definitions
    save_sheets(globs)

    # Save counterparties
    save_counterparties(globs)

    # Save categories
    save_categories(globs)


def save_sheets(globs):
    """Save sheet definitions to sheets.json."""
    try:
        for sheet in globs.sheet_data.get("sheets", []):
            sheet["first_row"] = max(1, int(sheet.get("first_row") or 1))
            sheet["first_column"] = max(1, int(sheet.get("first_column") or 1))
        file_path = load_data_path("config", "sheets.json")
        with open(file_path, 'w') as f:
            json.dump(globs.sheet_data, f, indent=2)
        logging.debug(f"Saved {len(globs.sheet_data.get('sheets', []))} sheet definitions.")
    except Exception as e:
        logging.error(f"Failed to save sheets.json: {e}")


def save_metadata(globs):
    """Save sheet assignments to PDF metadata as /Sheet."""

    inbox_dir = globs.inbox
    if not hasattr(globs, "file_identity") or not globs.file_identity:
        return
    if not os.path.isdir(inbox_dir):
        return

    saved_count = 0
    for filename, sheet_name in globs.file_identity.items():
        filepath = os.path.join(inbox_dir, filename)
        if not os.path.isfile(filepath):
            continue
        try:
            reader = PdfReader(filepath)
            writer = PdfWriter()
            for page in reader.pages:
                writer.add_page(page)
            if reader.metadata:
                writer.add_metadata(reader.metadata)
            writer.add_metadata({"/Sheet": sheet_name})
            with open(filepath, "wb") as f:
                writer.write(f)
            saved_count += 1
        except Exception as e:
            logging.warning(f"Could not save /Sheet to {filename}: {e}")

    logging.info(f"Saved /Sheet metadata to {saved_count} PDF files.")


def save_counterparties(globs):
    """Saves counterparties to counterparties.json file"""
    try:
        file_path = load_data_path("local", "counterparties.json")
        with open(file_path, 'w') as f:
            json.dump({"counterparties": globs.counterparties}, f, indent=2)
    except Exception as e:
        logging.error(f"Failed to save counterparties due to: {e}")


def save_categories(globs):
    """Saves categories to categories.json file"""
    try:
        file_path = load_data_path("local", "categories.json")
        with open(file_path, 'w') as f:
            json.dump({"categories": globs.categories}, f, indent=2)
    except Exception as e:
        logging.error(f"Failed to save categories due to: {e}")


def save_ledger(globs):
    """Saves ledger to ledger.json file"""
    try:
        if globs.ledger_path and os.path.isfile(globs.ledger_path):
            file_path = globs.ledger_path
        else:
            file_path = load_data_path("local", "ledger.json")
        with open(file_path, 'w') as f:
            json.dump({"accounts": globs.ledger}, f, indent=2)
    except Exception as e:
        logging.error(f"Failed to save ledger due to: {e}")


def save_paths(globs, sources=None, buddies=None):
    """
    Save updates to paths.json and immediately update the live globs object.

    Args:
        globs: The globs instance (required)
        sources: Dict with updates for inbox/workbook (optional)
        buddies: Dict with buddy name → path updates (optional)
    """
    file_path = load_data_path("config", "paths.json")
    try:
        # Load current data
        current_sources, current_buddies = load_paths()

        full_data = {
            "sources": current_sources.copy(),
            "buddies": current_buddies.copy()
        }

        # Apply updates if provided
        if sources is not None:
            full_data["sources"].update(sources)
        if buddies is not None:
            full_data["buddies"] = buddies

        # Write to disk
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(full_data, f, indent=4)

        # Update the live globs object
        globs.sources = full_data["sources"]
        globs.buddies = full_data["buddies"]
        globs.inbox = full_data["sources"].get("inbox", "")
        globs.workbook = full_data["sources"].get("workbook", "")
        globs.archive = full_data["sources"].get("archive", "")

    except Exception as e:
        logging.error(f"Failed to save paths.json: {e}")


def save_settings(**kwargs):
    """Save settings to settings.json."""
    settings = load_settings()
    settings.update(kwargs)
    file_path = os.path.normpath(load_data_path("config", "settings.json"))
    try:
        with open(file_path, 'w') as f:
            json.dump(settings, f, indent=4)
    except Exception as e:
        logging.error(f"Error saving settings to {file_path}: {e}")


def ensure_uuid(meta_dict):
    """Add /UUID to a metadata dict only if not already present."""
    if "/UUID" not in meta_dict or not meta_dict.get("/UUID"):
        meta_dict["/UUID"] = str(uuid.uuid4())
