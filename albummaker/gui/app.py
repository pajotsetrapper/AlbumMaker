# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Pieter Remi Coppens
"""Qt desktop application entry point."""

from __future__ import annotations

import codecs
import os
import platform
import re
import signal
import socket
import subprocess
import sys
import traceback
from contextlib import contextmanager
from datetime import datetime
from html import escape as _escape_html
from pathlib import Path
from typing import Optional
from time import perf_counter as _perf_counter

_T0 = _perf_counter()       # start of this module's imports, for the optional start-up timing below


class _StartupTimer:
    """With ALBUMMAKER_PROFILE_STARTUP=1 in the environment, notes how long each start-up phase takes
    (and where the window construction spends its time), and saves it as albummaker-startup-timing.txt
    next to the settings once the window is up. Without it, every method does nothing."""

    def __init__(self) -> None:
        self.enabled = bool(os.environ.get("ALBUMMAKER_PROFILE_STARTUP"))
        self.marks: list = []
        self.profile_text = ""

    def mark(self, name: str) -> None:
        if self.enabled:
            self.marks.append((name, _perf_counter() - _T0))

    def build(self, factory):
        """factory(), and with timing on, also a profile of what it did."""
        if not self.enabled:
            return factory()
        import cProfile
        import io
        import pstats
        profiler = cProfile.Profile()
        profiler.enable()
        try:
            return factory()
        finally:
            profiler.disable()
            stream = io.StringIO()
            pstats.Stats(profiler, stream=stream).sort_stats("cumulative").print_stats(30)
            self.profile_text = stream.getvalue()

    def write(self) -> None:
        if not self.enabled:
            return
        lines = ["AlbumMaker start-up timing (seconds since app.py began to load; each line adds its own part)", ""]
        previous = 0.0
        for name, at in self.marks:
            lines.append(f"{at:8.3f}  +{at - previous:6.3f}  {name}")
            previous = at
        if self.profile_text:
            lines += ["", "Where building the main window spent its time (cProfile, top 30 by cumulative time;",
                      "this is slower than normal because profiling itself costs time):", "", self.profile_text]
        try:
            target = settings_path().parent / "albummaker-startup-timing.txt"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("\n".join(lines), encoding="utf-8")
        except OSError:
            pass


_startup = _StartupTimer()

from PySide6.QtCore import (QEvent, QItemSelectionModel, QLocale, QLockFile, QProcess, QProcessEnvironment, QSize,
                            QTimer, Qt, QUrl)
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontDatabase, QDoubleValidator, QIcon, QPalette,
                           QPixmap)
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QAbstractButton,
    QButtonGroup,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QCompleter,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
    QComboBox,
)

_startup.mark("PySide6 imported")

from .. import __version__
from .dialogs import PreparingDialog, ResultDialog
from .ffmpeg_check import FfmpegChecker
from .folders import FolderChecker, sort_trips_by_date
from .progress import RunProgress
from .commands import (
    build_command,
    ffmpeg_install_command,
    offline_assets_command,
    normalize_tz_offset,
    print_album_command,
    server_command,
)
from .settings import (LoadedSettings, absolute_folder, expand_user, SettingsError, default_settings,
                       load_settings_or_recover,
                       prepare_metadata_cache, prepare_tile_cache, save_settings, settings_path,
                       validate_settings, write_library_file)
from ..routeinfo import parse_route_info
from ..site_templates import DEFAULT_TEMPLATE, TEMPLATES
from ..content import CONTENT_FILENAME, ContentFileError, parse_content_file, print_choices
from ..print_formats import (BOOK_LINE, CHECK_LINE, MORE_LINE, PAGE_LINE, PHASE_LINE, SEARCH_LINE, TRIP_LINE, DEFAULT_FORMATS, PROVIDERS, album_format, formats_for_provider,
                             provider_makes_pdf)
from ..timezones import (known_timezones, remember_recent_zone, timezone_dropdown_groups,
                         timezone_label)
from ..offline import VENDOR_DIR, vendor_ready
from ..util import project_dir, read_resource_bytes

_startup.mark("AlbumMaker modules imported")

PROJECT_ROOT = project_dir()
ALBUM_ERROR_PREFIX = "AlbumMaker print album:"   # how the print album command starts its error
_THEME_PROPERTY = "albummakerTheme"          # set on the application once a theme is in place
_default_palette: Optional[QPalette] = None  # the platform's own palette, kept for the light theme

def _dark_palette() -> QPalette:
    """Palette for the dark theme, so widgets the stylesheet does not cover
    (e.g. the Qt file dialog's views and checkboxes) are dark too."""
    palette = QPalette()
    window, base, alt = QColor("#171b24"), QColor("#1b222e"), QColor("#202633")
    text, muted, accent = QColor("#e6eaf2"), QColor("#788296"), QColor("#354c73")
    for role, color in (
        (QPalette.ColorRole.Window, window),
        (QPalette.ColorRole.WindowText, text),
        (QPalette.ColorRole.Base, base),
        (QPalette.ColorRole.AlternateBase, alt),
        (QPalette.ColorRole.Text, text),
        (QPalette.ColorRole.Button, QColor("#252e3d")),
        (QPalette.ColorRole.ButtonText, text),
        (QPalette.ColorRole.ToolTipBase, alt),
        (QPalette.ColorRole.ToolTipText, text),
        (QPalette.ColorRole.Highlight, accent),
        (QPalette.ColorRole.HighlightedText, QColor("#ffffff")),
        (QPalette.ColorRole.PlaceholderText, muted),
        (QPalette.ColorRole.Link, QColor("#a9c2ff")),
    ):
        palette.setColor(role, color)
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.WindowText,
                 QPalette.ColorRole.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, muted)
    return palette


THEME_STYLES = {
    "light": """
        QWidget { color: #17243b; font-size: 13px; }
        QMainWindow, QDialog { background: #f3f6fb; }
        QWidget#mainRoot { background: #f3f6fb; }
        QWidget#scrollPage { background: transparent; }
        QScrollArea { background: transparent; border: 0; }
        QFrame#stepCard, QGroupBox, QTableWidget, QTabWidget::pane,
        QPlainTextEdit, QTextBrowser { background: #ffffff; border: 1px solid #dce4ef; border-radius: 12px; }
        QTabWidget::pane { background: #ffffff; border: 1px solid #dce4ef; border-radius: 10px; }
        QFrame#header { background: transparent; border: 0; }
        QFrame#serverLinks { background: #e8f4f1; border: 1px solid #cfe5df; border-radius: 10px; }
        QFrame#stepCard { border-radius: 14px; }
        QFrame#workflowChoice { background: #f8faff; border: 1px solid #e1e8f3; border-radius: 10px; }
        QGroupBox { margin-top: 12px; padding: 14px 12px 10px; font-weight: 600; }
        QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 5px; }
        QPushButton { background: #ffffff; border: 1px solid #d5deeb; border-radius: 8px;
            padding: 9px 14px; min-height: 18px; }
        QPushButton:hover { background: #edf3fd; border-color: #9bb6df; }
        QPushButton:disabled { color: #8a96a8; background: #edf0f5; }
        QPushButton#primary { color: #ffffff; background: #315fce; border-color: #315fce;
            font-weight: 650; padding: 11px 20px; }
        QPushButton#primary:hover { background: #254da9; }
        QPushButton#stop { color: #ffffff; background: #a63333; border-color: #a63333;
            font-weight: 650; }
        QPushButton#stop:hover { background: #872929; }
        QPushButton#serverLink { color: #ffffff; background: #237b68; border-color: #237b68;
            font-weight: 650; }
        QPushButton#serverLink:hover { background: #1b6657; }
        QPushButton#editorLink { color: #ffffff; background: #53627a; border-color: #53627a;
            font-weight: 650; }
        QPushButton#editorLink:hover { background: #3e4c62; }
        QPushButton#support { color: #b4325a; background: #fff3f6; border-color: #f2c4d2;
            font-weight: 650; }
        QPushButton#support:hover { background: #ffe4ec; border-color: #e58aa6; }
        QPushButton#kofi { color: #ffffff; background: #e0565b; border-color: #e0565b;
            font-weight: 650; padding: 11px 18px; }
        QPushButton#kofi:hover { background: #c94449; }
        QPushButton#sponsors { color: #ffffff; background: #8f3f97; border-color: #8f3f97;
            font-weight: 650; padding: 11px 18px; }
        QPushButton#sponsors:hover { background: #77327e; }
        QLabel#supportHeart { color: #e0565b; }
        QLineEdit, QSpinBox, QPlainTextEdit, QComboBox { background: #ffffff;
            border: 1px solid #cfd9e7; border-radius: 7px; padding: 7px;
            selection-background-color: #315fce; }
        QLineEdit:focus, QSpinBox:focus, QPlainTextEdit:focus, QComboBox:focus { border-color: #537ddd; }
        QTableWidget { gridline-color: #e6ebf2; alternate-background-color: #f7f9fc; }
        QHeaderView::section { background: #edf2f9; color: #33445f;
            border: 0; border-bottom: 1px solid #dce4ef; padding: 5px 8px; }
        QTableWidget::item:selected { background: #e7eefc; color: #173c88; }
        QTabBar::tab { background: #e9eef6; border-top-left-radius: 7px;
            border-top-right-radius: 7px; padding: 9px 14px; margin-right: 3px; }
        QTabBar::tab:selected { background: #ffffff; color: #234da8; font-weight: 600; }
        QRadioButton { spacing: 9px; }
        QCheckBox { spacing: 8px; }
        QScrollBar:vertical { width: 10px; background: transparent; margin: 0; }
        QScrollBar:horizontal { height: 10px; background: transparent; margin: 0; }
        QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
            background: #c4cfdf; border-radius: 4px; min-height: 24px; min-width: 24px; }
        QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
        QLabel#muted { color: #66748a; }
        QLabel#status { color: #315fce; font-weight: 600; }
        QLabel#readyTitle { color: #1b6657; font-size: 15px; font-weight: 700; }
        QLabel#statusIconBusy { font-size: 40px; }
        QLabel#statusIconOk, QLabel#statusIconError { color: #ffffff; border-radius: 32px;
            min-width: 64px; max-width: 64px; min-height: 64px; max-height: 64px;
            font-size: 34px; font-weight: 700; }
        QLabel#statusIconOk { background: #237b68; }
        QLabel#statusIconError { background: #a63333; }
        QLabel#statusHeading { font-size: 22px; font-weight: 700; }
        QLabel#statusHeadingOk { color: #1b6657; font-size: 22px; font-weight: 700; }
        QLabel#statusHeadingError { color: #a63333; font-size: 22px; font-weight: 700; }
        QLabel#statusNotice { color: #7a5200; background: #fff4d6; border: 1px solid #f0d58a;
            border-radius: 8px; padding: 6px 12px; font-weight: 650; }
        QLabel#statusDetail { font-size: 14px; }
        QLabel#addressBox { color: #1b6657; background: #e8f4f1; border: 1px solid #cfe5df;
            border-radius: 8px; padding: 10px 12px; font-size: 15px; font-weight: 650; }
        QProgressBar { background: #dfe6f1; border: 0; border-radius: 8px; }
        QProgressBar::chunk { background: #315fce; border-radius: 8px; }
        QLabel#stepNumber { color: #315fce; font-size: 12px; font-weight: 700; }
    """,
    "dark": """
        QWidget { color: #e6eaf2; font-size: 13px; }
        QMainWindow, QDialog { background: #171b24; }
        QWidget#mainRoot { background: #171b24; }
        QWidget#scrollPage { background: transparent; }
        QScrollArea { background: transparent; border: 0; }
        QFrame#header { background: transparent; border: 0; }
        QFrame#serverLinks { background: #202f32; border: 1px solid #34534e; border-radius: 10px; }
        QAbstractItemView { background: #1b222e; alternate-background-color: #202633;
            color: #e6eaf2; border: 1px solid #343e4f; outline: 0;
            selection-background-color: #354c73; selection-color: #ffffff; }
        QAbstractItemView::item:hover { background: #2a3447; }
        QAbstractItemView::item:selected { background: #354c73; color: #ffffff; }
        QAbstractItemView::item:disabled { color: #788296; }
        QComboBox QAbstractItemView { border: 1px solid #3a4659; }
        QToolButton { background: #252e3d; color: #e6eaf2; border: 1px solid #3a4659;
            border-radius: 6px; padding: 4px; }
        QToolButton:hover { background: #303d51; border-color: #637fa8; }
        QToolButton:pressed, QToolButton:checked { background: #354c73; }
        QToolButton:disabled { color: #788296; background: #202633; }
        QSplitter::handle { background: #343e4f; }
        QMenu { background: #202633; color: #e6eaf2; border: 1px solid #3a4659; padding: 4px; }
        QMenu::item { padding: 6px 22px; border-radius: 4px; }
        QMenu::item:selected { background: #354c73; color: #ffffff; }
        QMenu::item:disabled { color: #788296; }
        QMenu::separator { height: 1px; background: #343e4f; margin: 4px 6px; }
        QToolTip { background: #202633; color: #e6eaf2; border: 1px solid #3a4659; }
        QFileDialog QLabel { background: transparent; }
        QFrame#stepCard, QGroupBox, QTableWidget, QTabWidget::pane, QPlainTextEdit, QTextBrowser {
            background: #202633; border: 1px solid #343e4f; border-radius: 12px; }
        QTabWidget::pane { background: #202633; border: 1px solid #343e4f; border-radius: 10px; }
        QFrame#stepCard { border-radius: 14px; }
        QFrame#workflowChoice { background: #242c39; border: 1px solid #3a4659; border-radius: 10px; }
        QGroupBox { margin-top: 12px; padding: 14px 12px 10px; font-weight: 600; }
        QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 5px; }
        QPushButton { background: #252e3d; border: 1px solid #3a4659; border-radius: 8px;
            padding: 9px 14px; min-height: 18px; }
        QPushButton:hover { background: #303d51; border-color: #637fa8; }
        QPushButton:disabled { color: #788296; background: #202633; }
        QPushButton#primary { color: #ffffff; background: #4a78dc; border-color: #4a78dc;
            font-weight: 650; padding: 11px 20px; }
        QPushButton#primary:hover { background: #5b88ec; }
        QPushButton#stop { color: #ffffff; background: #a8444b; border-color: #a8444b;
            font-weight: 650; }
        QPushButton#stop:hover { background: #913941; }
        QPushButton#serverLink { color: #ffffff; background: #287c6c; border-color: #287c6c;
            font-weight: 650; }
        QPushButton#serverLink:hover { background: #32917e; }
        QPushButton#editorLink { color: #ffffff; background: #46556e; border-color: #46556e;
            font-weight: 650; }
        QPushButton#editorLink:hover { background: #566783; }
        QPushButton#support { color: #ff9db8; background: #33222b; border-color: #5c3343;
            font-weight: 650; }
        QPushButton#support:hover { background: #432a36; border-color: #a85b78; }
        QPushButton#kofi { color: #ffffff; background: #e0565b; border-color: #e0565b;
            font-weight: 650; padding: 11px 18px; }
        QPushButton#kofi:hover { background: #ec6a6f; }
        QPushButton#sponsors { color: #ffffff; background: #9d4ba6; border-color: #9d4ba6;
            font-weight: 650; padding: 11px 18px; }
        QPushButton#sponsors:hover { background: #b05cb9; }
        QLabel#supportHeart { color: #ff7b80; }
        QLineEdit, QSpinBox, QPlainTextEdit, QComboBox { background: #1b222e;
            border: 1px solid #3a4659; border-radius: 7px; padding: 7px;
            selection-background-color: #4a78dc; }
        QLineEdit:focus, QSpinBox:focus, QPlainTextEdit:focus, QComboBox:focus { border-color: #7699e2; }
        QTableWidget { gridline-color: #343e4f; alternate-background-color: #242c39; }
        QHeaderView::section { background: #293344; color: #e6eaf2;
            border: 0; border-bottom: 1px solid #343e4f; padding: 5px 8px; }
        QTableWidget::item:selected { background: #354c73; color: #ffffff; }
        QTabBar::tab { background: #252e3d; border-top-left-radius: 7px;
            border-top-right-radius: 7px; padding: 9px 14px; margin-right: 3px; }
        QTabBar::tab:selected { background: #202633; color: #a9c2ff; font-weight: 600; }
        QRadioButton { spacing: 9px; }
        QCheckBox { spacing: 8px; }
        QScrollBar:vertical { width: 10px; background: transparent; margin: 0; }
        QScrollBar:horizontal { height: 10px; background: transparent; margin: 0; }
        QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
            background: #48566c; border-radius: 4px; min-height: 24px; min-width: 24px; }
        QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
        QLabel#muted { color: #a2adbf; }
        QLabel#status { color: #a9c2ff; font-weight: 600; }
        QLabel#readyTitle { color: #7fe0c8; font-size: 15px; font-weight: 700; }
        QLabel#statusIconBusy { font-size: 40px; }
        QLabel#statusIconOk, QLabel#statusIconError { color: #ffffff; border-radius: 32px;
            min-width: 64px; max-width: 64px; min-height: 64px; max-height: 64px;
            font-size: 34px; font-weight: 700; }
        QLabel#statusIconOk { background: #287c6c; }
        QLabel#statusIconError { background: #a8444b; }
        QLabel#statusHeading { font-size: 22px; font-weight: 700; }
        QLabel#statusHeadingOk { color: #7fe0c8; font-size: 22px; font-weight: 700; }
        QLabel#statusHeadingError { color: #ff8f96; font-size: 22px; font-weight: 700; }
        QLabel#statusNotice { color: #ffd98a; background: #3a3220; border: 1px solid #6b5a2c;
            border-radius: 8px; padding: 6px 12px; font-weight: 650; }
        QLabel#statusDetail { font-size: 14px; }
        QLabel#addressBox { color: #7fe0c8; background: #202f32; border: 1px solid #34534e;
            border-radius: 8px; padding: 10px 12px; font-size: 15px; font-weight: 650; }
        QProgressBar { background: #2a3447; border: 0; border-radius: 8px; }
        QProgressBar::chunk { background: #4a78dc; border-radius: 8px; }
        QLabel#stepNumber { color: #a9c2ff; font-size: 12px; font-weight: 700; }
    """,
}


def apply_theme(theme: str) -> None:
    """Style the whole application as light or dark. A new style sheet restyles
    every widget that already exists, so main() calls this before the window is
    built; the window's own call afterwards then finds the theme in place and
    does nothing."""
    global _default_palette
    application = QApplication.instance()
    if application is None:
        return
    if _default_palette is None:
        _default_palette = QPalette(application.palette())   # before the dark palette replaces it
    if application.property(_THEME_PROPERTY) == theme:
        return
    application.setPalette(_dark_palette() if theme == "dark" else _default_palette)
    application.setStyleSheet(THEME_STYLES[theme])
    application.setProperty(_THEME_PROPERTY, theme)


@contextmanager
def _signals_blocked(*widgets: QWidget):
    """Silence the widgets' signals for a moment (and restore them as they were)."""
    previous = [(widget, widget.blockSignals(True)) for widget in widgets]
    try:
        yield
    finally:
        for widget, was_blocked in previous:
            widget.blockSignals(was_blocked)


HELP_HTML = """
<h2>AlbumMaker help</h2>
<p>Follow the three steps in the main window: add trip folders, choose whether to run a live server,
create a static site, or export a print album, then start. Your choices are saved automatically. Most people can use the
defaults; less common settings are under <b>Options</b>. The General tab applies to both workflows;
the Live server and Static site tabs apply only to their named workflow. The version number is shown
under the app name and at the bottom of this window; please include it when reporting a problem
(see <b>Reporting a problem</b> at the end). Step-by-step guides, in English and Dutch, are at
<a href="https://pajotsetrapper.github.io/AlbumMaker/guide/index.html">pajotsetrapper.github.io/AlbumMaker/guide</a>.</p>

<h3>Main window</h3>
<ul>
<li><b>Options:</b> opens the settings described below.</li>
<li><b>Help:</b> opens this window.</li>
<li><b>Install FFmpeg:</b> only shown while FFmpeg cannot be found; see <b>FFmpeg</b> below.</li>
<li><b>Status</b> (top right): what AlbumMaker is doing, such as <i>Ready</i>, <i>Server running</i>
or <i>Completed</i>.</li>
</ul>

<h3>Step 1: Choose your trip folders</h3>
<ul>
<li><b>Add folders:</b> choose one or more trip folders in the folder picker
(Ctrl/Command- or Shift-click to select several). Folders already in the list are skipped.
Each row is one trip.</li>
<li><b>Trip folder</b> column: the folder's name; hover over it to see the full path, or
<i>Folder not found</i> if it is missing.</li>
<li><b>Time zone</b> column: shows <b>Automatic</b> unless you chose a zone. Double-click it to search
by typing a region or city (such as <code>Paris</code>), or open the list, and choose a zone such as
<code>Europe/Paris</code>; clear the box to go back to Automatic. It is saved with the folder and handles
daylight-saving changes. Most trips should stay on Automatic: see <b>Time zones: do I need to set
one?</b> below.</li>
<li><b>Order:</b> once a live server or a static site has read your trips, the list is put in date
order, newest trip first, and stays that way the next time you start AlbumMaker. Trips that have not
been read yet, or have no dated photos, are listed last.</li>
<li><b>Remove:</b> removes the selected folders from the list; it never deletes photos or
generated files.</li>
</ul>

<h3>Step 2: Choose what to do</h3>
<ul>
<li><b>Live server:</b> scans your trips and serves the site to your web browser, where you can also
edit it (see <b>In the browser</b>). The server keeps running until you stop it or close AlbumMaker.
Its required setup is in Options &rarr; Live server.</li>
<li><b>Static site:</b> creates a standalone website folder you can copy, share or publish.
<b>Save site to</b> is the folder it is created in; <b>Browse&hellip;</b> chooses it. It does not
need the live-server setup. Its maps need the site to be served over http(s); see the note below.</li>
<li><b>Print album:</b> select exactly one trip row, choose an empty output folder, and export its
visible favourite photos, captions, day descriptions, route maps and covers. The album uses the
<b>Print design</b> you choose (Classic, Journal, Scrapbook or Cinema; by default the <b>Site
template</b>) as its print theme. Only photos marked as favorites (&#9733;) are
included; hidden photos and videos are left out. Choose a <b>Print service</b> and an
<b>Album format</b>; the formats are grouped by cover type (hardcover, softcover, layflat, spiral)
and run from small to large. If you already chose a print service, book and panorama setting for the
trip in the editor (the <b>Print album</b> panel next to the page counter), they are filled in when you
select the trip; you can still change them here for this export.
<ul>
<li>Services marked <b>(PDF)</b> (Fotofabriek and CEWE) get a print-ready interior PDF and a cover
PDF whose spine width is worked out from the final page count, besides the JPG pages in the
<code>pages</code> folder. Upload both PDFs for the same product. Fotofabriek's measurements are
those of its PDF uploader. CEWE's come from an archived 2020 CEWE template, and CEWE has not confirmed
that it accepts the PDFs directly, so check its current workflow before ordering. Fotofabriek
layflat (<i>vlakliggend</i>) books start on a left page, so their interior PDF has one extra blank
page at the start and one at the end.</li>
<li>Services without the mark (Albelli and smartphoto) get numbered JPG pages in the
<code>pages</code> folder, sized for the chosen format, and no PDF. Upload them in order to the
service's online editor, choose the same book size there, and choose the cover and binding in the
editor.</li>
<li>A <i>spiral</i> (ring) book has no spine, so no spine text is made. The rings cover part of the bound
edge, so check in the service's preview that nothing important sits close to it.</li>
</ul>
<b>Panoramas across two pages</b> sets how readily a wide panorama is printed over both pages of
a double page: <i>Never</i>, <i>Few</i>, <i>Some</i> or <i>Many</i>. The choice also limits how many
such double pages the album gets. A photo you marked <b>Spread</b> in the browser (see
<b>Editing</b>) always gets a double page, whatever this setting says. With <b>Let other photos share the
page of a highlighted photo</b> on (the default), a photo marked <b>Full page</b> or <b>Spread</b> stays
the highlight of its page but other photos may fill the space it leaves, so it need not be alone or centred;
it keeps most of its size and stays clearly the biggest photo. Turn it off to print every such photo alone.
A photo marked <b>Keep ordinary</b> never gets a page or a double page of its own, unless the pages around it
leave no other photo to share it; the export note lists such photos, and letting other photos share the page
of a highlighted photo often avoids it.
If the album has more pages than the book takes, AlbumMaker first tries again with fewer panorama
double pages. If that is not enough, the problem window says how many pages are too many and
offers to look for another book your album really fits in. This can take a few minutes: the status
line shows which book is being checked, and you can stop it at any time. After three minutes it asks
whether to keep searching; if you stop, the window still lists the ways to reduce the page count.
Each book found gets a
<b>Use &hellip;</b> button, which selects that book and exports again.
<b>Save album to</b> is the new or empty output folder; <b>Browse&hellip;</b> chooses it.
Besides the pages, covers and PDFs, the folder has <code>EXPORT-INFO.html</code>: the page count, the
spine width, what was added to meet the service's page rules, and a list of photos that would print
soft (below 200 DPI); the same warning appears in the Activity log. The route maps are
drawn from map data fetched while exporting, so an internet connection is needed for days with GPS
data (your photos are not uploaded). Albums can take
several minutes; if an export fails, its partly written folder is removed so you can use the same
folder again. Always check the service's own preview (crop, bleed and page count) before ordering.</li>
</ul>

<h3>Step 3: Run</h3>
<ul>
<li>The button says <b>Start live server</b>, <b>Create static site</b> or <b>Export print album</b>,
depending on Step 2. The text
next to it says what is still missing, if anything.</li>
<li>As soon as you start, a <b>Please wait</b> window appears and stays in front until your trips are
ready. It shows what is happening (and how far along it is, when that is known) and how long it has
taken. Large albums can take several minutes, especially the first time. Keep AlbumMaker open; the
<b>Cancel</b> button in that window stops everything.</li>
<li>When the live server is ready, the <b>Your trips are ready!</b> window shows the address of the site and,
when it is needed, the private editing link, with a button for each. The editing link is shown when
<b>Allow other devices on my network to connect</b> is on (it is how another device gets to edit) or when
<b>Only browsers with the editor link can edit (not this computer)</b> is on. Otherwise this computer
edits without a link and no link is shown. If <b>Allow other devices on my
network to connect</b> is on, the addresses use this computer's network address instead of
<code>127.0.0.1</code>, so you can type them on another computer or phone. Otherwise only this computer
can open the site, and the window says so.</li>
<li>When it is done, a <b>Your trips are ready!</b> (or <b>Your site is ready!</b>) window appears, and
the AlbumMaker icon in your taskbar or Dock flashes if the app is behind other windows. If something
went wrong you get a window saying so, and the Activity log has the details.</li>
<li>While a task runs, the button becomes <b>Cancel</b> (live server, while it is preparing),
<b>Stop server</b> (live server, once it is ready) or <b>Stop task</b> (anything
else, such as creating a site or downloading offline assets). Only one task runs at a time. With
<b>Export a print album</b> chosen, the button of a running live server reads <b>Stop server and export
album</b>: one click stops the server (your edits are already saved) and exports the album, and the
finished window offers <b>Start live server again</b>.</li>
<li>When the live server is ready, <b>Open trip site</b> opens it in your browser. When editing is
enabled and the link is needed (see above), <b>Open editing link (private)</b> opens the private editor
link, which lets any browser edit, for example on another computer. Do not share that link: it grants
editing access. It changes every time the server starts.</li>
<li><b>Show activity</b> / <b>Hide activity</b> shows or hides the Activity log: progress, errors, the
commands AlbumMaker runs, and server requests. It opens by itself when a task starts.</li>
</ul>

<h3>Time zones: do I need to set one?</h3>
<p><b>Usually not.</b> Leave a trip on <b>Automatic</b> and AlbumMaker works out the time difference
from your own files. It never guesses where a trip took place. Set a zone only in the cases listed at
the end of this section.</p>

<p><b>What a time zone changes.</b> The time shown on a photo is always the time the camera wrote into
it, which is the clock time where you were, whatever you choose here. A time zone matters in three
places only:</p>
<ul>
<li><b>Videos</b> that record their time only in UTC (world time), as many cameras, drones and some
phones do. A time zone turns that into your trip's local time.</li>
<li><b>Placing photos on a GPS track.</b> A GPX file records every point in UTC. To find where a photo
without a location was taken, AlbumMaker must know how far the camera's clock was from UTC. That
difference is the <i>UTC offset</i>, for example +2 hours in Paris in summer.</li>
<li><b>Which part of a GPS track belongs to which day</b>, because a day runs from local midnight to
local midnight.</li>
</ul>

<p><b>How Automatic finds the UTC offset.</b> For each photo it uses the first of these that applies:</p>
<ol>
<li><b>The file says.</b> Most phones and newer cameras store the offset inside every photo (or the GPS
clock time, which gives it away).</li>
<li><b>Other files from the same day say.</b> If most of that day's files state the same offset, a file
that does not state one gets it too.</li>
<li><b>You said.</b> The time zone chosen for the trip, or else the <b>Default video UTC offset</b>
(Options &rarr; General).</li>
<li><b>The rest of the trip says.</b> The offset that most of the trip's files state.</li>
<li>Otherwise the offset is <b>unknown</b>, and that photo cannot be placed on the GPS track. The
Activity log says so: <i>their time zone is unknown</i>.</li>
</ol>

<p><b>Videos</b> work a little differently. A video that stores its own local time (an iPhone video)
keeps it under Automatic. A video that stores only a UTC time is converted using the trip's time zone;
if there is none, the Default video UTC offset; if that is blank too, the UTC offset the trip's photos
state (that day's, or else the trip's most common one). Only when no photo states one is <b>this computer's
time zone</b> used, so if you then edit your photos in a different time zone from where you took them,
video times can be off by the difference. Choosing the trip's zone fixes that.</p>

<p><b>Set a zone for a trip when:</b></p>
<ul>
<li>you use a GPS track and your photos come from a camera that does not record a UTC offset (many
standalone cameras), and nothing else in the trip does. Automatic cannot know the offset then, so those
photos are not placed on the track and some days show no route. Choose the zone you were in.</li>
<li>your videos have only a UTC time and this computer is not in the trip's time zone.</li>
<li>you want every video shown in one consistent local time.</li>
</ul>

<p><b>Leave it on Automatic when</b> the trip crosses several time zones (flights, a road trip across
borders). Automatic follows what each file says, while a chosen zone is applied to every file that
does not say. Also, with a named zone, iPhone videos are shown in that zone's time instead of the
phone's own local time, which on a trip across zones makes them disagree with your photos.</p>

<p><b>Good to know.</b> A named zone follows daylight saving; the Default video UTC offset is a fixed
number of hours that never changes, and it applies to every video with a time, iPhone videos included. You
can change a trip's zone or the offset at any time: its videos are read again the next time you start
the server or build the site, and photos are not affected.</p>

<h3>Viewing a static site: maps need a web server</h3>
<p>Static sites load map tiles straight from OpenStreetMap. OpenStreetMap refuses tile requests that
carry no <code>Referer</code> header (its tile usage policy), and a browser sends none for a page opened
directly from disk (<code>file://</code>, for example by double-clicking <code>index.html</code>, or from a USB
drive). In that case the maps show "Access blocked" tiles or only the rough outline, while photos
and everything else still work. To get working maps:</p>
<ul>
<li><b>Publish the folder</b> on any web host (GitHub Pages, Netlify, your own server), so it is
opened through an <code>https://</code> address. Do not make the host send a
<code>Referrer-Policy: no-referrer</code> header.</li>
<li><b>Or test locally</b> by running <code>python -m http.server</code> inside the site folder and opening
<code>http://localhost:8000/</code>. OpenStreetMap may still reject <code>localhost</code>, so this is
only for testing.</li>
<li><b>Or use the live server</b>, which fetches and caches tiles itself, so it does not have this
limitation.</li>
</ul>
<p>OpenStreetMap's policy also expects light traffic. A heavily visited site should use a commercial
tile provider instead.</p>

<h3>Options &rarr; General</h3>
<p>These settings apply to both the live server and static sites.</p>
<ul>
<li><b>Appearance &rarr; Color theme:</b> dark or light, for this app only (it does not change the
sites you make). New installs start in dark.</li>
<li><b>Trip library page &rarr; Overview page title:</b> the heading and browser-tab title of the
page listing all trips. Defaults to <code>Trips</code>.</li>
<li><b>Trip library page &rarr; Site template:</b> the look of the static sites you create: Classic,
Journal, Scrapbook or Cinema. All four show the same content; only the layout and styling differ.
Defaults to Cinema (a setting saved earlier, such as Classic, is kept). The live server does not use
this setting: it shows the template picked in the <b>Template</b> menu at the bottom of the trip list
page and remembers it; until one is picked it uses Cinema. Everyone who opens the page sees the menu,
but it is only enabled for you (on this computer, or in a browser opened with the editor link), because
the choice applies to the whole site. On another device or phone it is greyed out until you open the
editor link there.</li>
<li><b>Video time handling &rarr; Default video UTC offset:</b> optional fixed fallback for videos in
trips whose time zone is Automatic. Enter hours east of UTC, such as <code>2</code> or
<code>-5.5</code>. A time zone chosen for a trip takes precedence. Leave blank to use automatic
handling.</li>
<li><b>Shared trip processing &rarr; Thumbnail size:</b> base thumbnail size in pixels (16&ndash;4096;
default 400).</li>
<li><b>Shared trip processing &rarr; Optional date range:</b> the first and last date (YYYY-MM-DD)
your files should fall between. Both dates are required, and the end must be on or after the start.
The same range is used for <b>every trip</b> in the list. Files outside it are treated as having a
suspicious date and are put under Unsorted. Leave both blank to use the normal date checks. Different
ranges per trip are only possible from the command line. Ignored (and greyed out) while
<b>Trust all captured dates</b> is on.</li>
<li><b>Shared import behavior:</b>
<ul>
<li><b>Keep exact duplicate files:</b> includes byte-identical copies that are otherwise
skipped.</li>
<li><b>Show Live Photo video clips separately:</b> lists paired clips as individual videos
instead of attaching them to their photos.</li>
<li><b>Trust all captured dates:</b> skips the suspicious-date checks; the optional date range is
ignored while this is on.</li>
<li><b>Ignore GPS tracks:</b> disables matching media to GPX tracks and drawing GPS routes.</li>
<li><b>Hide offline place names:</b> leaves out nearest-town names everywhere they appear: under
each day's date, on day and trip cards, in the photo details panel, and as suggested day titles
in the editor.</li>
<li><b>Show distance on maps</b>, <b>Show climbing on maps</b> and <b>Show descent on maps</b>
(all off by default): add a small label such as "12.4 km &middot; 450 m up &middot; 380 m down" to
each day's map, in the site and in the printed album. Climbing and descent need elevations in the
GPX track; without them only the distance is shown.</li>
</ul></li>
<li><b>Additional GPS tracks &rarr; GPX paths:</b> optional .gpx files or folders, one per line.
Tracks inside each trip folder are found automatically. Ignored (and greyed out) while
<b>Ignore GPS tracks</b> is on.</li>
</ul>

<h3>Options &rarr; Live server</h3>
<p>These settings only affect the live server.</p>
<p><b>One-time server setup.</b> The two cache folders are required and are created if needed.
Each has a <b>Browse&hellip;</b> button to choose it.</p>
<ul>
<li><b>Metadata cache folder:</b> stores a small JSON index per trip with each media file's size and
modification time plus metadata read from it, including capture date, GPS coordinates, dimensions,
camera details and video information. On a later server start, unchanged files can reuse these
results instead of being read again. It does not store photo or video copies. By default this is a
<code>metadata-cache</code> folder next to AlbumMaker's settings file.</li>
<li><b>Map tile cache folder:</b> stores map tiles as they are viewed, preventing repeat downloads
and allowing previously viewed map areas to work offline. By default this is a
<code>tile-cache</code> folder next to AlbumMaker's settings file.</li>
<li><b>Download offline assets</b> (<b>Refresh offline assets</b> once they are there): downloads local
copies of the map library and fonts, so those parts of the page work without internet. The
downloadable app already includes them and puts them in place on its first start; when running from
source, missing offline assets are downloaded automatically when you start the server (this needs an
internet connection). They are stored in <code>offline-assets</code> beside AlbumMaker's settings file.
Map backgrounds (tiles) are separate: they come from the map provider unless they are in the tile
cache. If the offline assets are available, static sites also include them; they are not required
for static sites.</li>
</ul>
<p><b>Live server options.</b></p>
<ul>
<li><b>Port:</b> local web-server port (1&ndash;65535; default 8000).</li>
<li><b>Image cache:</b> maximum memory for generated thumbnails and converted photos (16&ndash;65536 MB;
default 512 MB).</li>
<li><b>High-resolution thumbnail:</b> a larger preview used for large gallery tiles and trip cards on
high-pixel-density screens, so small thumbnails do not look soft when enlarged. It is measured by its
longest side in pixels. The live-server default is 2400 pixels, a good choice for Full HD and 4K displays;
the server creates these previews on demand. It must be larger than the thumbnail size. Larger images
need more processing and memory; Off disables them.</li>
<li><b>Allow other devices on my network to connect:</b> lets devices on the local network view the
site. Off by default. There is no password, so use it only on a trusted network. Other devices can
look but not edit, unless they open the editor link.</li>
<li><b>Disable all in-page editing:</b> prevents edits to captions, favorites, hidden photos,
covers, titles, descriptions, dates, places, camera clocks and photo order, and <b>Look for new photos</b>,
for everyone. Off by default.</li>
<li><b>Only browsers with the editor link can edit (not this computer):</b> editing is allowed only in a
browser opened with the private editor link (<b>Open editing link (private)</b>, also printed in
Activity), even on this computer. Off by default: this computer can always edit, and the editor link is
only for other devices (shown when <b>Allow other devices on my network to connect</b> is on). Turn it on
behind a reverse proxy or tunnel.</li>
<li><b>Show every request in the activity log:</b> adds all HTTP requests to Activity; otherwise only
errors and slow requests are shown. On by default in the desktop app.</li>
</ul>
<p><b>Maps and network (optional).</b></p>
<ul>
<li><b>Custom map URL:</b> an optional map-tile provider URL starting with <code>http://</code> or
<code>https://</code> and containing <code>{z}</code>, <code>{x}</code> and <code>{y}</code>. Blank by
default, which uses OpenStreetMap. Static sites always use OpenStreetMap.</li>
<li><b>Extra allowed host names:</b> additional host names the server may answer to, one per line.
Blank by default; use only for a trusted custom local DNS name.</li>
</ul>

<h3>Options &rarr; Static site</h3>
<p>These settings only affect static-site generation (<b>Static site media</b>).</p>
<ul>
<li><b>High-resolution thumbnail:</b> optional larger version for large gallery tiles and trip cards on
high-pixel-density screens, so small thumbnails do not look soft when enlarged. It is measured by its
longest side in pixels. 2400 pixels is a good choice for Full HD and 4K displays; Off is the default for
static sites, and any other value must be larger than the thumbnail size. Larger images
increase build time and site size.</li>
<li><b>Parallel workers:</b> number of files processed at the same time. Automatic, the default, uses
the available CPU cores.</li>
<li><b>Regenerate all static site media:</b> rebuilds every thumbnail and media copy instead of reusing
unchanged generated files. Off by default.</li>
</ul>

<h3>FFmpeg</h3>
<p>AlbumMaker uses FFmpeg, a separate program, to read video dates and locations and to make video
previews. AlbumMaker does not include FFmpeg. Without it, photos work normally, but videos have no date
(so they end up under Unsorted), no location and a plain placeholder instead of a preview. Once FFmpeg
is installed, the missing previews are made the next time you start the server or create the site.</p>
<ul>
<li><b>When AlbumMaker starts</b> and cannot find FFmpeg, it offers to install it. If your system has a
package manager AlbumMaker can use (<code>winget</code> on Windows, Homebrew on macOS and Linux), the
<b>Install FFmpeg</b> button there runs it and shows the progress in Activity. Otherwise the dialog
offers <b>Open download page</b> and <b>Copy command</b>.</li>
<li><b>Not now</b> asks again at the next start. <b>Don't ask again</b> stops the question at
startup; the <b>Install FFmpeg</b> button in the main window still works.</li>
<li>The <b>Install FFmpeg</b> button in the main window is only shown while FFmpeg is missing. It
disappears once FFmpeg is found, including when you installed it some other way (AlbumMaker checks
again when you switch back to its window).</li>
<li><b>Install it yourself</b> instead, then restart AlbumMaker:
<code>winget install Gyan.FFmpeg</code> (Windows), <code>brew install ffmpeg</code> (macOS),
<code>sudo apt install ffmpeg</code> (Debian/Ubuntu), <code>sudo dnf install ffmpeg-free</code>
(Fedora) or <code>sudo pacman -S ffmpeg</code> (Arch). Or download a build from
<a href="https://ffmpeg.org/download.html">ffmpeg.org</a> and copy both <code>ffmpeg</code> and
<code>ffprobe</code> into this folder: <code>@FFMPEG_DIR@</code></li>
</ul>
<p>FFmpeg is made by the FFmpeg project and licensed by them (LGPL or GPL, depending on the build).</p>

<h3>In the browser</h3>
<p>What you can do on the site itself. Editing needs the live server; everything else works on both
the live server and a static site.</p>
<ul>
<li><b>Pages:</b> the trip list, with a card per trip and a map of all trips; each trip's
homepage, with an overview map and a card per day; and a page per day with its map and photos. Click a map point or a card to open it. Files without a usable date are on the
<i>Unsorted</i> page.</li>
<li><b>Sizes:</b> the <b>Card size</b> and <b>Thumbnail size</b> controls (<b>S</b>, <b>M</b>, <b>L</b>,
<b>XL</b>) make cards and thumbnails bigger or smaller. The browser remembers each choice.</li>
<li><b>Slideshow:</b> click a photo to open it full-screen. <b>Play</b> (or Space) advances by itself;
the speed button next to it changes the time per photo. The <b>Live</b> button plays a Live Photo's
clip. The <b>Ken Burns</b> button (or <b>K</b>) adds a slow pan and zoom to each photo while the
slideshow plays. It is off by default, skips videos, stops when you zoom by hand and is remembered by
the browser.</li>
<li><b>Favorites:</b> once a photo is a favorite (&#9733;), a <b>&#9733; Favorites</b> button above the
thumbnails shows only the favorites, and the slideshow then steps through favorites only. Favorites
are the photos a print album is made from.</li>
<li><b>Locations:</b> each geotagged photo is a point on the maps, and <b>I</b> in the slideshow opens a
details panel with camera settings, the place, a small map of where it was taken, and a link to
download the original file. GPS tracks, if any, are drawn on the maps.</li>
<li><b>Link previews:</b> when a link to a trip or a day is pasted into a chat app such as WhatsApp,
iMessage, Telegram or Slack, the chat shows the title and dates and, from the live server, the cover
photo. A static site has no preview picture, because it cannot know where it will be published. For a
preview picture through a public name, the server must be reachable under that name (see <b>Extra
allowed host names</b>), and chat apps remember a link's preview for a while.</li>
<li><b>Routes:</b> a GPS track is cut at stray jumps and signal gaps, and a long hop between distant
places is drawn as two separate lines instead of one straight line across the map. A note about
this appears in Activity when it happens.</li>
<li><b>Links to one photo:</b> opening a photo adds <code>#p=&hellip;</code> to the address. Copy
the address to share a link that opens that photo; the browser's Back button closes the
viewer.</li>
</ul>
<p><b>Keyboard shortcuts.</b> On a day page: <b>&larr;</b> / <b>&rarr;</b> previous / next day,
<b>Esc</b> back to the trip homepage (it closes anything open first; on a trip's homepage it goes back
to the trip list). In the slideshow: <b>&larr;</b> / <b>&rarr;</b> previous / next photo, <b>Space</b>
play / pause, <b>+</b> / <b>-</b> / <b>0</b> zoom in / out / reset, <b>I</b> details panel, <b>F</b>
true full-screen, <b>K</b> Ken Burns on / off, <b>L</b> play a Live Photo's clip, <b>S</b> favorite, <b>P</b> full page, <b>D</b> spread, <b>N</b> keep ordinary (these four when editing), <b>Esc</b> close
the details panel, then the viewer. On a day page while editing, <b>Alt+&larr;</b> / <b>Alt+&rarr;</b> move the
selected photo one place earlier / later. Shortcuts are off while you type in a caption or title box.</p>
<p><b>Editing</b> (live server; on this computer, or in a browser opened with the editor link).
Changes are saved immediately to <code>trip_content.json</code> in the trip's photos folder.</p>
<ul>
<li><b>Day title and description:</b> <b>Edit title &amp; description</b> on a day page. A day without
a title offers its towns as a suggested title. <b>Preview as visitor</b> shows that page as others
see it.</li>
<li><b>Captions:</b> type in the caption box under a photo in the slideshow, then press Enter or click
away.</li>
<li><b>Favorite</b> (or <b>S</b>) marks a photo with &#9733;. On a day page, the &#9734; / &#9733; button on each thumbnail does the same without opening the photo.</li>
<li><b>Full page</b>, <b>Spread</b> and <b>Keep ordinary</b> (under the star of a favorite, or keys
<b>P</b>, <b>D</b> and <b>N</b> in the slideshow) tell the print album how to place the photo:
<b>Full page</b> makes it the highlight of a page, <b>Spread</b> of two facing pages (the fold runs through
it, and photos are never cropped); with <b>Let other photos share the page of a highlighted photo</b> on in
the <b>Print album</b> panel, smaller photos may fill the room it leaves, otherwise it is printed alone.
A spread starts on a left page; with <b>Reorder photos to avoid blank pages</b> on, up to two other photos from
the same day may swap places with it instead of leaving a blank page. Turn it off to keep the pages in time order.
<b>Keep ordinary</b> says the opposite: this photo never gets a page or a double page of its own and stays a
normal photo in the layout. A photo has only one of the three; clicking the active one clears it. They only
count while the photo is a visible favorite and never show on a static site. Small buttons next to the
<b>&#9733; Favorites</b> filter show how many photos carry each and show only those.</li>
<li><b>Set as cover</b> makes the photo that day's card on the trip homepage; <b>Set trip cover</b>
makes it the cover of the whole trip in the trip list.</li>
<li><b>Hide</b> / <b>Unhide:</b> hidden photos are never shown to visitors and are left out of a
static site entirely; you still see them, dimmed, so you can unhide them. Your files are never
changed or deleted.</li>
<li><b>A camera whose clock was wrong:</b> open one of its photos, press <b>I</b> (<b>Info</b>), type under
<b>Correct</b> when it was really taken (a phone photo of the same moment tells you), and click
<b>Shift all photos from &hellip;</b>. Every photo from that camera (same make and model) moves by the same
amount. <b>Camera clocks</b> on the trip's homepage lists the cameras and their corrections.</li>
<li><b>One photo's date or place:</b> under <b>Correct</b>, <b>Set for this photo</b> gives it another date and
time (also a photo on the Unsorted page), and <b>Set on the map</b> lets you click where it was taken.</li>
<li><b>Order of a day's photos:</b> drag a thumbnail onto another (or <b>Alt+&larr;</b> / <b>Alt+&rarr;</b>).
The order is used on the site and in the print album; <b>Back to time order</b> undoes it.</li>
<li><b>Look for new photos</b> on the trip's homepage reads the folder again, so photos and GPX tracks
you added show up without restarting the server.</li>
</ul>
<p><b>Trip title and subtitle:</b> use <b>Edit title &amp; subtitle</b> on the trip's homepage. They
are stored, together with the day texts, captions, favorites, hidden photos, covers and corrections, in
<code>trip_content.json</code> in the trip's photos folder. A new file starts with the folder's name
as the title. You can also edit the <code>"title"</code> and <code>"subtitle"</code> lines with a text
editor, then refresh the live page or create the static site again.</p>

<h3>Only from the command line</h3>
<p>The app covers the common settings. These need the command-line scripts (see the README):</p>
<ul>
<li>Serving or building one trip folder on its own, without the trip list page (<code>-i</code>).</li>
<li>A different <code>trip_content.json</code> file (<code>-c</code> / <code>--content</code>).</li>
<li>One time zone for every trip at once (<code>--timezone</code>); in the app, choose it per trip.</li>
<li>Per-trip settings in a trip list (<code>--library</code>): the name a trip gets in web addresses,
and per-trip date ranges, UTC offsets, GPX tracks or import options.</li>
<li>Print album extras: <code>--cover-only</code> redoes only the cover for the same album (quick, for
example when the page count is final), <code>--min-dpi</code> changes the soft-photo warning limit, and
<code>python -m albummaker album --help</code> lists the rest.</li>
<li>The credit shown on the maps when you use a <b>Custom map URL</b> (<code>--tile-attribution</code>);
without it the maps credit the tile server's host name.</li>
</ul>

<h3>Settings file</h3>
<p>Your settings are saved automatically in <code>@SETTINGS_PATH@</code>. If that file is damaged,
AlbumMaker starts with the default settings, renames the damaged file to
<code>settings.json.bad-</code><i>date-time</i> in the same folder, and tells you what was wrong.</p>

<h3>Reporting a problem</h3>
<p>Report problems and suggestions at
<a href="https://github.com/pajotsetrapper/AlbumMaker/issues">github.com/pajotsetrapper/AlbumMaker/issues</a>.
Please include the version line at the bottom of this window and, if possible, the messages from
Activity. The packaged app also saves unexpected errors to <code>albummaker-gui-error.log</code> next to
the settings file.</p>

<h3>Supporting AlbumMaker</h3>
<p>AlbumMaker is free for noncommercial use. If you enjoy it, <b>♥ Support</b> in the top-right
corner opens a small window with two ways to donate: <b>☕ Buy me a coffee on Ko-fi</b>
(a one-off donation, no account needed) and <b>♥ Sponsor on GitHub</b> (one-off or monthly,
with your GitHub account). You can also go straight to
<a href="https://ko-fi.com/pietercoppens">ko-fi.com/pietercoppens</a> or
<a href="https://github.com/sponsors/pajotsetrapper">github.com/sponsors/pajotsetrapper</a>.
Donations are voluntary: they don't buy features, support or a commercial license, and
AlbumMaker works the same either way. The app never asks on its own.</p>

<h3>License</h3>
<p>AlbumMaker is licensed under the PolyForm Noncommercial License 1.0.0. It uses Qt (LGPL-3.0) and
other third-party software, which keep their own licenses. See the <code>LICENSE</code> and
<code>THIRD_PARTY_NOTICES</code> files next to the app in the download, or in the
<a href="https://github.com/pajotsetrapper/AlbumMaker">source repository</a>.</p>
"""


def _help_html() -> str:
    """HELP_HTML with this computer's folders filled in."""
    from ..ffmpeg_setup import user_tool_dir
    return (HELP_HTML
            .replace("@FFMPEG_DIR@", _escape_html(str(user_tool_dir())))
            .replace("@SETTINGS_PATH@", _escape_html(str(settings_path()))))


def _label(text: str, object_name: Optional[str] = None) -> QLabel:
    label = QLabel(text)
    if object_name:
        label.setObjectName(object_name)
    return label


LICENSE_TEXT = (
    "Licensed under PolyForm Noncommercial 1.0.0. Uses Qt (LGPL-3.0) and other "
    "third-party software; see THIRD_PARTY_NOTICES."
)


KOFI_URL = "https://ko-fi.com/pietercoppens"
GITHUB_SPONSORS_URL = "https://github.com/sponsors/pajotsetrapper"
SUPPORT_TEXT = (
    "AlbumMaker is made in spare time and is free for personal and other "
    "noncommercial use. If it helped you turn your trips into something you "
    "enjoy looking back on, you can say thanks with a small donation. It keeps "
    "the project going: time for new features, fixes and testing on every platform."
)
SUPPORT_FINE_PRINT = (
    "Donations are voluntary and always welcome, but they don't buy features, "
    "support or a commercial license. AlbumMaker works the same either way."
)


def _about_text() -> str:
    """The app version and what it runs on (handy in bug reports), then the license."""
    try:
        import PySide6
        qt = f"PySide6 {PySide6.__version__}"
    except Exception:  # pragma: no cover
        qt = "PySide6"
    return (f"AlbumMaker {__version__} \u00b7 Python {platform.python_version()} \u00b7 "
            f"{qt} \u00b7 {platform.platform()}\n{LICENSE_TEXT}")


# How a kind of background task is written in the status line and Activity,
# where it differs from the kind string itself (which the code compares against).
TASK_LABELS = {"ffmpeg setup": "FFmpeg setup"}


def _task_label(kind: str) -> str:
    """The task's name in the middle of a sentence."""
    return TASK_LABELS.get(kind, kind)


def _task_name(kind: str) -> str:
    """The task's name at the start of a sentence."""
    label = _task_label(kind)
    return label[:1].upper() + label[1:]


def _group(title: str) -> tuple[QGroupBox, QFormLayout]:
    box = QGroupBox(title)
    form = QFormLayout(box)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    form.setHorizontalSpacing(16)
    form.setVerticalSpacing(10)
    return box, form


def _scroll_page(*widgets: QWidget) -> QScrollArea:
    page = QWidget()
    page.setObjectName("scrollPage")
    layout = QVBoxLayout(page)
    layout.setContentsMargins(14, 14, 14, 14)
    layout.setSpacing(12)
    for widget in widgets:
        layout.addWidget(widget)
    layout.addStretch(1)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setWidget(page)
    return scroll


_icon_cache: Optional[QIcon] = None


def _application_icon() -> QIcon:
    """Decoded once: the application and the window both use it."""
    global _icon_cache
    if _icon_cache is None:
        image = QPixmap()
        if not image.loadFromData(read_resource_bytes("gui", "assets", "albummaker.ico")):
            raise RuntimeError("The AlbumMaker application icon could not be loaded.")
        _icon_cache = QIcon(image)
    return _icon_cache


class _VersionLabel(QLabel):
    """The version label. Its tooltip (version, Python, Qt and OS, handy in bug reports) is worked out
    when it is first wanted, because asking the OS for its version at start-up is slow on Windows."""

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.ToolTip and not self.toolTip():
            self.setToolTip(_about_text())
        return super().event(event)


def _taskkill_path() -> str:
    """Windows' taskkill by its full path: a bare name is looked up in the current and
    the app's own folder first, where another program of that name could be."""
    return os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32", "taskkill.exe")


def _kill_quietly(process: QProcess) -> None:
    """Kill `process` if it still runs; nothing if it ended (and was deleted) meanwhile."""
    try:
        if process.state() != QProcess.ProcessState.NotRunning:
            process.kill()
    except RuntimeError:        # the QProcess was already deleted
        pass


def _start_in_own_session(process: QProcess) -> bool:
    """On macOS and Linux, start the task as the leader of a new session (and so
    of its own process group), so stopping it can signal everything it started:
    the packaged helper is a PyInstaller launcher plus the real program, and a
    build runs worker processes. Needs PySide6 6.7 or later; returns False if
    that is not available, and the task then starts as before."""
    if sys.platform == "win32":
        return False
    flags = getattr(QProcess, "UnixProcessFlag", None)
    flag = getattr(flags, "CreateNewSession", None)
    if flag is None or not hasattr(process, "setUnixProcessParameters"):
        return False
    try:
        process.setUnixProcessParameters(flag)
    except (TypeError, ValueError, RuntimeError):  # pragma: no cover - older bindings
        return False
    return True


def _single_instance_lock() -> Optional[QLockFile]:
    """A lock held while this window is open, or None when another AlbumMaker window
    holds it: two windows would each save their own settings over the other's. A lock
    left behind by a crashed AlbumMaker is noticed (its process is gone) and taken over.
    ALBUMMAKER_ALLOW_SECOND_INSTANCE=1 skips the check (tests, troubleshooting)."""
    if os.environ.get("ALBUMMAKER_ALLOW_SECOND_INSTANCE") == "1":
        return QLockFile(os.devnull)     # never locked: unlock() does nothing
    folder = settings_path().parent
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError:
        return QLockFile(os.devnull)     # nowhere to keep a lock: don't stop the app starting
    lock = QLockFile(str(folder / "albummaker-gui.lock"))
    lock.setStaleLockTime(0)             # stale only when its process is gone, not after a while
    if lock.tryLock(200):
        return lock
    if lock.error() != QLockFile.LockError.LockFailedError:
        return QLockFile(os.devnull)     # the lock file can't be written (permissions): carry on
    return None


def settings_recovery_message(loaded: LoadedSettings) -> str:
    """What to tell the user when the settings file could not be used."""
    text = (
        "AlbumMaker could not use its settings file, so it started with the default "
        f"settings.\n\nWhat was wrong:\n{loaded.problem}\n\n"
    )
    if loaded.moved_to is not None:
        return text + (
            f"The old file was moved to:\n{loaded.moved_to}\n\n"
            "Your trip folders and other choices are still in that file; open it in a text "
            "editor if you want to copy them back. New settings are saved as usual."
        )
    return text + (
        f"The old file could not be moved aside ({loaded.move_error}), so it was left "
        f"unchanged at:\n{loaded.path}\n\n"
        "To avoid overwriting it, changes you make now will not be saved. Move, fix or "
        "delete that file, then restart AlbumMaker."
    )


ZONE_ROLE = Qt.ItemDataRole.UserRole      # the trip's IANA zone name ("" = Automatic), kept on the Time zone cell


def _zone_tooltip(zone_name: str) -> str:
    text = ("Double-click to change this trip's time zone. Automatic uses what the photos and "
            "videos themselves say; see Help \u2192 Time zones.")
    return f"{text}\nTime zone: {zone_name}" if zone_name else text


class _TripTable(QTableWidget):
    """The trip list asks for little height (about three rows): it still grows when the window
    does, and the rest of the page then fits without scrolling."""

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        return QSize(hint.width(), min(hint.height(), 140))


class TimeZoneDelegate(QStyledItemDelegate):
    """The Time zone column is plain text. The searchable list of zones is built only
    when someone edits a cell, so a long trip list costs nothing at start-up (a combo
    box with ~500 entries in every row used to).

    The list has three groups, split by separators: Automatic; this computer's zone,
    the recently used zones and UTC; then every other zone from A to Z. Each zone is
    listed once. `recent_zones` returns the recently used zone names, and
    `remember_zone` is told each zone that is picked."""

    def __init__(self, parent=None, recent_zones=None, remember_zone=None):
        super().__init__(parent)
        self._recent_zones = recent_zones or (lambda: [])
        self._remember_zone = remember_zone or (lambda zone_name: None)

    def createEditor(self, parent, option, index):
        combo = QComboBox(parent)
        combo.setEditable(True)
        combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        for group in timezone_dropdown_groups(index.data(ZONE_ROLE) or "", self._recent_zones()):
            if combo.count():
                combo.insertSeparator(combo.count())
            for label, zone_name in group:
                combo.addItem(label, zone_name)
                if zone_name:                      # hovering a row shows the IANA name
                    combo.setItemData(combo.count() - 1, zone_name, Qt.ItemDataRole.ToolTipRole)
        combo.setMaxVisibleItems(20)
        combo.lineEdit().setPlaceholderText("Search by city or region")
        completer = QCompleter(combo.model(), combo)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        combo.setCompleter(completer)
        combo.setToolTip(
            "Search by typing a city or region, or open the list. This computer's zone and the "
            "zones you used recently are at the top. UTC offsets are today's and change with "
            "daylight saving time. Automatic does not infer a trip location."
        )
        # choosing from the list or the suggestions is final; typing is final on Enter
        combo.activated.connect(lambda *_args, editor=combo: self._finish(editor))
        return combo

    def _finish(self, editor) -> None:
        self.commitData.emit(editor)
        self.closeEditor.emit(editor, QStyledItemDelegate.EndEditHint.NoHint)

    def setEditorData(self, editor, index) -> None:
        found = editor.findData(index.data(ZONE_ROLE) or "")
        editor.setCurrentIndex(found if found >= 0 else 0)

    @staticmethod
    def _zone_for_text(editor, text: str) -> Optional[str]:
        """The zone that typed `text` names, or None. It may be a row's label in any case
        (also without a suffix such as "· this computer"), a zone name such as
        Asia/Bangkok, or just a city such as "brussels" when only one zone has it."""
        folded = text.casefold()
        cities = set()
        for row in range(editor.count()):
            zone = editor.itemData(row)
            if zone is None:
                continue                                # a separator
            if folded == editor.itemText(row).casefold():
                return zone or ""
            if zone and folded in (timezone_label(zone).casefold(), zone.casefold()):
                return zone
            if zone and folded == zone.rsplit("/", 1)[-1].replace("_", " ").casefold():
                cities.add(zone)
        if len(cities) == 1:
            return cities.pop()
        if text in known_timezones():                   # a full name the list leaves out
            return text
        return None

    def setModelData(self, editor, model, index) -> None:
        text = editor.currentText().strip()
        if not text:
            zone = ""                                   # cleared: back to Automatic
        else:
            zone = self._zone_for_text(editor, text)
            if zone is None:
                return                                  # not a zone: the cell keeps what it had
        if zone and zone != (index.data(ZONE_ROLE) or ""):
            self._remember_zone(zone)                   # only a real change counts as "recent"
        model.setData(index, zone, ZONE_ROLE)
        model.setData(index, timezone_label(zone), Qt.ItemDataRole.DisplayRole)
        model.setData(index, _zone_tooltip(zone), Qt.ItemDataRole.ToolTipRole)


class MainWindow(QMainWindow):
    def __init__(self, settings: dict, save_blocked_reason: str = ""):
        super().__init__()
        self.settings = settings
        self._recent_zones = list(settings.get("recent_time_zones", []))
        # Set when a damaged settings file could not be moved aside: saving would
        # overwrite it, so settings are kept in memory only.
        self._save_blocked_reason = save_blocked_reason
        self._startup_settings = validate_settings(settings)
        self._process: Optional[QProcess] = None
        self._process_group = False
        self._process_kind = ""
        self._log_remainder = ""
        self._output_decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        self._offline_asset_error = ""
        self._pending_server_start = False
        self._server_ready = False
        self._server_url = ""
        self._editor_url = ""
        self._server_lan = False            # the running server accepts other devices (--lan)
        self._server_port = ""              # ... and the port it was started on
        self._server_editor_link_only = False   # ... and only editor-link browsers can edit (--editor-link-only)
        self._stopping = False
        self._album_after_stop = False           # stop the server, then export the print album
        self._library_paths: list = []           # the trips of the library file last written, in order
        self._trip_dates: dict = {}              # trip folder -> its first day, as read by a task
        self._album_after_server = False         # this export followed a server: offer to start it again
        self._search_offered = False             # the album did not fit and no other book was searched
        self._searched_books = False             # this export already searched other books
        self._suggested_books: list[tuple] = []   # (service, format, pages, panoramas) that fit
        self._trip_print_seen: dict[str, dict] = {}   # the saved print choice last read, per trip file
        self._collecting_problem = False   # inside the print album's multi-line error
        self._last_problem = ""            # the last "! ..." line the task printed, for the problem pop-up
        self._progress: Optional[RunProgress] = None       # what the running task says it is doing
        self._preparing: Optional[PreparingDialog] = None  # the "please wait" pop-up (made on first use)
        self._result_dialog: Optional[ResultDialog] = None # the "ready" / "problem" pop-up
        self._graceful_stop = False      # the running task stops by itself when its input is closed
        self._build_folder = ""          # where the last static site was built (a complete path)
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(500)
        self._save_timer.timeout.connect(self._save_from_ui)
        # Folders are checked for existence in the background (a sleeping NAS can take
        # seconds to answer); the answers are applied here as they arrive.
        self._folder_checker = FolderChecker()
        self._folder_timer = QTimer(self)
        self._folder_timer.setInterval(150)
        self._folder_timer.timeout.connect(self._apply_folder_results)
        # Whether FFmpeg is missing is looked up in the background too, after the window shows.
        self._ffmpeg_checker = FfmpegChecker()
        self._ffmpeg_timer = QTimer(self)
        self._ffmpeg_timer.setInterval(100)
        self._ffmpeg_timer.timeout.connect(self._apply_ffmpeg_result)
        self._offer_ffmpeg_when_known = False

        self.setWindowTitle(f"AlbumMaker {__version__}")
        self.setWindowIcon(_application_icon())
        self.setMinimumSize(680, 580)
        self.resize(920, 820)
        _startup.mark("MainWindow: fields set")
        self._build_ui()
        _startup.mark("MainWindow: widgets built (_build_ui)")
        self._load_ui()
        _startup.mark("MainWindow: settings loaded into widgets (_load_ui)")
        self._connect_persistence()
        self._apply_theme()
        self._update_actions()
        _startup.mark("MainWindow: connected and status updated")
        if save_blocked_reason:
            self.status_label.setText("Settings are not being saved")
            self.status_label.setToolTip(
                "The damaged settings file could not be moved aside, so it is not overwritten: "
                + save_blocked_reason
            )

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("mainRoot")
        outer = QVBoxLayout(root)
        outer.setContentsMargins(28, 16, 28, 12)
        outer.setSpacing(10)

        header = QFrame()
        header.setObjectName("header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 4)
        title_block = QVBoxLayout()
        title = _label("AlbumMaker")
        title.setFont(QFont(title.font().family(), 21, QFont.Weight.Bold))
        title_block.addWidget(title)
        title_block.addWidget(_label("A simple way to turn your trips into photo stories and print albums.", "muted"))
        version_label = _VersionLabel(f"Version {__version__}")
        version_label.setObjectName("muted")
        title_block.addWidget(version_label)
        header_layout.addLayout(title_block)
        header_layout.addStretch(1)
        self.options_button = QPushButton("Options")
        self.options_button.setToolTip("Change appearance and advanced settings.")
        self.options_button.clicked.connect(lambda: self.options_dialog.exec())
        header_layout.addWidget(self.options_button)
        help_button = QPushButton("Help")
        help_button.setToolTip("Read plain-language help for the workflows and settings.")
        help_button.clicked.connect(self._show_help)
        header_layout.addWidget(help_button)
        self.ffmpeg_button = QPushButton("Install FFmpeg")
        self.ffmpeg_button.setToolTip(
            "Install FFmpeg, the separate program AlbumMaker uses for video dates and previews."
        )
        self.ffmpeg_button.clicked.connect(lambda: self._offer_ffmpeg_install(force=True))
        header_layout.addWidget(self.ffmpeg_button)
        self.ffmpeg_button.setVisible(False)     # shown if the check, once the window is up, finds FFmpeg missing
        self.support_button = QPushButton("\u2665 Support")
        self.support_button.setObjectName("support")
        self.support_button.setToolTip(
            "Like AlbumMaker? Support its development with a donation on Ko-fi or GitHub Sponsors."
        )
        self.support_button.clicked.connect(self._show_support)
        header_layout.addWidget(self.support_button)
        self.status_label = _label("Ready", "status")
        header_layout.addWidget(self.status_label)
        outer.addWidget(header)

        self.server_links = QFrame()
        self.server_links.setObjectName("serverLinks")
        links_layout = QHBoxLayout(self.server_links)
        links_layout.setContentsMargins(12, 8, 12, 8)
        links_layout.addWidget(_label("\u2714  READY \u2013 your trips are online", "readyTitle"))
        links_layout.addStretch(1)
        self.site_link_button = QPushButton("Open trip site")
        self.site_link_button.setObjectName("serverLink")
        self.site_link_button.setToolTip("Open the running trip site in your web browser.")
        self.site_link_button.clicked.connect(lambda: self._open_server_link(self._server_url))
        links_layout.addWidget(self.site_link_button)
        self.editor_link_button = QPushButton("Open editing link (private)")
        self.editor_link_button.setObjectName("editorLink")
        self.editor_link_button.setToolTip(
            "Open the private editing link. Do not share it; it grants editing access."
        )
        self.editor_link_button.clicked.connect(lambda: self._open_server_link(self._editor_url))
        self.editor_link_button.setVisible(False)
        links_layout.addWidget(self.editor_link_button)
        self.server_links.setVisible(False)
        outer.addWidget(self.server_links)

        outer.addWidget(self._build_library_panel(), 1)
        outer.addWidget(self._build_workflow_panel())
        # Step 3 (the Run / Export button), the Activity button and the Activity box are not part
        # of the scrolling page: they stay pinned below it, in that order, so the button is
        # visible whatever the window size or workflow.
        run_panel = self._build_run_panel()

        self.activity_toggle = QPushButton("Show activity")
        self.activity_toggle.setToolTip("Show or hide progress, errors, and server activity.")
        self.activity_toggle.setCheckable(True)
        self.activity_toggle.toggled.connect(self._toggle_activity)
        self.activity_box = QGroupBox("Activity")
        activity_layout = QVBoxLayout(self.activity_box)
        activity_layout.setContentsMargins(12, 12, 12, 12)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(3000)
        self.log_view.setPlaceholderText(
            "Server requests, build progress and errors will appear here."
        )
        self.log_view.setToolTip("Read-only progress, error, and server activity messages.")
        # The platform's own fixed-width font. (A family called "monospace" does not exist on Windows;
        # asking for it made Qt search all fonts for a substitute: about 100 ms at every start.)
        log_font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        log_font.setPointSize(10)
        self.log_view.setFont(log_font)
        self.log_view.setMaximumHeight(150)
        activity_layout.addWidget(self.log_view)
        self.activity_box.setVisible(False)
        scroll = QScrollArea()
        scroll.setObjectName("mainScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(root)
        self._main_scroll = scroll
        central = QWidget()
        central.setObjectName("mainRoot")      # the same background as the page, so no seam shows
        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)
        central_layout.addWidget(scroll, 1)
        run_holder = QWidget()                 # (the margins match those of the page above)
        run_holder_layout = QVBoxLayout(run_holder)
        run_holder_layout.setContentsMargins(28, 4, 28, 10)
        run_holder_layout.setSpacing(10)
        run_holder_layout.addWidget(run_panel)
        run_holder_layout.addWidget(self.activity_toggle, 0, Qt.AlignmentFlag.AlignLeft)
        run_holder_layout.addWidget(self.activity_box)
        central_layout.addWidget(run_holder, 0)
        self._run_holder_layout = run_holder_layout
        scroll.viewport().installEventFilter(self)   # see eventFilter: keeps the right edges aligned
        self.setCentralWidget(central)

        _startup.mark("MainWindow: main page built")
        self._build_options_dialog()
        _startup.mark("MainWindow: Options dialog built")
        for button in self.findChildren(QAbstractButton):
            if not button.toolTip():
                button.setToolTip(button.text().replace("&", "") or "Activate this control.")
        self.run_button.clicked.connect(self._handle_run_button)
        self.offline_button.clicked.connect(self._fetch_offline_assets)
        self.index_cache.textChanged.connect(self._update_server_setup)
        self.tile_cache.textChanged.connect(self._update_server_setup)

    def eventFilter(self, watched, event) -> bool:
        # The page above is narrower by the width of its scrollbar while that is showing; give the
        # pinned Step 3 card the same extra right margin, so the right edges of all cards line up.
        if (event.type() == QEvent.Type.Resize and hasattr(self, "_main_scroll")
                and watched is self._main_scroll.viewport()):
            extra = max(0, self._main_scroll.width() - self._main_scroll.viewport().width())
            margins = self._run_holder_layout.contentsMargins()
            if margins.right() != 28 + extra:
                self._run_holder_layout.setContentsMargins(
                    margins.left(), margins.top(), 28 + extra, margins.bottom())
        return super().eventFilter(watched, event)

    def _build_library_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("stepCard")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        layout.addWidget(_label("STEP 1  ·  Choose your trip folders", "stepNumber"))
        layout.addWidget(_label("Add one or more photo folders. Automatic time zone suits most trips; "
                                "double-click a trip's time zone to set one.", "muted"))
        self.trip_table = _TripTable(0, 2)
        self.trip_table.setHorizontalHeaderLabels(["Trip folder", "Time zone"])
        self.trip_table.setToolTip(
            "Each row is one trip. Double-click its time zone in the second column to change it."
        )
        self.trip_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.trip_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.trip_table.setItemDelegateForColumn(1, TimeZoneDelegate(
            self.trip_table, recent_zones=lambda: self._recent_zones,
            remember_zone=self._remember_time_zone))
        self.trip_table.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.SelectedClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
        )   # (only the Time zone cells are editable)
        self.trip_table.setAlternatingRowColors(True)
        self.trip_table.verticalHeader().setVisible(False)
        header = self.trip_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.trip_table.setColumnWidth(1, 300)
        self.trip_table.setMinimumHeight(120)
        self.trip_table.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        layout.addWidget(self.trip_table, 1)

        buttons = QHBoxLayout()
        self.add_trip_button = QPushButton("Add folders")
        self.add_trip_button.setToolTip("Add one or more trip folders to the library.")
        self.remove_trip_button = QPushButton("Remove")
        self.remove_trip_button.setToolTip("Remove the selected folders from the library; files are not deleted.")
        self.trip_count = _label("0 folders", "muted")
        buttons.addWidget(self.add_trip_button)
        buttons.addWidget(self.remove_trip_button)
        buttons.addStretch(1)
        buttons.addWidget(self.trip_count)
        layout.addLayout(buttons)

        self.add_trip_button.clicked.connect(self._add_trip)
        self.remove_trip_button.clicked.connect(self._remove_trips)
        self.trip_table.itemSelectionChanged.connect(self._update_trip_selection)
        return panel

    def _build_workflow_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("stepCard")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        layout.addWidget(_label("STEP 2  ·  Choose what to do", "stepNumber"))

        choices = QHBoxLayout()
        choices.setSpacing(12)
        self.workflow_group = QButtonGroup(self)
        self.live_radio = QRadioButton("Run a live server")
        self.live_radio.setToolTip("Open and browse your trips in a web browser on this computer.")
        self.site_radio = QRadioButton("Create a static site")
        self.site_radio.setToolTip("Create a standalone website folder that you can share or copy.")
        self.album_radio = QRadioButton("Export a print album")
        self.album_radio.setToolTip("Export one selected trip's favourites as themed print pages and PDFs.")
        for radio, title, description in (
            (self.live_radio, "Live server", "Browse your trips now; keep AlbumMaker running."),
            (self.site_radio, "Static site", "Create a folder you can share or publish."),
            (self.album_radio, "Print album", "Create print pages from one trip's favourites."),
        ):
            card = QFrame()
            card.setObjectName("workflowChoice")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(14, 12, 14, 12)
            radio.setText(title)
            self.workflow_group.addButton(radio)
            card_layout.addWidget(radio)
            description_label = _label(description, "muted")
            description_label.setWordWrap(True)
            card_layout.addWidget(description_label)
            choices.addWidget(card, 1)
        self.live_radio.setChecked(True)
        layout.addLayout(choices)

        self.output_row = QWidget()
        output_layout = QHBoxLayout(self.output_row)
        output_layout.setContentsMargins(0, 0, 0, 0)
        self.output_dir = QLineEdit()
        self.output_dir.setToolTip("New or empty folder where the export will be created.")
        self.output_label = _label("Save site to")
        output_layout.addWidget(self.output_label)
        output_layout.addWidget(self.output_dir, 1)
        self.browse_output_button = QPushButton("Browse…")
        self.browse_output_button.setToolTip("Choose the new or empty folder for this export.")
        self.browse_output_button.clicked.connect(self._browse_output)
        output_layout.addWidget(self.browse_output_button)
        layout.addWidget(self.output_row)
        self.output_row.setVisible(False)

        self.album_format_row = QWidget()
        album_format_layout = QHBoxLayout(self.album_format_row)
        album_format_layout.setContentsMargins(0, 0, 0, 0)
        self._album_format_by_provider: dict[str, str] = {}   # last format chosen per service
        self._album_run: Optional[dict] = None                # what the running export was started with
        self.album_provider_combo = QComboBox()
        for provider, label in PROVIDERS:
            makes_pdf = provider_makes_pdf(provider)
            self.album_provider_combo.addItem(f"{label} (PDF)" if makes_pdf else label, provider)
            self.album_provider_combo.setItemData(
                self.album_provider_combo.count() - 1,
                (f"{label} gets print-ready interior and cover PDFs, besides the JPG pages."
                 if makes_pdf else
                 f"{label} gets numbered JPG pages to upload to its online editor; "
                 "no PDF is made."),
                Qt.ItemDataRole.ToolTipRole,
            )
        self.album_provider_combo.setToolTip(
            "Choose the print provider. Providers marked (PDF) get print-ready PDFs; the others "
            "get JPG pages for their online editor. Available album formats depend on this choice."
        )
        self.album_format_combo = QComboBox()
        self.album_format_combo.setToolTip(
            "Choose a format supported by the selected print provider, grouped by cover type "
            "and ordered from small to large."
        )
        album_format_layout.addWidget(_label("Print service"))
        album_format_layout.addWidget(self.album_provider_combo, 1)
        album_format_layout.addWidget(_label("Album format"))
        album_format_layout.addWidget(self.album_format_combo, 1)
        layout.addWidget(self.album_format_row)
        self.album_format_row.setVisible(False)

        self.album_spreads_row = QWidget()
        album_spreads_layout = QHBoxLayout(self.album_spreads_row)
        album_spreads_layout.setContentsMargins(0, 0, 0, 0)
        self.album_spreads_combo = QComboBox()
        for value, label in (("off", "Never"), ("few", "Few"),
                             ("some", "Some"), ("many", "Many")):
            self.album_spreads_combo.addItem(label, value)
        self.album_spreads_combo.setToolTip(
            "How readily a wide panorama (about 2:1 or wider) is printed across both pages of a "
            "double page. The choice also limits how many such double pages the album gets: "
            "Few is about one per 30 photos, Some one per 15, Many one per 8. "
            "Never keeps every photo on a single page."
        )
        album_spreads_layout.addWidget(_label("Panoramas across two pages"))
        album_spreads_layout.addWidget(self.album_spreads_combo)
        self.album_template_combo = QComboBox()
        self.album_template_combo.addItem("Same as site template", "")
        for info in TEMPLATES.values():
            self.album_template_combo.addItem(info.label, info.name)
        self.album_template_combo.setToolTip(
            "The colours and look of the printed pages: the cover, page backgrounds and text.\n"
            "'Same as site template' uses the template of your trips site.\n"
            + "\n".join(f"{info.label}: {info.description}" for info in TEMPLATES.values())
        )
        album_spreads_layout.addWidget(_label("Print design"))
        album_spreads_layout.addWidget(self.album_template_combo)
        album_spreads_layout.addStretch(1)
        layout.addWidget(self.album_spreads_row)

        self.album_shared_check = QCheckBox("Let other photos share the page of a highlighted photo")
        self.album_shared_check.setChecked(True)
        self.album_shared_check.setToolTip(
            "A photo marked Full page or Spread stays the highlight of its page: it keeps most of\n"
            "its size and stays clearly bigger than the photos that share the page. With this on,\n"
            "other photos may fill the space that is left (the highlight need not be centred).\n"
            "Turn it off to print every such photo alone.")
        self.album_checks_row = QWidget()      # both checkboxes on one row: it saves a row of height
        album_checks_layout = QHBoxLayout(self.album_checks_row)
        album_checks_layout.setContentsMargins(0, 0, 0, 0)
        album_checks_layout.setSpacing(24)
        album_checks_layout.addWidget(self.album_shared_check)
        self.album_shared_check.setVisible(False)
        self.album_shared_check.toggled.connect(self._schedule_save)
        self.album_reorder_check = QCheckBox("Reorder photos to avoid blank pages")
        self.album_reorder_check.setChecked(True)
        self.album_reorder_check.setToolTip(
            "A Spread photo must start on a left page. When that would leave a blank lined page,\n"
            "up to two other photos from the same day may swap places with it. Photos only move\n"
            "to avoid a blank page. Turn it off to keep the pages in time order.")
        album_checks_layout.addWidget(self.album_reorder_check)
        album_checks_layout.addStretch(1)
        layout.addWidget(self.album_checks_row)
        self.album_checks_row.setVisible(False)
        self.album_reorder_check.setVisible(False)
        self.album_reorder_check.toggled.connect(self._schedule_save)
        self.album_spreads_row.setVisible(False)
        self.album_spreads_combo.currentIndexChanged.connect(self._schedule_save)
        self.album_template_combo.currentIndexChanged.connect(self._schedule_save)
        self.album_provider_combo.currentIndexChanged.connect(self._album_provider_changed)
        self.album_format_combo.currentIndexChanged.connect(self._album_format_changed)

        self._update_album_formats()

        self.site_map_note = _label(
            "Note: the maps in a static site only work when the site is opened through a web server "
            "(http:// or https://). OpenStreetMap blocks map tiles when the page is opened directly "
            "from disk (file://), such as by double-clicking index.html. Publish the folder to a web "
            "host, or see Help for how to test locally.",
            "muted",
        )
        self.site_map_note.setWordWrap(True)
        self.site_map_note.setToolTip(
            "Browsers send no Referer header for file:// pages, and OpenStreetMap's tile servers "
            "refuse requests without one."
        )
        layout.addWidget(self.site_map_note)
        self.site_map_note.setVisible(False)

        self.live_radio.toggled.connect(self._update_workflow)
        self.site_radio.toggled.connect(self._update_workflow)
        self.album_radio.toggled.connect(self._update_workflow)
        for radio in (self.live_radio, self.site_radio, self.album_radio):
            radio.toggled.connect(lambda checked: checked and QTimer.singleShot(0, self._fit_height_to_content))
        return panel

    def _build_run_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("stepCard")
        layout = QHBoxLayout(panel)
        layout.setContentsMargins(18, 10, 18, 10)
        layout.setSpacing(14)
        layout.addWidget(_label("STEP 3  ·  Run", "stepNumber"), 0, Qt.AlignmentFlag.AlignVCenter)
        self.run_button = QPushButton("Start live server")
        self.run_button.setObjectName("primary")
        self.run_button.setMinimumHeight(42)
        layout.addWidget(self.run_button)
        self.workflow_status = _label("Add a trip folder to get started.", "muted")
        self.workflow_status.setWordWrap(True)   # a long status wraps; it never widens the window
        layout.addWidget(self.workflow_status, 1, Qt.AlignmentFlag.AlignVCenter)
        return panel

    def _build_options_dialog(self) -> None:
        self.options_dialog = QDialog(self)
        self.options_dialog.setWindowTitle("AlbumMaker options")
        self.options_dialog.resize(760, 700)
        layout = QVBoxLayout(self.options_dialog)
        intro = _label("Optional settings. Most people can use the defaults.", "muted")
        layout.addWidget(intro)
        self.options_tabs = QTabWidget()
        self.options_tabs.addTab(self._general_tab(), "General")
        self.options_tabs.addTab(self._server_tab(), "Live server")
        self.options_tabs.addTab(self._build_tab(), "Static site")
        layout.addWidget(self.options_tabs, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.options_dialog.reject)
        buttons.accepted.connect(self.options_dialog.accept)
        layout.addWidget(buttons)

    def _general_tab(self) -> QWidget:
        appearance_box, appearance_form = _group("Appearance")
        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Light", "light")
        self.theme_combo.addItem("Dark", "dark")
        self.theme_combo.setToolTip("Choose the color theme used by the desktop app.")
        self.theme_combo.currentIndexChanged.connect(self._apply_theme)
        self.theme_combo.currentIndexChanged.connect(self._schedule_save)
        appearance_form.addRow("Color theme", self.theme_combo)

        library_box, library_form = _group("Trip library page")
        self.library_title = QLineEdit()
        self.library_title.setToolTip(
            "Title shown on the all-trips overview page in both the live server and static sites."
        )
        self.library_title.setPlaceholderText("Trips")
        library_form.addRow("Overview page title", self.library_title)
        self.template_combo = QComboBox()
        for info in TEMPLATES.values():
            self.template_combo.addItem(info.label, info.name)
        self.template_combo.setToolTip(
            "The look of static sites you build. (The live server remembers the template\n"
            "picked on its library page.)\n"
            + "\n".join(f"{info.label}: {info.description}" for info in TEMPLATES.values())
        )
        self.template_combo.currentIndexChanged.connect(self._schedule_save)
        library_form.addRow("Site template", self.template_combo)
        library_help = _label(
            "Shown as the heading and browser-tab title when the trip library is displayed.",
            "muted",
        )
        library_help.setWordWrap(True)
        library_form.addRow("", library_help)

        time_box, time_form = _group("Video time handling")
        self.tz_offset = QLineEdit()
        self.tz_offset.setPlaceholderText("Use automatic handling")
        offset_validator = QDoubleValidator(-24.0, 24.0, 2, self.tz_offset)
        # The command line wants a decimal point. With the computer's language (Dutch,
        # German, ...) the validator would accept "-5,5" and refuse "-5.5" instead.
        offset_validator.setLocale(QLocale.c())
        offset_validator.setNotation(QDoubleValidator.Notation.StandardNotation)
        self.tz_offset.setValidator(offset_validator)
        self.tz_offset.setToolTip(
            "Optional fixed UTC offset in hours for videos in trips set to Automatic. "
            "This applies to live server and static-site generation."
        )
        time_form.addRow("Default video UTC offset", self.tz_offset)
        time_help = _label(
            "Enter hours east of UTC (for example 2 or -5.5). A time zone set on a trip takes precedence.",
            "muted",
        )
        time_help.setWordWrap(True)
        time_form.addRow("", time_help)

        media_box, media_form = _group("Shared trip processing")
        self.thumb_size = QSpinBox()
        self.thumb_size.setRange(16, 4096)
        self.thumb_size.setSuffix(" px")
        self.thumb_size.setToolTip(
            "Base thumbnail size used by both the live server and static sites."
        )
        media_form.addRow("Thumbnail size", self.thumb_size)
        self.date_start = QLineEdit()
        self.date_start.setPlaceholderText("YYYY-MM-DD")
        self.date_start.setToolTip("Optional first date to include in every trip (YYYY-MM-DD).")
        self.date_end = QLineEdit()
        self.date_end.setPlaceholderText("YYYY-MM-DD")
        self.date_end.setToolTip("Optional last date to include in every trip (YYYY-MM-DD).")
        date_row = QWidget()
        dates = QHBoxLayout(date_row)
        dates.setContentsMargins(0, 0, 0, 0)
        dates.addWidget(self.date_start)
        dates.addWidget(_label("to", "muted"))
        dates.addWidget(self.date_end)
        media_form.addRow("Optional date range", date_row)

        behavior_box, behavior_form = _group("Shared import behavior")
        self.no_dedupe = QCheckBox("Keep exact duplicate files")
        self.no_dedupe.setToolTip("Include byte-identical copies that would otherwise be skipped.")
        behavior_form.addRow("", self.no_dedupe)
        self.no_live_photos = QCheckBox("Show Live Photo video clips separately")
        self.no_live_photos.setToolTip("List paired Live Photo clips as videos instead of attaching them to photos.")
        behavior_form.addRow("", self.no_live_photos)
        self.no_date_check = QCheckBox("Trust all captured dates")
        self.no_date_check.setToolTip(
            "Skip suspicious-date checks. The optional date range is ignored while this is enabled."
        )
        behavior_form.addRow("", self.no_date_check)
        self.no_gpx = QCheckBox("Ignore GPS tracks")
        self.no_gpx.setToolTip("Disable matching media to GPX tracks and drawing GPS routes.")
        behavior_form.addRow("", self.no_gpx)
        self.no_places = QCheckBox("Hide offline place names")
        self.no_places.setToolTip(
            "Leave out nearest-town names: under day dates, on day and trip cards, in the "
            "photo details panel and in suggested day titles."
        )
        behavior_form.addRow("", self.no_places)
        self.route_info_checks = {}
        for item, label, tip in (
            ("distance", "Show distance on maps",
             "Print the distance covered (in km) on each day's map, in the site and the printed album."),
            ("ascent", "Show climbing on maps",
             "Print the metres climbed on each day's map. Needs elevations in the GPX track."),
            ("descent", "Show descent on maps",
             "Print the metres descended on each day's map. Needs elevations in the GPX track."),
        ):
            box = QCheckBox(label)
            box.setToolTip(tip)
            self.route_info_checks[item] = box
            behavior_form.addRow("", box)

        gpx_box, gpx_form = _group("Additional GPS tracks")
        self.gpx_files = QPlainTextEdit()
        self.gpx_files.setPlaceholderText("Optional: one .gpx file or folder path per line")
        self.gpx_files.setToolTip("These tracks are used by both workflows and ignored if GPS tracks are disabled.")
        self.gpx_files.setMaximumHeight(90)
        gpx_form.addRow("GPX paths", self.gpx_files)
        return _scroll_page(appearance_box, library_box, time_box, media_box, behavior_box, gpx_box)

    def _server_tab(self) -> QWidget:
        setup_box = QGroupBox("One-time server setup")
        setup_layout = QVBoxLayout(setup_box)
        setup_intro = _label(
            "The two cache folders are required for the live server and are created if needed. "
            "The downloadable app includes the offline assets; otherwise they download "
            "automatically the first time you start the server. "
            "Static sites do not require these server setup steps.",
            "muted",
        )
        setup_intro.setWordWrap(True)
        setup_layout.addWidget(setup_intro)
        cache_form = QFormLayout()
        self.index_cache = QLineEdit()
        self.index_cache.setPlaceholderText("Choose where AlbumMaker should store the metadata index")
        self.index_cache.setToolTip(
            "Required for the live server. Stores reusable metadata indexes, not copies of your media."
        )
        cache_form.addRow("Metadata cache folder", self._path_field(self.index_cache, directory=True))
        self.tile_cache = QLineEdit()
        self.tile_cache.setPlaceholderText("Choose where viewed map tiles should be saved")
        self.tile_cache.setToolTip(
            "Required for the live server. Saves viewed map tiles for faster repeat loads and offline use."
        )
        cache_form.addRow("Map tile cache folder", self._path_field(self.tile_cache, directory=True))
        setup_layout.addLayout(cache_form)
        self.metadata_cache_help = _label(
            "Stores a small index of file size, modified time and extracted metadata (capture date, "
            "GPS, camera and video details), not copies of your photos. Reusing it makes later starts "
            "faster when files have not changed.",
            "muted",
        )
        self.metadata_cache_help.setWordWrap(True)
        setup_layout.addWidget(self.metadata_cache_help)

        offline_row = QHBoxLayout()
        self.offline_status = _label("", "status")
        self.offline_status.setWordWrap(True)
        offline_row.addWidget(self.offline_status, 1)
        self.offline_button = QPushButton("Download offline assets")
        self.offline_button.setToolTip(
            "Download or refresh the local map library and fonts. Missing assets download automatically when the server starts."
        )
        offline_row.addWidget(self.offline_button)
        setup_layout.addLayout(offline_row)
        self.offline_location = _label(
            f"Offline map assets are stored in {VENDOR_DIR}.", "muted"
        )
        self.offline_location.setWordWrap(True)
        setup_layout.addWidget(self.offline_location)
        self.server_setup_status = _label("", "muted")
        self.server_setup_status.setWordWrap(True)
        setup_layout.addWidget(self.server_setup_status)

        server_box, form = _group("Live server options")
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setToolTip("TCP port used by the local web server.")
        form.addRow("Port", self.port)
        self.memory_cache = QSpinBox()
        self.memory_cache.setRange(16, 65536)
        self.memory_cache.setSuffix(" MB")
        self.memory_cache.setToolTip("Maximum memory used to cache generated thumbnails and converted photos.")
        form.addRow("Image cache", self.memory_cache)
        self.server_large_thumb_size = QSpinBox()
        self.server_large_thumb_size.setRange(0, 4096)
        self.server_large_thumb_size.setSpecialValueText("Off")
        self.server_large_thumb_size.setSuffix(" px")
        self.server_large_thumb_size.setToolTip(
            "Maximum width or height for larger previews. 2400 pixels is recommended for Full HD and 4K displays."
        )
        form.addRow("High-resolution thumbnail", self.server_large_thumb_size)

        self.lan = QCheckBox("Allow other devices on my network to connect")
        self.lan.setToolTip("Anyone on your local network can access the site; there is no login.")
        form.addRow("", self.lan)
        self.read_only = QCheckBox("Disable all in-page editing")
        self.read_only.setToolTip("Prevent changes to captions, favorites, hidden photos, covers, titles, descriptions, "
                                  "dates, places, camera clocks and photo order.")
        form.addRow("", self.read_only)
        self.editor_link_only = QCheckBox("Only browsers with the editor link can edit (not this computer)")
        self.editor_link_only.setToolTip(
            "Off: this computer can always edit, and the editor link is for other devices. "
            "On: even this computer must open the editor link to edit. "
            "Useful when using a reverse proxy or tunnel."
        )
        form.addRow("", self.editor_link_only)
        self.verbose = QCheckBox("Show every request in the activity log")
        self.verbose.setToolTip("Show all HTTP requests in Activity instead of only errors and slow requests.")
        form.addRow("", self.verbose)
        network_note = _label(
            "LAN access has no login protection. Only allow other devices on a trusted home network.",
            "muted",
        )
        network_note.setWordWrap(True)

        maps_box, maps_form = _group("Maps and network (optional)")
        self.tile_url = QLineEdit()
        self.tile_url.setPlaceholderText("Use the default map provider")
        self.tile_url.setToolTip("Optional custom URL template must include {z}, {x}, and {y}.")
        maps_form.addRow("Custom map URL", self.tile_url)
        self.allow_hosts = QPlainTextEdit()
        self.allow_hosts.setPlaceholderText("Leave blank unless you use a custom local host name")
        self.allow_hosts.setToolTip("Optional additional host names the live server may answer to, one per line.")
        self.allow_hosts.setMaximumHeight(65)
        maps_form.addRow("Extra allowed host names", self.allow_hosts)

        return _scroll_page(setup_box, server_box, maps_box, network_note)

    def _build_tab(self) -> QWidget:
        media_box, media_form = _group("Static site media")
        self.large_thumb_size = QSpinBox()
        self.large_thumb_size.setRange(0, 4096)
        self.large_thumb_size.setSpecialValueText("Off")
        self.large_thumb_size.setSuffix(" px")
        self.large_thumb_size.setToolTip(
            "Maximum width or height for larger generated previews. 2400 pixels is recommended for Full HD and 4K displays."
        )
        media_form.addRow("High-resolution thumbnail", self.large_thumb_size)
        self.workers = QSpinBox()
        self.workers.setRange(0, 256)
        self.workers.setSpecialValueText("Automatic")
        self.workers.setToolTip("Number of files processed in parallel. Automatic uses available CPU cores.")
        media_form.addRow("Parallel workers", self.workers)
        self.force = QCheckBox("Regenerate all static site media")
        self.force.setToolTip(
            "Rebuild all generated thumbnails and media copies instead of reusing unchanged output."
        )
        media_form.addRow("", self.force)
        return _scroll_page(media_box)

    def _path_field(self, line_edit: QLineEdit, directory: bool) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(line_edit, 1)
        button = QPushButton("Browse…")
        button.setToolTip(
            "Choose a folder for this setting." if directory else "Choose a file for this setting."
        )
        if directory:
            button.clicked.connect(lambda: self._browse_directory(line_edit))
        else:
            button.clicked.connect(lambda: self._browse_file(line_edit))
        layout.addWidget(button)
        return row

    def _load_ui(self) -> None:
        """Fill the widgets from the settings. Setting a value must not count as
        a change: it would save the settings again 500 ms after every start and
        refresh the server status once per cache field, so the signals of the
        widgets that are already connected are blocked. The caller refreshes the
        status once, with _update_actions(), when everything is in place."""
        with _signals_blocked(self.theme_combo, self.template_combo,
                              self.album_provider_combo, self.album_format_combo,
                              self.album_spreads_combo, self.album_template_combo,
                              self.album_shared_check, self.album_reorder_check,
                              self.index_cache, self.tile_cache):
            self._fill_widgets_from_settings()

    def _fill_widgets_from_settings(self) -> None:
        self.trip_table.setUpdatesEnabled(False)       # one repaint for all rows, not one per row
        try:
            for trip in self.settings["trips"]:
                self._add_trip_item(trip["path"], trip["timezone"])
        finally:
            self.trip_table.setUpdatesEnabled(True)
        self._check_folders(self._trip_paths())
        self.output_dir.setText(self.settings["output_dir"])
        self.theme_combo.setCurrentIndex(
            max(0, self.theme_combo.findData(self.settings["appearance"]["theme"]))
        )
        self.library_title.setText(self.settings["library"]["title"])
        self.template_combo.setCurrentIndex(
            max(0, self.template_combo.findData(self.settings["library"].get("template", DEFAULT_TEMPLATE))))
        self.album_provider_combo.setCurrentIndex(
            max(0, self.album_provider_combo.findData(
                self.settings["library"].get("album_provider", "fotofabriek")
            ))
        )
        self._album_format_by_provider = {
            self.settings["library"].get("album_provider", "fotofabriek"):
                self.settings["library"].get("album_format", "a4-portrait")}
        self._update_album_formats(self.settings["library"].get("album_format", "a4-portrait"))
        self.album_template_combo.setCurrentIndex(
            max(0, self.album_template_combo.findData(
                self.settings["library"].get("album_template", ""))))
        self.album_shared_check.setChecked(bool(self.settings["library"].get("album_shared", True)))
        self.album_reorder_check.setChecked(bool(self.settings["library"].get("album_reorder", True)))
        self.album_spreads_combo.setCurrentIndex(
            max(0, self.album_spreads_combo.findData(
                self.settings["library"].get("album_spreads", "some")))
        )
        server = self.settings["server"]
        self.port.setValue(int(server["port"]))
        self.memory_cache.setValue(int(server["memory_cache_mb"]))
        self.server_large_thumb_size.setValue(int(server["large_thumb_size"]))
        self.lan.setChecked(bool(server["lan"]))
        self.read_only.setChecked(bool(server["read_only"]))
        self.editor_link_only.setChecked(bool(server["editor_link_only"]))
        self.verbose.setChecked(bool(server["verbose"]))

        build = self.settings["build"]
        self.thumb_size.setValue(int(build["thumb_size"]))
        self.large_thumb_size.setValue(int(build["large_thumb_size"]))
        self.tz_offset.setText(normalize_tz_offset(build["tz_offset"]))   # "-5,5" saved by an earlier version
        self.workers.setValue(int(build["workers"] or 0))
        self.date_start.setText(str(build["date_range_start"]))
        self.date_end.setText(str(build["date_range_end"]))
        self.no_dedupe.setChecked(bool(build["no_dedupe"]))
        self.no_live_photos.setChecked(bool(build["no_live_photos"]))
        self.no_date_check.setChecked(bool(build["no_date_check"]))
        self.no_gpx.setChecked(bool(build["no_gpx"]))
        self.no_places.setChecked(bool(build["no_places"]))
        chosen = parse_route_info(build["route_info"])
        for item, box in self.route_info_checks.items():
            box.setChecked(item in chosen)
        self.force.setChecked(bool(build["force"]))
        self.gpx_files.setPlainText("\n".join(build["gpx_files"]))

        advanced = self.settings["advanced"]
        self.tile_cache.setText(
            str(advanced["tile_cache"] or default_settings()["advanced"]["tile_cache"])
        )
        self.tile_url.setText(str(advanced["tile_url"]))
        self.index_cache.setText(
            str(advanced["index_cache"] or default_settings()["advanced"]["index_cache"])
        )
        self.allow_hosts.setPlainText("\n".join(advanced["allow_hosts"]))
        self._update_date_controls()
        self.gpx_files.setEnabled(not self.no_gpx.isChecked())
        self._update_trip_count()

    def _connect_persistence(self) -> None:
        for widget in (
            self.output_dir, self.library_title, self.tz_offset, self.date_start, self.date_end,
            self.tile_cache, self.tile_url, self.index_cache,
        ):
            widget.textChanged.connect(self._schedule_save)
        self.output_dir.textChanged.connect(self._update_workflow)
        for widget in (
            self.port, self.memory_cache, self.server_large_thumb_size,
            self.thumb_size, self.large_thumb_size, self.workers,
        ):
            widget.valueChanged.connect(self._schedule_save)
        for widget in (
            self.lan, self.read_only, self.editor_link_only, self.verbose,
            self.no_dedupe, self.no_live_photos, self.no_date_check, self.no_gpx,
            self.no_places, self.force,
        ):
            widget.toggled.connect(self._schedule_save)
        for widget in self.route_info_checks.values():
            widget.toggled.connect(self._schedule_save)
        self.trip_table.itemChanged.connect(self._on_trip_item_changed)
        self.gpx_files.textChanged.connect(self._schedule_save)
        self.allow_hosts.textChanged.connect(self._schedule_save)
        self.no_date_check.toggled.connect(self._update_date_controls)
        self.no_gpx.toggled.connect(lambda checked: self.gpx_files.setEnabled(not checked))

    def _update_date_controls(self, *_args) -> None:
        enabled = not self.no_date_check.isChecked()
        self.date_start.setEnabled(enabled)
        self.date_end.setEnabled(enabled)

    def _add_trip_item(self, path: str, timezone_name: str = "") -> None:
        self._insert_trip_item(self.trip_table.rowCount(), path, timezone_name)

    def _insert_trip_item(self, row: int, path: str, timezone_name: str = "") -> None:
        folder = expand_user(path)
        self.trip_table.insertRow(row)
        trip_item = QTableWidgetItem(folder.name or str(folder))
        trip_item.setFlags(trip_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        trip_item.setData(Qt.ItemDataRole.UserRole, str(folder))
        trip_item.setToolTip(str(folder))     # "Folder not found" is added once the background check says so
        self.trip_table.setItem(row, 0, trip_item)

        zone_item = QTableWidgetItem(timezone_label(timezone_name))
        zone_item.setData(ZONE_ROLE, timezone_name or "")
        zone_item.setToolTip(_zone_tooltip(timezone_name))
        self.trip_table.setItem(row, 1, zone_item)
        self.trip_table.setRowHeight(row, 34)

    def _remember_time_zone(self, zone_name: str) -> None:
        """A zone was picked: it goes first in the list of recently used zones."""
        self._recent_zones = remember_recent_zone(self._recent_zones, zone_name)
        self._schedule_save()

    def _on_trip_item_changed(self, item: QTableWidgetItem) -> None:
        if item.column() == 1:
            self._schedule_save()

    def _check_folders(self, paths: list) -> None:
        """Start asking, in the background, which of these folders are missing."""
        if paths:
            self._folder_checker.start(paths)
            self._folder_timer.start()

    def _apply_folder_results(self) -> None:
        missing = {path for path, found in self._folder_checker.poll() if not found}
        if missing:
            for row in range(self.trip_table.rowCount()):
                item = self.trip_table.item(row, 0)
                folder = str(item.data(Qt.ItemDataRole.UserRole)) if item is not None else ""
                if folder in missing:
                    item.setToolTip(f"{folder}\nFolder not found")
        if not self._folder_checker.busy:
            self._folder_timer.stop()

    def _trip_paths(self) -> list[str]:
        return [
            str(self.trip_table.item(row, 0).data(Qt.ItemDataRole.UserRole))
            for row in range(self.trip_table.rowCount())
        ]

    def _add_trip(self) -> None:
        dialog = QFileDialog(self, "Choose trip folders", str(Path.home()))
        dialog.setFileMode(QFileDialog.FileMode.Directory)
        dialog.setOption(QFileDialog.Option.ShowDirsOnly, True)
        dialog.setOption(QFileDialog.Option.DontUseNativeDialog, True)
        dialog.setLabelText(QFileDialog.DialogLabel.Accept, "Add selected folders")
        dialog.setLabelText(
            QFileDialog.DialogLabel.FileName,
            "Select folders (Ctrl/Command or Shift-click for multiple)",
        )
        for view in dialog.findChildren(QAbstractItemView):
            view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        selected_paths = dialog.selectedFiles()
        # Compared by their written form, not resolve()d: resolving asks the disk about
        # every trip already listed, and a sleeping network drive freezes the window.
        existing = {_same_path_key(str(expand_user(path))) for path in self._trip_paths()}
        added = 0
        skipped = 0
        for selected in selected_paths:
            selected_path = os.path.abspath(selected)
            if _same_path_key(selected_path) in existing:
                skipped += 1
                continue
            self._add_trip_item(selected_path)
            existing.add(_same_path_key(selected_path))
            added += 1
        self._update_trip_count()
        self._schedule_save()
        if skipped:
            QMessageBox.information(
                self, "Folders already in library",
                f"Added {added} folder(s). Skipped {skipped} folder(s) already in the library.",
            )

    def _sort_trips_by_date(self) -> None:
        """Put the trips in the list in date order, newest first (as on the library page),
        now that a task has read their dates. The new order is saved, so it is the order
        the list has the next time the app starts."""
        paths = self._trip_paths()
        ordered = sort_trips_by_date(paths, self._trip_dates)
        if ordered == paths:
            return
        table = self.trip_table
        rows = {}
        selected = {index.row() for index in table.selectionModel().selectedRows()}
        for row in range(table.rowCount()):
            folder_item, zone_item = table.item(row, 0), table.item(row, 1)
            rows[paths[row]] = (zone_item.data(ZONE_ROLE) or "", folder_item.toolTip(),
                                row in selected)
        with _signals_blocked(table, table.selectionModel()):
            table.setUpdatesEnabled(False)
            try:
                table.setRowCount(0)
                for row, path in enumerate(ordered):
                    zone, tooltip, was_selected = rows[path]
                    self._add_trip_item(path, zone)
                    table.item(row, 0).setToolTip(tooltip)     # keeps "Folder not found"
                    if was_selected:
                        table.selectionModel().select(
                            table.model().index(row, 0),
                            QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
            finally:
                table.setUpdatesEnabled(True)
        self._update_trip_selection()
        self._schedule_save()

    def _remove_trips(self) -> None:
        rows = sorted(
            {index.row() for index in self.trip_table.selectionModel().selectedRows()},
            reverse=True,
        )
        for row in rows:
            self.trip_table.removeRow(row)
        self._update_trip_count()
        self._schedule_save()

    def _update_trip_selection(self) -> None:
        self.remove_trip_button.setEnabled(bool(self.trip_table.selectionModel().selectedRows()))
        self._apply_trip_print_choices()
        self._update_workflow()

    def _apply_trip_print_choices(self, only_if_changed: bool = False) -> None:
        """Start the print album settings from the choice saved for the selected trip in the
        editor's "Print album" panel (trip_content.json in the trip's folder). Nothing is
        changed for a trip without one, or while a task is running. With ``only_if_changed``
        (when exporting) the saved choice is used only if it is not the one this window last
        saw, so a choice made in the browser since then is picked up while a choice made here
        still wins."""
        selected = self.trip_table.selectionModel().selectedRows()
        if len(selected) != 1 or (
                self._process and self._process.state() != QProcess.ProcessState.NotRunning):
            return
        item = self.trip_table.item(selected[0].row(), 0)
        if item is None:
            return
        content_file = Path(str(item.data(Qt.ItemDataRole.UserRole))) / CONTENT_FILENAME
        try:
            saved = print_choices(parse_content_file(content_file)) if content_file.is_file() else {}
        except (OSError, ValueError, ContentFileError):
            return
        key = str(content_file)
        if only_if_changed and self._trip_print_seen.get(key) == saved:
            return
        self._trip_print_seen[key] = dict(saved)
        provider = saved.get("provider")
        if provider and self.album_provider_combo.findData(provider) >= 0:
            if "format" in saved:
                self._album_format_by_provider[provider] = saved["format"]
            if self.album_provider_combo.currentData() == provider:
                self._update_album_formats(self._album_format_by_provider.get(provider, ""))
            else:
                self.album_provider_combo.setCurrentIndex(self.album_provider_combo.findData(provider))
        if saved.get("spreads"):
            self.album_spreads_combo.setCurrentIndex(
                max(0, self.album_spreads_combo.findData(saved["spreads"])))
        if isinstance(saved.get("shared"), bool):
            self.album_shared_check.setChecked(saved["shared"])
        if isinstance(saved.get("reorder"), bool):
            self.album_reorder_check.setChecked(saved["reorder"])

    def _update_trip_count(self) -> None:
        count = self.trip_table.rowCount()
        self.trip_count.setText(f"{count} folder" + ("" if count == 1 else "s"))
        self._update_trip_selection()
        self._update_workflow()

    def _toggle_activity(self, visible: bool) -> None:
        self.activity_box.setVisible(visible)
        self.activity_toggle.setText("Hide activity" if visible else "Show activity")
        if visible:
            # Let the layout take the new box into account before measuring.
            QTimer.singleShot(0, self._fit_height_to_content)

    def _available_screen_rect(self):
        screen = self.screen() or QApplication.primaryScreen()
        return screen.availableGeometry() if screen is not None else None

    def _fit_to_screen(self) -> None:
        """Shrink the window (and move it) so it fits on the screen it is on."""
        available = self._available_screen_rect()
        if available is None or self.isMaximized() or self.isFullScreen():
            return
        frame = self.frameGeometry()
        extra_w = frame.width() - self.width()
        extra_h = frame.height() - self.height()
        width = min(self.width(), available.width() - extra_w)
        height = min(self.height(), available.height() - extra_h)
        if (width, height) != (self.width(), self.height()):
            self.resize(max(width, self.minimumWidth()), max(height, self.minimumHeight()))
        frame = self.frameGeometry()
        x = min(max(frame.left(), available.left()), available.right() - frame.width() + 1)
        y = min(max(frame.top(), available.top()), available.bottom() - frame.height() + 1)
        if (x, y) != (frame.left(), frame.top()):
            self.move(max(x, available.left()), max(y, available.top()))

    def _fit_height_to_content(self) -> None:
        """Grow the window so everything, including Activity, is visible
        without scrolling, as far as the screen allows."""
        if self.isMaximized() or self.isFullScreen():
            return
        content = self._main_scroll.widget()
        missing = content.sizeHint().height() - self._main_scroll.viewport().height()
        if missing <= 0:
            return
        self.resize(self.width(), self.height() + missing)
        self._fit_to_screen()

    def _apply_theme(self, *_args) -> None:
        if not hasattr(self, "theme_combo"):
            return
        apply_theme(self.theme_combo.currentData() or "dark")

    def _offline_assets_ready(self) -> bool:
        self._offline_asset_error = ""
        try:
            return vendor_ready()
        except OSError as exc:
            self._offline_asset_error = str(exc)
            return False

    def _open_server_link(self, url: str) -> None:
        if url and not QDesktopServices.openUrl(QUrl(url)):
            self._append_log(f"Could not open this link in a browser: {url}")
            self.status_label.setText("Could not open browser link")

    def _set_run_button(self, text: str, mode: str, tooltip: str) -> None:
        changed_style = self.run_button.objectName() != mode
        self.run_button.setText(text)
        self.run_button.setToolTip(tooltip)
        if changed_style:
            self.run_button.setObjectName(mode)
            self.run_button.style().unpolish(self.run_button)
            self.run_button.style().polish(self.run_button)

    def _update_workflow(self, *_args) -> None:
        is_site = self.site_radio.isChecked()
        is_album = self.album_radio.isChecked()
        wants_output = is_site or is_album
        self.output_row.setVisible(wants_output)
        self.output_label.setText("Save album to" if is_album else "Save site to")
        self.site_map_note.setVisible(is_site)
        running = bool(
            self._process and self._process.state() != QProcess.ProcessState.NotRunning
        )
        self.album_format_row.setVisible(is_album)
        self.album_spreads_row.setVisible(is_album)
        self.album_checks_row.setVisible(is_album)
        self.album_shared_check.setVisible(is_album)
        self.album_reorder_check.setVisible(is_album)
        album_settings_enabled = is_album and not running
        # the folder of a running export or build must not change under it: the result window opens it
        self.output_dir.setEnabled(not (running and self._process_kind in ("build", "print album")))
        self.browse_output_button.setEnabled(self.output_dir.isEnabled())
        self.album_provider_combo.setEnabled(album_settings_enabled)
        self.album_format_combo.setEnabled(album_settings_enabled)
        self.album_spreads_combo.setEnabled(album_settings_enabled)
        self.album_template_combo.setEnabled(album_settings_enabled)
        self.album_shared_check.setEnabled(album_settings_enabled)
        self.album_reorder_check.setEnabled(album_settings_enabled)

        if running:
            preparing = self._process_kind == "server" and not self._server_ready
            action = "Stop server" if self._process_kind == "server" else "Stop task"
            if preparing:
                action = "Cancel"
            if self._stopping:
                self._set_run_button("Stopping…", "stop", "The running process is stopping.")
                self.run_button.setEnabled(False)
            elif self._can_export_album_after_server():
                self._set_run_button(
                    "Stop server and export album", "primary",
                    "Stops the live server, then exports the selected trip's print album. "
                    "Your edits are already saved. You can start the server again afterwards.")
                self.run_button.setEnabled(True)
            else:
                self._set_run_button(
                    action, "stop",
                    ("Stop preparing and cancel." if preparing else "Stop the live server.")
                    if self._process_kind == "server" else "Stop the running task."
                )
                self.run_button.setEnabled(True)
            if self._process_kind == "server" and self._can_export_album_after_server():
                status = ("The live server is running. Exporting the print album stops it first; "
                          "your edits are already saved.")
            elif self._process_kind == "server":
                status = (
                    "The live server is running."
                    if self._server_ready
                    else "Preparing your trips \u2013 please wait. The server is not ready yet."
                )
            elif self._process_kind == "build":
                status = "Creating your site \u2013 please wait. It is not ready yet."
            elif self._process_kind == "print album":
                status = "Exporting your print album \u2013 please wait."
            else:
                status = f"{_task_name(self._process_kind)} is in progress."
            self.workflow_status.setText(status)
            return

        if is_album:
            button_text = "Export print album"
            button_tip = "Export one selected trip's favourites to the chosen folder."
        elif is_site:
            button_text = "Create static site"
            button_tip = "Create the static site in the selected output folder."
        else:
            button_text = "Start live server"
            button_tip = "Start the live trip server."
        self._set_run_button(button_text, "primary", button_tip)
        has_trips = self.trip_table.rowCount() > 0
        if not has_trips:
            self.workflow_status.setText("Add a trip folder to get started.")
            self.run_button.setEnabled(False)
            return

        if is_album:
            selected = self.trip_table.selectionModel().selectedRows()
            if len(selected) != 1:
                self.workflow_status.setText("Select exactly one trip row for a print album.")
                ready = False
            elif not self.output_dir.text().strip():
                self.workflow_status.setText("Choose where to save the print album.")
                ready = False
            else:
                self.workflow_status.setText("Ready to export this trip's print album.")
                ready = True
        elif is_site:
            ready = bool(self.output_dir.text().strip())
            self.workflow_status.setText(
                "Ready to create your site." if ready else "Choose where to save your site."
            )
        else:
            ready = bool(self.index_cache.text().strip()) and bool(self.tile_cache.text().strip())
            if not ready:
                self.workflow_status.setText("Choose the required cache folders in Options → Live server.")
            elif self._offline_assets_ready():
                self.workflow_status.setText("Live server setup is ready.")
            elif self._offline_asset_error:
                self.workflow_status.setText(self._offline_asset_error)
            else:
                self.workflow_status.setText(
                    "Offline assets will download automatically when you start the server."
                )
        self.run_button.setEnabled(ready)

    def _browse_output(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self, "Choose output folder", self.output_dir.text() or str(Path.home())
        )
        if selected:
            self.output_dir.setText(selected)

    def _browse_directory(self, target: QLineEdit) -> None:
        selected = QFileDialog.getExistingDirectory(self, "Choose a folder", target.text() or str(Path.home()))
        if selected:
            target.setText(selected)

    def _browse_file(self, target: QLineEdit) -> None:
        selected, _ = QFileDialog.getOpenFileName(self, "Choose a cache file", target.text())
        if selected:
            target.setText(selected)

    def _settings_from_ui(self) -> dict:
        settings = {
            "version": self.settings["version"],
            "appearance": {"theme": self.theme_combo.currentData()},
            "library": {"title": self.library_title.text().strip() or "Trips",
                        "template": self.template_combo.currentData() or DEFAULT_TEMPLATE,
                        "album_provider": self.album_provider_combo.currentData() or "fotofabriek",
                        "album_format": (self.album_format_combo.currentData()
                                         or DEFAULT_FORMATS[self.album_provider_combo.currentData()
                                                            or "fotofabriek"]),
                        "album_spreads": self.album_spreads_combo.currentData() or "some",
                        "album_template": self.album_template_combo.currentData() or "",
                        "album_shared": self.album_shared_check.isChecked(),
                        "album_reorder": self.album_reorder_check.isChecked()},
            "trips": [
                {
                    "path": str(self.trip_table.item(row, 0).data(Qt.ItemDataRole.UserRole)),
                    "timezone": self.trip_table.item(row, 1).data(ZONE_ROLE) or "",
                }
                for row in range(self.trip_table.rowCount())
            ],
            "recent_time_zones": list(self._recent_zones),
            "output_dir": self.output_dir.text().strip(),
            "server": {
                "port": self.port.value(),
                "large_thumb_size": self.server_large_thumb_size.value(),
                "lan": self.lan.isChecked(),
                "read_only": self.read_only.isChecked(),
                "editor_link_only": self.editor_link_only.isChecked(),
                "memory_cache_mb": self.memory_cache.value(),
                "verbose": self.verbose.isChecked(),
            },
            "build": {
                "thumb_size": self.thumb_size.value(),
                "large_thumb_size": self.large_thumb_size.value(),
                "tz_offset": normalize_tz_offset(self.tz_offset.text()),
                "workers": self.workers.value() or "",
                "no_dedupe": self.no_dedupe.isChecked(),
                "no_live_photos": self.no_live_photos.isChecked(),
                "no_date_check": self.no_date_check.isChecked(),
                "date_range_start": self.date_start.text().strip(),
                "date_range_end": self.date_end.text().strip(),
                "no_gpx": self.no_gpx.isChecked(),
                "no_places": self.no_places.isChecked(),
                "route_info": ",".join(item for item, box in self.route_info_checks.items()
                                       if box.isChecked()),
                "force": self.force.isChecked(),
                "gpx_files": [line.strip() for line in self.gpx_files.toPlainText().splitlines()
                              if line.strip()],
            },
            "advanced": {
                "tile_cache": self.tile_cache.text().strip(),
                "tile_url": self.tile_url.text().strip(),
                "index_cache": self.index_cache.text().strip(),
                "allow_hosts": [line.strip() for line in self.allow_hosts.toPlainText().splitlines()
                                if line.strip()],
            },
        }
        return settings

    def _show_help(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("AlbumMaker help")
        dialog.resize(720, 700)
        layout = QVBoxLayout(dialog)
        content = QTextBrowser()
        dark = self.theme_combo.currentData() == "dark"
        background, foreground, muted, code_background = (
            ("#202633", "#e6eaf2", "#a2adbf", "#293344")
            if dark
            else ("#ffffff", "#17243b", "#66748a", "#edf2f9")
        )
        content.setHtml(
            "<html><head><style>"
            f"body {{ background-color: {background}; color: {foreground}; "
            "font-family: sans-serif; line-height: 1.45; } "
            f"h2, h3, li, p {{ color: {foreground}; }} "
            f"code {{ background-color: {code_background}; color: {foreground}; "
            "padding: 2px 4px; border-radius: 3px; } "
            f".muted {{ color: {muted}; }}"
            "</style></head><body>"
            + _help_html()
            + '<p class="muted"><small>'
            + _escape_html(_about_text()).replace("\n", "<br>")
            + "</small></p>"
            + "</body></html>"
        )
        content.setOpenExternalLinks(True)
        layout.addWidget(content)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.setToolTip("Close the help window.")
        buttons.rejected.connect(dialog.reject)
        buttons.accepted.connect(dialog.accept)
        layout.addWidget(buttons)
        dialog.exec()
        dialog.deleteLater()        # a child of the window: it would otherwise live as long as the window

    def _open_link(self, url: str) -> None:
        if not QDesktopServices.openUrl(QUrl(url)):
            QApplication.clipboard().setText(url)
            QMessageBox.information(
                self, "Open this page",
                f"Your browser could not be opened. The address was copied to the "
                f"clipboard:\n{url}",
            )

    def _show_support(self) -> None:
        """A friendly page with the donation links. Never shown unless asked for."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Support AlbumMaker")
        dialog.setMinimumWidth(460)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(28, 24, 28, 20)
        layout.setSpacing(12)

        heart = _label("\u2665", "supportHeart")
        heart.setStyleSheet("font-size: 40px;")   # the app style sheet sets label fonts
        heart.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(heart)
        title = _label("Enjoying AlbumMaker?")
        title.setStyleSheet("font-size: 20px; font-weight: 700;")
        title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(title)
        text = _label(SUPPORT_TEXT)
        text.setWordWrap(True)
        text.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(text)

        buttons_row = QHBoxLayout()
        buttons_row.setSpacing(10)
        kofi = QPushButton("\u2615 Buy me a coffee on Ko-fi")
        kofi.setObjectName("kofi")
        kofi.setToolTip(f"One-off donation, no account needed: {KOFI_URL}")
        kofi.clicked.connect(lambda: self._open_link(KOFI_URL))
        sponsors = QPushButton("\u2665 Sponsor on GitHub")
        sponsors.setObjectName("sponsors")
        sponsors.setToolTip(f"One-off or monthly, with your GitHub account: {GITHUB_SPONSORS_URL}")
        sponsors.clicked.connect(lambda: self._open_link(GITHUB_SPONSORS_URL))
        buttons_row.addStretch(1)
        buttons_row.addWidget(kofi)
        buttons_row.addWidget(sponsors)
        buttons_row.addStretch(1)
        layout.addSpacing(4)
        layout.addLayout(buttons_row)
        layout.addSpacing(4)

        more = _label(
            "Not in a position to donate? A star on "
            '<a href="https://github.com/pajotsetrapper/AlbumMaker">GitHub</a>, a bug report or '
            "telling a friend helps too. Thank you!", "muted"
        )
        more.setWordWrap(True)
        more.setOpenExternalLinks(True)
        more.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(more)
        fine = _label(SUPPORT_FINE_PRINT, "muted")
        fine.setWordWrap(True)
        fine.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        fine.setStyleSheet("font-size: 12px;")
        layout.addWidget(fine)

        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.setToolTip("Close this window.")
        close.rejected.connect(dialog.reject)
        layout.addWidget(close)
        dialog.exec()
        dialog.deleteLater()

    def _update_ffmpeg_button(self, force: bool = False) -> None:
        """Show the Install FFmpeg button only while FFmpeg cannot be found. The
        search runs in the background and the button follows its answer; a
        recent answer is reused unless `force` (after installing FFmpeg)."""
        if self._ffmpeg_checker.request(force=force) or self._ffmpeg_checker.busy:
            self._ffmpeg_timer.start()

    def _apply_ffmpeg_result(self) -> None:
        missing = self._ffmpeg_checker.poll()
        if missing is not None:
            self.ffmpeg_button.setVisible(missing)
            if self._offer_ffmpeg_when_known:
                self._offer_ffmpeg_when_known = False
                if missing:
                    QTimer.singleShot(600, self._offer_ffmpeg_install)
        if not self._ffmpeg_checker.busy:
            self._ffmpeg_timer.stop()

    def _check_ffmpeg_at_startup(self) -> None:
        """Once the window is up: look for FFmpeg and, if it is missing, offer to install it."""
        known = self._ffmpeg_checker.fresh()
        if known is not None:        # the check made when the window was first activated has answered
            if known:
                QTimer.singleShot(600, self._offer_ffmpeg_install)
            return
        self._offer_ffmpeg_when_known = True
        self._update_ffmpeg_button()

    def changeEvent(self, event) -> None:
        # FFmpeg may have been installed outside AlbumMaker (for example in a
        # terminal), so check again whenever the window comes back to the front.
        if event.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            self._update_ffmpeg_button()
        super().changeEvent(event)

    def _offer_ffmpeg_install(self, force: bool = False) -> None:
        """Ask before installing FFmpeg, which AlbumMaker uses but does not include."""
        from ..ffmpeg_setup import (
            LICENSE_NOTE,
            FFMPEG_DOWNLOAD_URL,
            ffmpeg_missing,
            install_plan,
            manual_instructions,
            mark_declined,
            suggested_command,
            was_declined,
        )
        missing = self._ffmpeg_checker.fresh()
        if missing is None:
            if force:
                # The button is only shown while the last background check found no FFmpeg:
                # go by that (searching PATH again here would freeze the window), and have
                # the button follow a fresh check.
                missing = True
                self._update_ffmpeg_button(force=True)
            else:
                missing = ffmpeg_missing()
        if not missing:
            if force:
                QMessageBox.information(self, "FFmpeg", "FFmpeg is already installed.")
            return
        if not force and was_declined():
            return
        plan = install_plan()
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Install FFmpeg?")
        text = (
            "AlbumMaker uses a separate program called FFmpeg to read video dates and "
            "make video previews. Without it, photos work normally but videos have no "
            "date, location or preview.\n\n" + LICENSE_NOTE
        )
        install_button = download_button = copy_button = None
        if plan is not None:
            text += "\n\nAlbumMaker will run your system's package manager:\n" + " ".join(plan)
            install_button = box.addButton("Install FFmpeg", QMessageBox.ButtonRole.AcceptRole)
        else:
            text += "\n\n" + manual_instructions()
            download_button = box.addButton(
                "Open download page", QMessageBox.ButtonRole.ActionRole
            )
            copy_button = box.addButton("Copy command", QMessageBox.ButtonRole.ActionRole)
        box.setText(text)
        not_now = box.addButton("Not now", QMessageBox.ButtonRole.RejectRole)
        never = box.addButton("Don't ask again", QMessageBox.ButtonRole.DestructiveRole)
        box.setDefaultButton(not_now)
        box.exec()
        clicked = box.clickedButton()
        if install_button is not None and clicked is install_button:
            self._launch("ffmpeg setup", ffmpeg_install_command(sys.executable))
        elif download_button is not None and clicked is download_button:
            if not QDesktopServices.openUrl(QUrl(FFMPEG_DOWNLOAD_URL)):
                QMessageBox.information(self, "FFmpeg", f"Open this page: {FFMPEG_DOWNLOAD_URL}")
        elif copy_button is not None and clicked is copy_button:
            QApplication.clipboard().setText(suggested_command())
            QMessageBox.information(
                self,
                "Command copied",
                f"Copied to the clipboard:\n{suggested_command()}\n\n"
                "Paste it into a terminal, then restart AlbumMaker.",
            )
        elif clicked is never:
            mark_declined()

    def _schedule_save(self, *_args) -> None:
        self._save_timer.start()

    def _update_album_formats(self, selected_format: str = "") -> None:
        provider = self.album_provider_combo.currentData() or "fotofabriek"
        with _signals_blocked(self.album_format_combo):
            self.album_format_combo.clear()
            formats = formats_for_provider(provider)
            for profile in formats:
                self.album_format_combo.addItem(profile.label, profile.key)
            index = self.album_format_combo.findData(selected_format)
            if index < 0:
                index = self.album_format_combo.findData(DEFAULT_FORMATS.get(provider))
            self.album_format_combo.setCurrentIndex(max(0, index))

    def _album_format_changed(self, *_args) -> None:
        provider = self.album_provider_combo.currentData()
        key = self.album_format_combo.currentData()
        if provider and key:
            self._album_format_by_provider[provider] = key
        self._schedule_save()

    def _album_provider_changed(self, *_args) -> None:
        provider = self.album_provider_combo.currentData() or "fotofabriek"
        self._update_album_formats(self._album_format_by_provider.get(provider, ""))
        self._update_workflow()
        self._schedule_save()

    def _save_from_ui(self) -> bool:
        settings = self._settings_from_ui()
        try:
            if self._save_blocked_reason:
                # check them as saving would, but leave the damaged file alone
                validate_settings(settings)
            else:
                save_settings(settings)
        except SettingsError as exc:
            self.log_view.appendPlainText(f"Settings error: {exc}")
            self.status_label.setText("Settings could not be saved")
            return False
        self.settings = settings
        return True

    @staticmethod
    def _library_file_path() -> Path:
        return settings_path().parent / "gui-trip-library.txt"

    def _prepare_library(self) -> Path:
        if not self._save_from_ui():
            raise SettingsError(f"Could not persist settings to {settings_path()}.")
        library = write_library_file(self.settings["trips"], self._library_file_path())
        self._library_paths = [trip["path"] for trip in self.settings["trips"]]
        return library

    def _launch(self, kind: str, arguments: list[str]) -> None:
        if self._process and self._process.state() != QProcess.ProcessState.NotRunning:
            QMessageBox.warning(self, "A task is already running", "Stop the current task before starting another.")
            return
        process = QProcess(self)
        # No console-window tweak is needed here: Qt already starts the child
        # without a console window when this GUI program has none.
        frozen = getattr(sys, "frozen", False)
        # The packaged app's own folder is not a good place to run from; every
        # path the command uses is absolute, so any existing folder will do.
        working_dir = settings_path().parent if frozen else PROJECT_ROOT
        process.setWorkingDirectory(str(working_dir if working_dir.is_dir() else Path.home()))
        environment = QProcessEnvironment.systemEnvironment()
        environment.insert("PYTHONUNBUFFERED", "1")
        # the output is read as UTF-8 (the task also sets this itself; see setup_console_output)
        environment.insert("PYTHONIOENCODING", "utf-8:backslashreplace")
        if frozen:
            # The helper is another PyInstaller program. Variables the packaged
            # app set for itself must not leak into it, or it can mistake itself
            # for part of this app and not start.
            for name in environment.keys():
                if name.startswith("_PYI_") or name == "_MEIPASS2":
                    environment.remove(name)
            environment.insert("PYINSTALLER_RESET_ENVIRONMENT", "1")
            if sys.platform.startswith("linux"):
                # Give the helper the library path this app was started with,
                # not the one PyInstaller set up for the app's own libraries.
                original = environment.value("LD_LIBRARY_PATH_ORIG", "")
                environment.remove("LD_LIBRARY_PATH_ORIG")
                if original:
                    environment.insert("LD_LIBRARY_PATH", original)
                else:
                    environment.remove("LD_LIBRARY_PATH")
        process.setProcessEnvironment(environment)
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        # Nothing is ever typed into a task: a question it (or a package manager it runs)
        # asks gets "no input" at once, instead of waiting for an answer that never comes.
        # The print album is the one exception: its search for a book that fits asks whether
        # to keep going (see _ask_keep_searching), and the answer arrives on its input.
        # The live server (started with --stop-on-stdin-eof) is the other: its input stays
        # open while it runs, and closing it is how it is asked to stop (see _stop_process).
        # If this app crashes or is killed, the system closes it, and the server stops too.
        self._graceful_stop = "--stop-on-stdin-eof" in arguments
        if kind != "print album" and not self._graceful_stop:
            process.setStandardInputFile(QProcess.nullDevice())
        self._process_group = _start_in_own_session(process)
        process.readyReadStandardOutput.connect(self._read_process_output)
        process.started.connect(lambda: self._on_started(kind))
        process.errorOccurred.connect(self._on_process_error)
        process.finished.connect(self._on_finished)
        self._process = process
        self._process_kind = kind
        self._stopping = False
        self._server_ready = False
        self._server_url = ""
        self._editor_url = ""
        self._server_lan = "--lan" in arguments
        # the port the server is started on: the Port setting can be changed while it runs
        self._server_port = (arguments[arguments.index("--port") + 1]
                             if "--port" in arguments[:-1] else str(self.port.value()))
        self._server_editor_link_only = "--editor-link-only" in arguments
        self._last_problem = ""
        self.site_link_button.hide()
        self.editor_link_button.hide()
        self.server_links.hide()
        self._log_remainder = ""
        self._output_decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        self._append_log(f"Starting {_task_label(kind)}: {self._display_command(arguments)}")
        self.status_label.setText(f"Starting {_task_label(kind)}…")
        self._update_actions()
        # a server or a site takes a while to prepare: say so in front of everything. The
        # offline-assets download is only announced when it is part of starting the server.
        if kind in ("server", "build", "print album") or (
            kind == "offline assets" and self._pending_server_start
        ):
            self._show_preparing(kind)
        process.start(arguments[0], arguments[1:])

    @staticmethod
    def _display_command(arguments: list[str]) -> str:
        return " ".join(f'"{arg}"' if " " in arg else arg for arg in arguments)

    def _start_server(self) -> None:
        try:
            cache_folder = prepare_metadata_cache(self.index_cache.text())
            self.index_cache.setText(str(cache_folder))
            tile_cache_folder = prepare_tile_cache(self.tile_cache.text())
            self.tile_cache.setText(str(tile_cache_folder))
            library = self._prepare_library()
            arguments = server_command(sys.executable, library, self.settings)
        except (OSError, SettingsError, ValueError, KeyError) as exc:
            QMessageBox.warning(self, "Cannot start server", str(exc))
            return
        port = int(self.settings["server"]["port"])
        if _port_in_use(port):
            QMessageBox.warning(
                self, "Port already in use",
                f"Something is already listening on port {port}. It may be an earlier AlbumMaker "
                f"server that is still running, and the browser would show that one instead of "
                f"this one.\n\nClose it (for example, end any 'albummaker-cli' process in Task "
                f"Manager) or choose another port in Options, then start again.",
            )
            return
        if not self._offline_assets_ready():
            self._pending_server_start = True
            self._append_log("Offline assets are missing; downloading them before server startup.")
            self._launch("offline assets", offline_assets_command(sys.executable))
            return
        self._launch("server", arguments)

    def _build_site(self) -> None:
        try:
            output = self.output_dir.text().strip()
            if not output:
                raise SettingsError("Choose an output folder before generating the site.")
            output = str(absolute_folder(output, "the site"))
            library = self._prepare_library()
            arguments = build_command(sys.executable, library, output, self.settings)
        except (OSError, SettingsError, ValueError, KeyError) as exc:
            QMessageBox.warning(self, "Cannot generate site", str(exc))
            return
        self._build_folder = output
        self._launch("build", arguments)

    def _export_print_album(self, _checked: bool = False, *, find_books: bool = False) -> None:
        selected = self.trip_table.selectionModel().selectedRows()
        if len(selected) != 1:
            QMessageBox.warning(self, "Choose one trip", "Select exactly one trip row to export as a print album.")
            return
        output = self.output_dir.text().strip()
        if not output:
            QMessageBox.warning(self, "Choose an output folder", "Choose where to save the print album.")
            return
        try:
            output = str(absolute_folder(output, "the print album"))
        except SettingsError as exc:
            QMessageBox.warning(self, "Choose an output folder", str(exc))
            return
        self._apply_trip_print_choices(only_if_changed=True)   # a choice made in the browser meanwhile
        row = selected[0].row()
        trip_item = self.trip_table.item(row, 0)
        timezone_item = self.trip_table.item(row, 1)
        trip_path = Path(str(trip_item.data(Qt.ItemDataRole.UserRole)))
        timezone = str(timezone_item.data(ZONE_ROLE) or "")
        try:
            if not self._save_from_ui():
                raise SettingsError(f"Could not persist settings to {settings_path()}.")
            # Not _prepare_library(): that checks every trip folder, and the album of this
            # trip must not fail because another trip's disk is not plugged in. The album
            # only uses where the library file is (the template picked in the browser is
            # saved beside it), not what is in it.
            library_file = self._library_file_path()
            arguments = print_album_command(
                sys.executable, trip_path, output, self.settings, timezone=timezone,
                provider=self.album_provider_combo.currentData() or "fotofabriek",
                album_format=self.album_format_combo.currentData() or "a4-portrait",
                library_file=library_file,
                spreads=self.album_spreads_combo.currentData() or "some",
                album_template=self.album_template_combo.currentData() or "",
                shared_highlights=self.album_shared_check.isChecked(),
                reorder_for_spreads=self.album_reorder_check.isChecked(),
                find_books=find_books,
            )
        except (OSError, SettingsError, ValueError, KeyError) as exc:
            QMessageBox.warning(self, "Cannot export print album", str(exc))
            return
        self._last_problem = ""
        self._collecting_problem = False
        self._suggested_books = []
        self._search_offered = False
        self._searched_books = find_books
        self._album_run = {
            "folder": output,
            "provider": self.album_provider_combo.currentData() or "fotofabriek",
            "format": self.album_format_combo.currentData() or "",
        }
        self._launch("print album", arguments)

    def _run_selected_workflow(self) -> None:
        if self.album_radio.isChecked():
            self._export_print_album()
        elif self.site_radio.isChecked():
            self._build_site()
        else:
            self._start_server()

    def _can_export_album_after_server(self) -> bool:
        """The server is running and a print album is what the user wants: one click can do both."""
        return bool(
            self.album_radio.isChecked() and self._process_kind == "server" and self._server_ready
            and len(self.trip_table.selectionModel().selectedRows()) == 1
            and self.output_dir.text().strip())

    def _handle_run_button(self) -> None:
        if self._process and self._process.state() != QProcess.ProcessState.NotRunning:
            if self._can_export_album_after_server() and not self._stopping:
                self._album_after_stop = True       # _on_finished starts the export
            self._stop_process()
        else:
            self._run_selected_workflow()

    def _fetch_offline_assets(self) -> None:
        self._launch("offline assets", offline_assets_command(sys.executable))

    def _read_process_output(self) -> None:
        if not self._process:
            return
        # one decoder per task: a character whose bytes arrive in two reads is decoded whole
        data = self._output_decoder.decode(bytes(self._process.readAllStandardOutput()))
        lines = (self._log_remainder + data).splitlines(keepends=True)
        self._log_remainder = ""
        for line in lines:
            if line.endswith(("\n", "\r")):
                message = line.rstrip("\r\n")
                if message.startswith(BOOK_LINE):       # a book that fits: a button, not log text
                    parts = message[len(BOOK_LINE):].split("|")
                    if len(parts) == 4:
                        self._suggested_books.append(tuple(parts))
                    continue
                if message.startswith((PHASE_LINE, PAGE_LINE)):     # progress: the pop-up, not the log
                    if self._progress is not None and self._progress.feed(message) \
                            and self._preparing is not None:
                        self._preparing.update_progress(self._progress)
                    continue
                if message.startswith(TRIP_LINE):       # a trip was read: when it starts
                    number, _, first_date = message[len(TRIP_LINE):].partition("|")
                    if number.isdigit() and 1 <= int(number) <= len(self._library_paths):
                        self._trip_dates[self._library_paths[int(number) - 1]] = first_date.strip()
                    continue
                if message.startswith(SEARCH_LINE):     # the album does not fit: ask before searching
                    self._search_offered = True
                    continue
                if message.startswith(MORE_LINE):       # three minutes are up: ask whether to go on
                    parts = message[len(MORE_LINE):].split("|")
                    if len(parts) == 3:
                        QTimer.singleShot(0, lambda p=tuple(parts): self._ask_keep_searching(*p))
                    continue
                if message.startswith(CHECK_LINE):      # which book is being checked right now
                    parts = message[len(CHECK_LINE):].split("|", 2)
                    if len(parts) == 3:
                        self.status_label.setText(
                            f"Looking for a book that fits: checking {parts[2]} ({parts[0]} of {parts[1]})\u2026")
                    continue
                self._append_log(message)
                if message.startswith("!"):
                    self._last_problem = message.lstrip("! ").strip()
                elif message.startswith(ALBUM_ERROR_PREFIX):
                    # the print album's explanation can run over several lines: keep all of them
                    self._last_problem = message[len(ALBUM_ERROR_PREFIX):].strip()
                    self._collecting_problem = True
                elif self._collecting_problem and self._process_kind == "print album":
                    self._last_problem += "\n" + message
                if self._progress is not None and self._progress.feed(message) and self._preparing is not None:
                    self._preparing.update_progress(self._progress)
                expected_url = f"http://127.0.0.1:{self._server_port}/"
                editor_match = re.search(
                    r"Editor link \(keep it private; it changes every start\):\s*(https?://\S+)",
                    message,
                )
                if self._process_kind == "server" and editor_match:
                    self._editor_url = editor_match.group(1)
                if (
                    self._process_kind == "server"
                    and message.strip() == f"Serving at {expected_url}"
                ):
                    self._server_ready = True
                    self._server_url = expected_url
                    self.site_link_button.show()
                    self.editor_link_button.setVisible(self._editor_link_needed())
                    self.server_links.show()
                    self.status_label.setText("Server running")
                    self._sort_trips_by_date()
                    self._update_workflow()
                    self._update_actions()
                    self._hide_preparing()
                    self._show_server_ready()
            else:
                self._log_remainder = line

    def _append_log(self, message: str) -> None:
        stamp = datetime.now().astimezone().strftime("%H:%M:%S")
        self.log_view.appendPlainText(f"{stamp}  {message}")

    def _on_started(self, kind: str) -> None:
        states = {
            "server": "Preparing trips…",
            "build": "Creating site…",
            "print album": "Exporting print album…",
            "offline assets": "Downloading assets",
        }
        self.status_label.setText(states.get(kind, f"{_task_name(kind)} running"))
        self._update_actions()

    def _on_process_error(self, error: QProcess.ProcessError) -> None:
        if error != QProcess.ProcessError.FailedToStart and self._process and not self._stopping:
            self._append_log(f"Process error: {self._process.errorString()}")
        if error == QProcess.ProcessError.FailedToStart:
            message = self._process.errorString() if self._process else "Could not start the process."
            self._append_log(f"Error: {message}")
            failed_kind = self._process_kind
            self._hide_preparing()
            self._show_problem(failed_kind, False, f"AlbumMaker could not start its helper program ({message}).")
            self.status_label.setText("Could not start")
            self.server_links.hide()
            self.site_link_button.hide()
            self.editor_link_button.hide()
            self._server_ready = False
            self._server_url = ""
            self._editor_url = ""
            self._stopping = False
            if self._process_kind == "offline assets":
                self._pending_server_start = False
            self._cleanup_process()
            self._update_actions()

    def _on_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        finished = self._process
        try:
            self._task_finished(exit_code, exit_status)
        finally:
            # Normally done by _task_finished (which may start the next task right after).
            # If it failed before that, the window would be stuck on "A task is already running".
            if finished is not None and self._process is finished:
                self._cleanup_process()
                self._update_actions()

    def _task_finished(self, exit_code: int, _exit_status: QProcess.ExitStatus) -> None:
        self._read_process_output()
        if self._log_remainder:
            self._append_log(self._log_remainder)
            self._log_remainder = ""
        kind = self._process_kind
        user_stopped = self._stopping
        was_ready = self._server_ready
        resume_server = (
            kind == "offline assets" and self._pending_server_start and not user_stopped
        )
        if kind == "offline assets":
            self._pending_server_start = False
        if kind == "server":
            label = "Server stopped" if user_stopped or exit_code == 0 else (
                "Server exited unexpectedly; check Activity for details."
            )
        elif user_stopped:
            label = "Task stopped"
        else:
            label = "Completed" if exit_code == 0 else "Task failed; check Activity for details."
        self.status_label.setText(label)
        if kind == "server":
            self.server_links.hide()
            self.site_link_button.hide()
            self.editor_link_button.hide()
            self._server_ready = False
            self._server_url = ""
            self._editor_url = ""
        self._stopping = False
        if kind == "offline assets":
            self._update_server_setup()
        if kind == "ffmpeg setup":
            self._update_ffmpeg_button(force=True)
        self._append_log(f"{_task_name(kind)} finished with exit code {exit_code}.")
        if kind == "build":
            self._sort_trips_by_date()
        self._cleanup_process()
        self._update_actions()
        if kind == "server" and self._album_after_stop:
            self._album_after_stop = False
            if exit_code == 0 or user_stopped:
                self._append_log("The server is stopped; exporting the print album.")
                self._export_print_album()
                self._album_after_server = self._process is not None and self._process_kind == "print album"
                return
        starting_server = resume_server and exit_code == 0 and self._offline_assets_ready()
        if not starting_server:
            self._hide_preparing()      # done, failed or cancelled; when the server is about to start it stays up
            if not user_stopped and (kind in ("server", "build", "print album") or resume_server):
                if exit_code != 0 or resume_server:
                    self._show_problem(kind, was_ready)
                elif kind == "build":
                    self._show_build_done()
                elif kind == "print album":
                    self._show_print_album_done()
        if kind == "print album" and not self._search_offered:
            self._album_after_server = False
        if resume_server:
            if exit_code == 0 and self._offline_assets_ready():
                self._append_log("Offline assets are ready; starting the live server.")
                self._start_server()
                if self._process is None:       # it could not start (for example: the port is taken)
                    self._hide_preparing()
            else:
                self.status_label.setText("Could not prepare offline assets")
                self.workflow_status.setText(
                    "The live server was not started because offline assets could not be downloaded."
                )
                self._append_log(
                    "The live server was not started: offline asset download failed or validation did not pass."
                )

    # -- pop-ups: what is going on, and when it is done -----------------------

    def _show_preparing(self, kind: str) -> None:
        """The 'please wait' pop-up, in front of the window until the task is ready."""
        self._progress = RunProgress(kind)
        if self._preparing is None:
            self._preparing = PreparingDialog(self, self._stop_process)
        self._preparing.begin(self._progress)

    def _hide_preparing(self) -> None:
        if self._preparing is not None:
            self._preparing.end()
        self._progress = None

    def _present_result(self, dialog: ResultDialog) -> None:
        # Kept, so it is not collected while it is on screen; freed when it closes, or when
        # the next one replaces it (each is a child of the window, which would keep it).
        previous, self._result_dialog = self._result_dialog, dialog
        if previous is not None:
            try:
                previous.close()
                previous.deleteLater()
            except RuntimeError:        # already deleted
                pass
        dialog.finished.connect(lambda _result, done=dialog: self._forget_result(done))
        dialog.present()

    def _forget_result(self, dialog: ResultDialog) -> None:
        if self._result_dialog is dialog:
            self._result_dialog = None
        dialog.deleteLater()

    def _editor_link_needed(self) -> bool:
        """The private editor link is shown only when somebody needs it: other devices may connect
        (they can edit only through it), or this computer is not an editor by itself (checkbox on).
        Otherwise this computer edits without it and nobody else can connect."""
        return bool(self._editor_url) and (self._server_lan or self._server_editor_link_only)

    def _show_server_ready(self) -> None:
        """The big 'your trips are ready' window. With 'Allow other devices on my network' on, it shows
        this computer's network address (what another computer or phone types), not 127.0.0.1, which
        only works on this computer. The private editor link is added only when it is needed."""
        local_url = self._server_url
        url = local_url
        if self._server_lan:
            ip = _lan_ip()
            if ip:
                url = f"http://{ip}:{self._server_port}/"
        editor_url = self._editor_url if self._editor_link_needed() else ""
        message = ("The server is running. Click \u201cOpen trip site\u201d to see your trips in your web browser.\n\n"
                   "Keep AlbumMaker open: if you close it or stop the server, your trips go offline.")
        addresses = [("Trip site" + (" (also for other devices on your network)" if url != local_url else ""), url)]
        if editor_url:
            if self._server_editor_link_only:
                heading = "Editing link (private: editing only works in a browser opened with it; it changes every start)"
                message += ("\n\nEditing needs this link, even on this computer. Anyone with it can edit "
                            "your trips.")
            else:
                heading = ("Editing link for other devices (private: anyone with it can edit your trips; "
                           "it changes every start)")
                message += ("\n\nThis computer can edit without the link. Other devices can only look, "
                            "unless they open the editing link.")
            addresses.append((heading, editor_url))
        if not self._server_lan:
            message += ("\n\nOnly this computer can open the site. To let other computers and phones on your "
                        "network open it, turn on \u201cAllow other devices on my network to connect\u201d in "
                        "Options \u2192 Live server, then start the server again.")
        buttons = [("Open trip site", lambda: self._open_server_link(url), "serverLink", True)]
        if editor_url:
            buttons.append(("Open editing link (private)", lambda: self._open_server_link(editor_url), "serverLink", True))
        buttons.append(("Close", None, None, True))
        self._present_result(ResultDialog(self, True, "Your trips are ready!", message, buttons,
                                          addresses=addresses))

    def _show_build_done(self) -> None:
        folder = getattr(self, "_build_folder", "") or str(expand_user(self.output_dir.text().strip()))
        self._present_result(ResultDialog(
            self, True, "Your site is ready!",
            "Your static site has been created. It is saved in this folder. Put the folder on a web "
            "host to share it; its maps only work when it is opened through a web address (see Help).",
            [("Show site folder", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(folder)),
              "serverLink", True),
             ("Close", None, None, True)],
            address=folder))

    def _show_print_album_done(self) -> None:
        run = self._album_run or {}
        folder = (run.get("folder") or self.output_dir.text()).strip()
        provider = run.get("provider") or self.album_provider_combo.currentData() or "fotofabriek"
        try:
            profile = album_format(provider, run.get("format") or "")
        except ValueError:
            profile = None
        if provider == "fotofabriek":
            product = f" ({profile.label})" if profile else ""
            message = (
                f"The Fotofabriek interior and cover PDFs{product} are saved in this folder. "
                "Upload both files for the same product and page count, and review "
                "the uploader preview before ordering."
            )
            if profile is not None and profile.first_page_left:
                message += (
                    " A layflat book starts on a left page, so the interior PDF has a blank first "
                    "and last page: it has two more pages than the page images in the pages folder."
                )
        elif provider == "cewe":
            message = (
                "The CEWE-sized interior and cover PDFs are saved in this folder. Their dimensions "
                "and spine width use archived CEWE template data; direct PDF upload/import is not verified. "
                "Confirm the current CEWE workflow before ordering."
            )
        elif provider == "smartphoto":
            message = (
                "The smartphoto page JPGs are saved in the pages folder at the selected book size. "
                "Upload them in order to the smartphoto online editor, choose the same size and "
                "cover type, and review the editor preview before ordering."
            )
            if profile is not None and profile.cover_type == "spiral":
                message += (" A ring-bound book has no spine; the rings cover part of the bound "
                            "edge, so check that nothing important sits close to it.")
        else:
            message = (
                "The Albelli page JPGs are saved in the pages folder at the selected book size. "
                "Upload them in order to the Albelli online editor, choose the same size, select "
                "your cover and binding, and review the editor preview before ordering."
            )
        self._present_result(ResultDialog(
            self, True, "Your print album is ready!",
            message,
            [("Show album folder", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(folder)),
              "serverLink", True)]
            + ([("Start live server again", lambda: QTimer.singleShot(0, self._start_server),
                 None, True)] if self._album_after_server else [])
            + [("Close", None, None, True)],
            address=folder))

    def _show_problem(self, kind: str, was_ready: bool, detail: str = "") -> None:
        """A task did not finish: say so in front of everything, and say where to look."""
        if kind == "server":
            title = "The server stopped unexpectedly" if was_ready else "The server could not start"
        elif kind == "build":
            title = "The site could not be created completely"
        elif kind == "print album":
            title = "The print album could not be exported completely"
        else:
            title = "AlbumMaker could not get ready"
        if not detail:
            detail = self._last_problem or "Something went wrong."
        if kind == "offline assets":
            detail = "The map and font files could not be downloaded, so the server was not started."
            if self._last_problem:
                detail += f"\n\n{self._last_problem}"
        buttons = [("Show activity", lambda: self.activity_toggle.setChecked(True), None, True),
                   ("Close", None, None, True)]
        if kind == "print album" and self._search_offered and not self._searched_books:
            self._offer_book_search(detail)
            return
        if kind == "print album":
            use = []
            for provider, key, pages, spreads in self._suggested_books[:3]:
                try:
                    name = album_format(provider, key).label
                except ValueError:
                    continue
                use.append((f"Use {name} ({pages} pages)",
                            # a click passes "checked" first: keep it out of the real arguments
                            lambda _checked=False, p=provider, k=key, s=spreads: QTimer.singleShot(
                                0, lambda: self._use_suggested_book(p, k, s)),
                            None, True))
            buttons = use + buttons
        self._present_result(ResultDialog(
            self, False, title, f"{detail}\n\nThe Activity log has the details.", buttons))

    def _ask_keep_searching(self, checked: str, total: str, found: str) -> None:
        """The search for a book has run for a while: let the user decide whether to go on."""
        process = self._process
        if process is None or process.state() == QProcess.ProcessState.NotRunning:
            return
        text = (f"AlbumMaker has checked {checked} of {total} books and found {found} that fit "
                f"your album so far.\n\nKeep searching for another 3 minutes?")
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Still looking for a book that fits")
        box.setText(text)
        box.setInformativeText("If you stop, the problem window lists what was found and the "
                               "ways to reduce the page count.")
        keep = box.addButton("Keep searching", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Stop searching", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if process.state() == QProcess.ProcessState.NotRunning:
            return                       # stopped meanwhile
        process.write(b"y\n" if box.clickedButton() is keep else b"n\n")

    def _offer_book_search(self, detail: str) -> None:
        """The album does not fit the chosen book: ask before searching the other books."""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("The album does not fit this book")
        box.setText(f"{detail}\n\nShould AlbumMaker look for a book your album does fit in?")
        box.setInformativeText(
            "It plans your album for the other books one by one. This can take a few minutes, "
            "and the window shows which book it is checking. You can stop it at any time.")
        search = box.addButton("Search for a book", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Not now", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is search:
            QTimer.singleShot(0, lambda: self._export_print_album(find_books=True))
        else:
            self._search_offered = False
            self._show_problem("print album", False, detail)

    def _use_suggested_book(self, provider: str, format_key: str, spreads: str) -> None:
        """Pick a book the album fits in (from the problem pop-up) and export again."""
        if self.album_provider_combo.findData(provider) < 0:
            return
        self._album_format_by_provider[provider] = format_key
        if self.album_provider_combo.currentData() == provider:
            self._update_album_formats(format_key)
        else:
            self.album_provider_combo.setCurrentIndex(self.album_provider_combo.findData(provider))
        self.album_spreads_combo.setCurrentIndex(
            max(0, self.album_spreads_combo.findData(spreads)))
        self._export_print_album()

    def _cleanup_process(self) -> None:
        if self._process:
            self._process.deleteLater()
        self._process = None
        self._process_group = False
        self._process_kind = ""

    def _stop_process(self) -> None:
        if self._process and self._process.state() != QProcess.ProcessState.NotRunning:
            self._stopping = True
            if self._preparing is not None and self._preparing.isVisible():
                self._preparing.stopping()
            self.status_label.setText("Stopping…")
            self._append_log("Requesting process shutdown…")
            # bound to this process: by the time a timer fires, the task may have stopped
            # and a new one (the server started again) may be running, which must not be touched
            stopping = self._process
            if self._graceful_stop and self._close_input(stopping):
                # The server stops by itself once its input is closed, and the packaged
                # helper's launcher then removes its unpacked files (which a forced stop,
                # the only kind Windows has, would leave behind in the temp folder).
                QTimer.singleShot(3000, lambda: self._terminate_if_running(stopping))
            else:
                self._terminate_process()
                QTimer.singleShot(3000, lambda: self._kill_if_running(stopping))
            self._update_actions()

    @staticmethod
    def _close_input(process) -> bool:
        """Close the task's input (how a server started with --stop-on-stdin-eof is asked
        to stop). False if that could not be done."""
        try:
            process.closeWriteChannel()
        except RuntimeError:            # the process object is already gone
            return False
        return True

    def _terminate_if_running(self, process: Optional[QProcess] = None) -> None:
        """The task did not stop after its input was closed: stop it the usual way."""
        if process is not None and process is not self._process:
            return
        if self._process and self._process.state() != QProcess.ProcessState.NotRunning:
            self._append_log("The server did not stop by itself; stopping it.")
            self._terminate_process()
            stopping = self._process
            QTimer.singleShot(3000, lambda: self._kill_if_running(stopping))

    def _kill_if_running(self, process: Optional[QProcess] = None) -> None:
        """Kill the task if it is still running. With `process`, only if that is still
        the running task."""
        if process is not None and process is not self._process:
            return
        if self._process and self._process.state() != QProcess.ProcessState.NotRunning:
            self._append_log("Process did not stop in time; terminating it.")
            self._kill_process_tree()

    def _signal_process_group(self, signal_number: int) -> bool:
        """Send a signal to the task's whole process group (macOS and Linux, when
        the task was started in its own session). False if that was not possible."""
        process = self._process
        if not self._process_group or process is None:
            return False
        if process.state() == QProcess.ProcessState.NotRunning:
            return False
        pid = process.processId()
        if pid <= 0:
            return False
        try:
            # the task is its session's leader, so its process group id is its pid
            os.killpg(pid, signal_number)
        except OSError:
            return False
        return True

    def _terminate_process(self) -> None:
        """Ask the running task, and everything it started, to stop."""
        if self._process is None:
            return
        if sys.platform == "win32":
            # terminate() does nothing to a program without a window, so end the
            # whole process tree at once (the helper runs as a launcher + child).
            self._kill_process_tree()
        elif not self._signal_process_group(signal.SIGTERM):
            self._process.terminate()

    def _kill_process_tree(self) -> None:
        """Kill the running task and everything it started. The packaged helper is a
        PyInstaller launcher plus a child; killing only the launcher would leave the
        real server running and holding its port."""
        process = self._process
        if process is None:
            return
        if sys.platform != "win32":
            # SIGKILL cannot be passed on by the launcher, so kill the whole group
            self._signal_process_group(signal.SIGKILL)
        elif process.processId():
            # taskkill ends the launcher too. Not waited for here (that would freeze the
            # window), and the launcher is not killed straight away either: taskkill finds
            # the real server as the launcher's child, which it could not once that is gone.
            try:
                subprocess.Popen(
                    [_taskkill_path(), "/PID", str(process.processId()), "/T", "/F"],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except (OSError, ValueError):
                pass
            else:
                QTimer.singleShot(1500, lambda: _kill_quietly(process))
                return
        process.kill()

    def _update_actions(self) -> None:
        running = bool(self._process and self._process.state() != QProcess.ProcessState.NotRunning)
        self.offline_button.setEnabled(not running)
        if running:
            self._update_workflow()
        else:
            self._update_server_setup()      # ends with _update_workflow()

    def _update_server_setup(self, *_args) -> None:
        assets_ready = self._offline_assets_ready()
        cache_configured = bool(self.index_cache.text().strip())
        tile_cache_configured = bool(self.tile_cache.text().strip())
        self.offline_status.setText(
            f"Offline assets are ready in {VENDOR_DIR}."
            if assets_ready
            else (
                self._offline_asset_error
                or f"Offline assets are missing from {VENDOR_DIR}; they will download automatically when the live server starts."
            )
        )
        self.offline_button.setText(
            "Refresh offline assets" if assets_ready else "Download offline assets"
        )
        requirements = []
        if not cache_configured:
            requirements.append("Choose a metadata cache folder")
        if not tile_cache_configured:
            requirements.append("choose a map tile cache folder")
        if requirements:
            self.server_setup_status.setText(
                "To start the live server, " + " and ".join(requirements) + "."
            )
        else:
            status = "Server setup is complete. The cache folders will be created if needed."
            if not assets_ready and not self._offline_asset_error:
                status += " Missing offline assets will download automatically when you start the server."
            self.server_setup_status.setText(status)
        self._update_workflow()

    def _unsaved_changes(self) -> bool:
        """True when saving is blocked and the settings differ from those at startup."""
        if not self._save_blocked_reason:
            return False
        try:
            return validate_settings(self._settings_from_ui()) != self._startup_settings
        except SettingsError:
            return True

    def closeEvent(self, event) -> None:
        self._save_timer.stop()
        if self._unsaved_changes():
            answer = QMessageBox.question(
                self, "Settings not saved",
                "Your changes to the settings were not saved, because the damaged settings "
                f"file could not be moved aside:\n{self._save_blocked_reason}\n\nClose anyway?",
                QMessageBox.StandardButton.Close | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            if answer != QMessageBox.StandardButton.Close:
                event.ignore()
                return
        elif not self._save_from_ui():
            answer = QMessageBox.question(
                self, "Settings not saved",
                "The latest settings could not be saved. Close anyway?",
                QMessageBox.StandardButton.Close | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            if answer != QMessageBox.StandardButton.Close:
                event.ignore()
                return
        if self._process and self._process.state() != QProcess.ProcessState.NotRunning:
            # Stopped on purpose: waitForFinished delivers `finished` right here, and the
            # task must not be reported as failed, nor a waiting server started, while
            # the window closes.
            self._stopping = True
            self._pending_server_start = False
            process = self._process
            if not (self._graceful_stop and self._close_input(process) and process.waitForFinished(3000)):
                self._terminate_process()
                if not process.waitForFinished(2500):
                    self._kill_process_tree()
                    process.waitForFinished(1000)
        event.accept()


def _same_path_key(path: str) -> str:
    """`path` in a form that compares equal for the same folder written the same way,
    without asking the disk (case is ignored where the file system usually does)."""
    key = os.path.normpath(os.path.abspath(path))
    return key.casefold() if sys.platform in ("win32", "darwin") else key


def _lan_ip() -> Optional[str]:
    """This computer's address on the local network (what another device types), or None."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("8.8.8.8", 80))      # no packet is sent; this only picks the outgoing interface
            return probe.getsockname()[0]
    except OSError:
        return None


def _port_in_use(port: int) -> bool:
    """True when something on this computer already accepts connections on the port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.5)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def _install_error_log() -> None:
    """The packaged app has no console, so an unexpected error would vanish.
    Save it to a log file next to the settings and show it in a message box."""
    log_path = settings_path().parent / "albummaker-gui-error.log"

    def hook(kind, value, trace) -> None:
        text = "".join(traceback.format_exception(kind, value, trace))
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with log_path.open("a", encoding="utf-8") as stream:
                stream.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S}  AlbumMaker {__version__}\n{text}\n")
        except OSError:
            pass
        try:
            QMessageBox.critical(
                None, "AlbumMaker error",
                f"An unexpected error occurred:\n\n{value}\n\nDetails were saved to:\n{log_path}",
            )
        except Exception:
            pass

    sys.excepthook = hook


def main() -> int:
    if "--version" in sys.argv[1:]:
        print(f"AlbumMaker {__version__}")
        return 0
    if getattr(sys, "frozen", False):
        _install_error_log()
    _startup.mark("main() started")
    app = QApplication(sys.argv)
    app.setApplicationName("AlbumMaker")
    app.setOrganizationName("AlbumMaker")
    app.setWindowIcon(_application_icon())
    _startup.mark("QApplication and icon ready")
    instance_lock = _single_instance_lock()
    if instance_lock is None:
        QMessageBox.information(
            None, "AlbumMaker is already open",
            "AlbumMaker is already running. Switch to its window (look in the taskbar or Dock).\n\n"
            "Two windows would overwrite each other's settings and trip list.")
        return 0
    loaded = load_settings_or_recover()
    _startup.mark("settings file read")
    # Before the window exists, so the style sheet does not have to restyle it afterwards.
    theme = loaded.settings.get("appearance", {}).get("theme")
    apply_theme(theme if theme in THEME_STYLES else "dark")
    _startup.mark("theme applied")
    blocked = "" if loaded.can_save else (loaded.save_blocked or loaded.move_error or "unknown error")
    # The packaged app includes the map library and fonts: put them in place
    # before the window checks whether the live server is ready to start.
    from ..offline import install_bundled_assets
    bundled = install_bundled_assets()
    _startup.mark("bundled assets checked")
    window = _startup.build(lambda: MainWindow(loaded.settings, save_blocked_reason=blocked))
    _startup.mark("MainWindow created")
    if bundled:
        window._append_log("Installed the map library and fonts included with the app.")
    window.show()
    _startup.mark("window.show() returned")

    def after_show() -> None:
        # Only now is the window frame known (on X11 it is not right after show()).
        window._fit_to_screen()
        if loaded.recovered:
            message = settings_recovery_message(loaded)
            window._append_log("Settings problem: " + message.replace("\n\n", " ").replace("\n", " "))
            QMessageBox.warning(window, "AlbumMaker settings were reset", message)
        if loaded.notes:                # adjusted while reading, nothing reset; rare, so said once
            for note in loaded.notes:
                window._append_log("Settings: " + note)
            QMessageBox.information(window, "AlbumMaker settings", "\n\n".join(loaded.notes))
        window._check_ffmpeg_at_startup()
        _startup.mark("first event-loop turn done (after_show)")
        _startup.write()

    QTimer.singleShot(0, after_show)
    try:
        return app.exec()
    finally:
        instance_lock.unlock()
