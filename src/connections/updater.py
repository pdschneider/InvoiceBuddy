# src/connections/updater.py
import os
import sys
import hashlib
import requests
import logging
import subprocess
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QProgressBar,
    QHBoxLayout, QPushButton, QScrollArea
)
from PySide6.QtGui import Qt
from PySide6.QtCore import QEventLoop, Signal, QThread, QTimer


def parse_checksums(body):
    """Parses SHA256 lines from release notes into {platform: hash}."""
    checksums = {}
    if "SHA256 Checksums" not in body:
        logging.warning("Checksums not found in release notes, download cannot be verified.")
        return checksums
    section = body.split("SHA256 Checksums")[-1]
    for line in section.splitlines():
        if ":" in line and "`" in line:
            label, _, value = line.partition(":")
            hash_value = value.strip().strip("`")
            if len(hash_value) == 64:
                checksums[label.strip()] = hash_value
    if not checksums:
        logging.warning("Checksums could not be parsed, download cannot be verified.")
    return checksums


class DownloadWorker(QThread):
    """Streams the update asset to disk while hashing it."""
    finished_ok = Signal(str)   # emits destination path on success
    finished_err = Signal(str)  # emits error message on failure
    progress = Signal(int)      # emits 0-100

    def __init__(self, url, dest, expected_hash):
        super().__init__()
        self.url = url
        self.dest = dest
        self.expected_hash = expected_hash

    def run(self):
        hasher = hashlib.sha256()
        try:
            with requests.get(self.url, stream=True, allow_redirects=True, timeout=30) as r:
                r.raise_for_status()
                total = int(r.headers.get("Content-Length", 0))
                downloaded = 0
                with open(self.dest, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 256):
                        f.write(chunk)
                        hasher.update(chunk)
                        downloaded += len(chunk)
                        if total:
                            self.progress.emit(int(downloaded * 100 / total))
        except Exception as e:
            self.finished_err.emit(f"Download failed: {e}")
            return

        if self.expected_hash and hasher.hexdigest() != self.expected_hash:
            os.remove(self.dest)  # Don't leave a bad file lying around
            self.finished_err.emit("Checksum mismatch, file deleted.")
        else:
            if not self.expected_hash:
                logging.warning("No checksum available, download completed unverified.")
            self.finished_ok.emit(self.dest)


class UpdaterWindow(QWidget):
    """Window for announcing and performing an update."""

    window_closed = Signal()

    def __init__(self, globs, changelog, changelog_raw, download_url):
        super().__init__()
        self.globs = globs
        self.changelog = changelog
        self.changelog_raw = changelog_raw
        self.download_url = download_url
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("Update Available")
        self.setFixedWidth(460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(6)

        # Centered logo
        logo_row = QHBoxLayout()
        logo_row.addStretch()
        if self.globs.logo:
            logo = QLabel()
            logo.setPixmap(self.globs.logo.pixmap(96, 96))
            logo_row.addWidget(logo)
        logo_row.addStretch()
        layout.addLayout(logo_row)

        # Centered headline
        headline = QLabel(f"A new version of Invoice Buddy is available!")
        headline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(headline)

        # Centered version footer
        footer = QLabel(f"Version {self.globs.current_version} → {self.globs.latest_version}")
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(footer)

        # Changelog (hidden until "Show More...")
        self.changelog_area = QScrollArea()
        self.changelog_area.setWidgetResizable(True)
        self.changelog_area.setVisible(False)
        self.changelog_area.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.changelog_label = QLabel(self.changelog)
        self.changelog_label.setWordWrap(True)
        self.changelog_area.setWidget(self.changelog_label)
        layout.addWidget(self.changelog_area)
        layout.addSpacing(12)

        # Button row
        button_row = QHBoxLayout()
        self.show_more_btn = QPushButton("Show More...")
        self.no_btn = QPushButton("Skip")
        self.yes_btn = QPushButton("Update")
        button_row.addWidget(self.show_more_btn)
        button_row.addStretch()
        button_row.addWidget(self.no_btn)
        button_row.addWidget(self.yes_btn)
        layout.addLayout(button_row)

        # Wire the Buttons
        self.show_more_btn.clicked.connect(self.toggle_changelog)
        self.no_btn.clicked.connect(self.close)
        self.yes_btn.clicked.connect(self.start_download)

        self.collapsed_height = self.layout().sizeHint().height()
        self.setFixedSize(460, self.collapsed_height)

        # Center on screen
        screen = self.screen().availableGeometry()
        self.move(screen.center() - self.rect().center())

    def toggle_changelog(self):
        """Expands or retracts the changelog."""
        if self.changelog_area.isVisible():
            self.changelog_area.setVisible(False)
            self.show_more_btn.setText("Show More...")
            self.setFixedSize(460, self.collapsed_height)
        else:
            self.changelog_area.setVisible(True)
            self.show_more_btn.setText("Show Less...")
            # Size the changelog to its full content
            inner_h = self.changelog_label.heightForWidth(430)
            if inner_h < 0:
                inner_h = self.changelog_label.sizeHint().height()
            self.changelog_area.setFixedHeight(inner_h + 4)
            self.setFixedSize(460, self.collapsed_height + inner_h + 16)
        self.adjustSize()

    def start_download(self):
        """Opens the file picker and begins the download flow."""
        from PySide6.QtWidgets import QFileDialog
        suggested = f"InvoiceBuddy-{self.globs.latest_version}"
        if self.globs.app_type in ("AppImage"):
            suggested += ".AppImage"
        elif self.globs.app_type in ("Deb", "Development"):
            suggested += ".deb"
        dest, _ = QFileDialog.getSaveFileName(
            self, "Save Update", os.path.expanduser(f"~/Downloads/{suggested}"))

        if not dest:  # User cancelled the picker
            return

        # Swap the UI into download mode
        self.enter_downloading_state()
        self.perform_download(dest)

    def enter_downloading_state(self):
        """Hides buttons/changelog and shows the placeholder."""
        self.show_more_btn.setVisible(False)
        self.no_btn.setVisible(False)
        self.yes_btn.setVisible(False)
        self.changelog_area.setVisible(False)

        # Progress Bar
        self.status_label = QLabel("Downloading...")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.layout().addWidget(self.status_label)
        self.layout().addWidget(self.progress_bar)

        self.setFixedSize(460, self.collapsed_height)

    def perform_download(self, dest):
        """Downloads and verifies the update file."""
        checksums = parse_checksums(self.changelog_raw)
        if self.globs.app_type in ("AppImage"):
            expected = checksums.get("AppImage")
        elif self.globs.app_type in ("Deb", "Development"):
            expected = checksums.get("Deb")
        else:
            expected = checksums.get("Windows")
        self.worker = DownloadWorker(self.download_url, dest, expected)
        self.worker.finished_ok.connect(self.on_download_done)
        self.worker.finished_err.connect(self.on_download_error)
        self.worker.progress.connect(self.progress_bar.setValue)
        self.worker.start()

    def on_download_done(self, path):
        # Mark AppImages executable so they run without a manual chmod
        if path.endswith(".AppImage"):
            os.chmod(path, 0o755)
        self.status_label.setText("Download complete!")
        self.globs.update_downloaded = True
        self.globs.update_path = path
        logging.info(f"Update downloaded to: {path}")

        # Close automatically after 2 seconds
        QTimer.singleShot(2000, self.close)

    def on_download_error(self, msg):
        self.status_label.setText("Download failed.")
        logging.error(msg)

    def closeEvent(self, event):
        self.window_closed.emit()
        super().closeEvent(event)


def launch_installer_after_exit(globs, path):
    """Launches the downloaded installer detached, so it outlives this process."""
    if not path:
        logging.warning("No installer path recorded, nothing to launch.")
        return
    try:
        if globs.app_type in ("Deb", "Development"):
            # Hand to the desktop's package installer (gdebi/Software), prompts for password
            subprocess.Popen(["xdg-open", path], start_new_session=True)
        elif globs.app_type == "Exe":
            # Launch the Inno Setup installer; UAC prompt appears after we exit
            subprocess.Popen([path], creationflags=subprocess.DETACHED_PROCESS)
        # AppImage: intentionally nothing, user swaps the file manually
    except Exception as e:
        logging.warning(f"Could not launch installer: {e}")


def version_check(globs):
    """Checks to see which version is most recent."""

    def ver_tuple(v):
        """Turn "0.3.4-beta" into (0, 3, 4) for correct comparison."""
        v = v.replace("-beta", "").strip()
        try:
            return tuple(int(x) for x in v.split("."))
        except:
            return (0, 0, 0)   # safety

    # Determine Endpoint & Headers
    repo = "pdschneider/InvoiceBuddy"
    if globs.beta:
        print(f"Beta updates active. Using beta channel.")
        url = f"https://api.github.com/repos/{repo}/releases"
    else:
        print(f"Beta updates not active. Using stable channel.")
        url = f"https://api.github.com/repos/{repo}/releases/latest"
    headers = {"Accept": "application/vnd.github+json"}

    try:
        # Query github for the version
        if globs.beta:
            response = requests.get(url, headers=headers, params={"per_page": 10}, timeout=10)
        else:
            response = requests.get(url, headers=headers, timeout=10)
    except Exception as e:
        logging.error(f"An error occurred when connecting to github: {e}")

    try:
        # Gracefully exit if status code is not 200
        if response.status_code != 200:
            logging.warning(
                f"Unable to fetch latest version | Status Code: {response.status_code}")
            return

        # Parse just the version number from data
        if globs.beta:
            data = response.json()[0]
        else:
            data = response.json()
        globs.latest_version = data["tag_name"].replace('v', '')
    except Exception as e:
        logging.error(f"An error occurred while parsing GitHub response: {e}")

    try:
        # Determine if newest version is in beta
        beta = "-beta" in globs.latest_version

        # Pull html and changelog from latest release
        latest_version_url = data["html_url"]
        assets = data["assets"]
        changelog = str(data["body"])

        # Test checksum parsing
        logging.debug(f"Checksums: {parse_checksums(changelog)}")

        # Specify changelog not available if empty
        if not changelog:
            changelog = "Changelog not available."

        # Remove markdown elements and checksums from changelog
        changelog = changelog.split("---")[0].rstrip()
        changelog = changelog.replace("###", "").replace("##", "")

        # print(f"\n\nChangelog: {changelog}\n\n")  # <-- Prints Changelog

        # Exit if assets is not available
        if not assets:
            logging.warning(f"Unable to locate download URLs.")
            return

        # Declare download variables
        windows_download_url = None
        linux_download_url = None

        # print(f"{data}")  # <-- Prints entire output
        # print(f"App type at loop time: {globs.app_type!r}")  # <-- Shows App type at runtime

        # Locate the correct file
        for asset in assets:
            download_url = asset["browser_download_url"]
            # print(f"DOWNLOAD URL: {download_url}")  # <-- Prints Download URL
            if download_url.endswith(".AppImage") and (globs.app_type == "AppImage"):
                linux_download_url = download_url
                break
            elif download_url.endswith(".deb") and (globs.app_type == "Deb" or globs.app_type == "Development"):
                linux_download_url = download_url
                break
            elif download_url.endswith(".exe") and (globs.app_type == "Exe"):
                windows_download_url = download_url
                break
        
        if not linux_download_url and not windows_download_url:
            logging.warning(f"No new version found.")
            return

        # Gracefully exit if the latest version is still not found
        if not globs.latest_version:
            logging.warning(f"Latest version not found.")
            return

        # Is current version in beta?
        if "-beta" in globs.current_version:
            current_beta = True
        else:
            current_beta = False

        # Convert to numeric tuples so 0.3.9 < 0.3.10 works correctly
        current_comp = ver_tuple(globs.current_version)
        latest_comp = ver_tuple(globs.latest_version)

        # Check if this is the latest version
        if not globs.beta:
            # Stable channel: a beta of the same number still counts as an update
            should_update = (current_comp < latest_comp) or \
                            (current_comp == latest_comp and current_beta)
        else:
            # Beta users get next beta OR stable upgrade of same version number
            should_update = (current_comp < latest_comp) or \
                            (current_comp == latest_comp and current_beta and not beta)

        if should_update:
            logging.info(
                f"An update to Invoice Buddy is available! Latest Version: {globs.latest_version}")

            # Open the top level updater window
            changelog_raw = str(data["body"])
            url_for_platform = linux_download_url if globs.os_name.startswith("Linux") else windows_download_url
            window = UpdaterWindow(globs, changelog, changelog_raw, url_for_platform)
            window.setWindowModality(Qt.ApplicationModal)  # blocks input to the rest of the app
            window.show()
            loop = QEventLoop()
            window.window_closed.connect(loop.quit)
            loop.exec()

            if getattr(globs, "update_downloaded", False):
                logging.info("Update downloaded. Exiting so the old version doesn't start.")
                launch_installer_after_exit(globs, getattr(globs, "update_path", ""))
                sys.exit(0)

    except Exception as e:
        logging.error(f"An error occurred while checking for updates: {e}")
