# SPDX-License-Identifier: GPL-3.0-or-later
"""Build boundaries shared by the UI and command handlers."""
from pathlib import Path
PACKAGE = Path(__file__).resolve().parent
FLATPAK = Path("/.flatpak-info").is_file() or (PACKAGE / "flatpak.marker").is_file()
GIT_BIN = str(PACKAGE.parents[2] / "bin" / "git") if FLATPAK else "/usr/bin/git"
