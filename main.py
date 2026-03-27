import sys
import os
import time
import threading
import re
import ctypes
import sounddevice as sd
from utils.voice_engine import start_recording, stop_and_get_result, get_last_recording_error
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QGroupBox, QMessageBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QMainWindow,
    QComboBox, QCheckBox, QInputDialog, QDialog, QDialogButtonBox,
    QFormLayout, QSpinBox, QDoubleSpinBox, QFrame, QTabWidget, QTextEdit,
)
from PySide6.QtCore import Qt, Signal, Slot, QTimer, QSignalBlocker
from PySide6.QtGui import QAction, QActionGroup, QFont, QIcon, QPixmap, QColor

from utils.i18n import tr, set_lang, current_lang
from utils.theme import get_style, set_theme, current_theme, theme_color
from utils.voice_listener import VoiceListener
from utils.profile_store import ProfileStore, Profile, Binding, DEFAULT_KWS_CONFIG
from utils.keystroke_recorder import KeystrokeRecorderDialog
from utils.window_watcher import WindowProfileWatcher, list_open_windows
from utils.windows_security import (
    get_current_process_integrity_level,
    get_window_process_integrity_level,
    is_integrity_level_elevated,
)

ICO_REFRESH  = "\u27F3"
ICO_SAVE     = "\u2713"
ICO_PLAY     = "\u25B6"
ICO_STOP     = "\u25A0"
ICO_PLUS     = "+"
ICO_DELETE   = "\u2715"
ICO_REC      = "\u25CF"
ICO_TRASH    = "\U0001F5D1"
ICO_INFO     = "\u2139"
ICO_SUN      = "\u2600"
ICO_MOON     = "\u263E"
ICO_BINDINGS = "\U0001F3AF"
ICO_SETTINGS = "\u2699"
ICO_MIC      = "\U0001F3A4"
ICO_RECORDER = "\U0001F3B9"
ICO_TARGET   = "\U0001FA9F"


def get_resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    else:
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path)


def _list_input_devices():
    devices = sd.query_devices()
    hostapis = sd.query_hostapis()
    result = []
    for i, dev in enumerate(devices):
        if dev['max_input_channels'] <= 0:
            continue
        api_name = hostapis[dev['hostapi']]['name'] if dev['hostapi'] < len(hostapis) else ""
        if 'DirectSound' in api_name:
            continue
        name = dev['name']
        if 'WASAPI' in api_name:
            name += ' [WASAPI]'
        result.append((i, name))
    return result


# ================= Settings Panel =================

class PerformanceSettingsPanel(QWidget):
    def __init__(self, profile=None, parent=None):
        super().__init__(parent)
        self._desc_labels: list[QLabel] = []
        self._build_ui()
        self.load_profile(profile)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.audio_group = QGroupBox()
        audio_form = QFormLayout()
        audio_form.setLabelAlignment(Qt.AlignTop | Qt.AlignRight)

        self.blocksize_label = QLabel()
        self.blocksize_combo = QComboBox()
        for v in (256, 512, 1024, 2048):
            self.blocksize_combo.addItem(str(v), v)
        self.blocksize_desc = QLabel()
        audio_form.addRow(self.blocksize_label, self._wrap(self.blocksize_combo, self.blocksize_desc))

        self.target_volume_label = QLabel()
        self.target_volume_spin = QDoubleSpinBox()
        self.target_volume_spin.setRange(0.1, 0.5)
        self.target_volume_spin.setDecimals(2)
        self.target_volume_spin.setSingleStep(0.05)
        self.target_volume_desc = QLabel()
        audio_form.addRow(self.target_volume_label, self._wrap(self.target_volume_spin, self.target_volume_desc))

        self.max_gain_label = QLabel()
        self.max_gain_spin = QDoubleSpinBox()
        self.max_gain_spin.setRange(5.0, 20.0)
        self.max_gain_spin.setDecimals(1)
        self.max_gain_spin.setSingleStep(0.5)
        self.max_gain_desc = QLabel()
        audio_form.addRow(self.max_gain_label, self._wrap(self.max_gain_spin, self.max_gain_desc))

        self.audio_group.setLayout(audio_form)
        layout.addWidget(self.audio_group)

        self.engine_group = QGroupBox()
        engine_form = QFormLayout()
        engine_form.setLabelAlignment(Qt.AlignTop | Qt.AlignRight)

        self.num_threads_label = QLabel()
        self.num_threads_spin = QSpinBox()
        self.num_threads_spin.setRange(1, 8)
        self.num_threads_desc = QLabel()
        engine_form.addRow(self.num_threads_label, self._wrap(self.num_threads_spin, self.num_threads_desc))

        self.max_paths_label = QLabel()
        self.max_paths_spin = QSpinBox()
        self.max_paths_spin.setRange(1, 8)
        self.max_paths_desc = QLabel()
        engine_form.addRow(self.max_paths_label, self._wrap(self.max_paths_spin, self.max_paths_desc))

        self.engine_group.setLayout(engine_form)
        layout.addWidget(self.engine_group)

        hw_layout = QHBoxLayout()
        self.hw_label = QLabel()
        self.detect_btn = QPushButton()
        self.detect_btn.setFixedWidth(120)
        self.detect_btn.clicked.connect(self._auto_configure)
        hw_layout.addWidget(self.hw_label)
        hw_layout.addStretch()
        hw_layout.addWidget(self.detect_btn)
        layout.addLayout(hw_layout)

        layout.addStretch()
        self.refresh_texts()
        self.refresh_theme_colors()

    def _wrap(self, widget, desc_label):
        desc_label.setWordWrap(True)
        container = QWidget()
        col = QVBoxLayout(container)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        col.addWidget(widget)
        col.addWidget(desc_label)
        self._desc_labels.append(desc_label)
        return container

    def refresh_texts(self):
        self.audio_group.setTitle(tr("group_audio_processing"))
        self.engine_group.setTitle(tr("group_recognition_engine"))
        self.blocksize_label.setText(tr("perf_blocksize"))
        self.blocksize_combo.setToolTip(tr("perf_blocksize_tip"))
        self.blocksize_desc.setText(tr("perf_blocksize_desc"))
        self.target_volume_label.setText(tr("perf_target_vol"))
        self.target_volume_desc.setText(tr("perf_target_vol_desc"))
        self.max_gain_label.setText(tr("perf_max_gain"))
        self.max_gain_desc.setText(tr("perf_max_gain_desc"))
        self.num_threads_label.setText(tr("perf_threads"))
        self.num_threads_desc.setText(tr("perf_threads_desc"))
        self.max_paths_label.setText(tr("perf_paths"))
        self.max_paths_desc.setText(tr("perf_paths_desc"))
        self.detect_btn.setText(tr("btn_auto_config"))
        self._update_hw_label()

    def refresh_theme_colors(self):
        style = f"color: {theme_color('hw_label')}; font-size: 9pt;"
        self.hw_label.setStyleSheet(style)
        for lbl in self._desc_labels:
            lbl.setStyleSheet(style)

    def load_profile(self, profile):
        kws = dict(DEFAULT_KWS_CONFIG)
        if profile is not None:
            kws.update(profile.kws or {})
        idx = self.blocksize_combo.findData(int(kws.get("blocksize", 512)))
        self.blocksize_combo.setCurrentIndex(idx if idx >= 0 else 1)
        self.target_volume_spin.setValue(float(kws.get("target_volume", 0.3)))
        self.max_gain_spin.setValue(float(kws.get("max_gain", 15.0)))
        self.num_threads_spin.setValue(int(kws.get("num_threads", 4)))
        self.max_paths_spin.setValue(int(kws.get("max_active_paths", 4)))

    def _available_ram_gb(self):
        try:
            import psutil
            return psutil.virtual_memory().available / (1024 ** 3)
        except Exception:
            pass
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        mem = MEMORYSTATUSEX()
        mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
            return mem.ullAvailPhys / (1024 ** 3)
        return None

    def _update_hw_label(self):
        cpu_count = os.cpu_count() or 4
        ram_gb = self._available_ram_gb()
        ram_text = f"{ram_gb:.1f} GB" if ram_gb is not None else tr("perf_ram_unknown")
        self.hw_label.setText(tr("perf_hw_info", cpu=cpu_count, ram=ram_text))

    def _auto_configure(self):
        cpu_count = os.cpu_count() or 4
        ram_gb = self._available_ram_gb()
        if ram_gb is not None and ram_gb < 4:
            threads, paths, blocksize, gain = min(2, cpu_count), 1, 1024, 12.0
        elif ram_gb is not None and ram_gb < 8:
            threads, paths, blocksize, gain = min(cpu_count // 2, 4), 2, 512, 12.0
        else:
            threads, paths, blocksize, gain = min(cpu_count // 2, 8), 4, 512, 15.0
        self.num_threads_spin.setValue(max(1, threads))
        self.max_paths_spin.setValue(paths)
        idx = self.blocksize_combo.findData(blocksize)
        if idx >= 0:
            self.blocksize_combo.setCurrentIndex(idx)
        self.target_volume_spin.setValue(0.3)
        self.max_gain_spin.setValue(gain)
        self._update_hw_label()

    def values(self):
        return {
            "num_threads": self.num_threads_spin.value(),
            "max_active_paths": self.max_paths_spin.value(),
            "blocksize": self.blocksize_combo.currentData(),
            "target_volume": round(self.target_volume_spin.value(), 2),
            "max_gain": round(self.max_gain_spin.value(), 1),
        }


class PerformanceSettingsDialog(QDialog):
    def __init__(self, profile, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("window_title_performance"))
        self.setModal(True)
        self.resize(520, 420)
        layout = QVBoxLayout(self)
        self.panel = PerformanceSettingsPanel(profile, self)
        layout.addWidget(self.panel)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self):
        return self.panel.values()


# ================= UI =================

class MacroTrainerUI(QMainWindow):
    log_signal = Signal(str)
    status_signal = Signal(str)
    vad_state_signal = Signal(bool)
    window_profile_signal = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("window_title_main"))
        self.resize(1000, 720)
        self.setMinimumSize(860, 580)

        icon_path = get_resource_path(os.path.join("assets", "zhanlong_icon.ico"))
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.listener = None
        self.listener_thread = None
        self._window_watcher = None
        self._store = ProfileStore()
        self._profile = None

        self.log_signal.connect(self._handle_log)
        self.status_signal.connect(self._handle_status)
        self.vad_state_signal.connect(self._on_vad_state)
        self.window_profile_signal.connect(self._on_window_profile_change)

        self._ensure_profiles()

        self.log_text_edit = None
        self._is_recording = False
        self._vad_speaking = False
        self.about_window = None
        self.settings_panel = None

        QTimer.singleShot(100, self.show_about)

        self._build_menu_bar()

        central = QWidget()
        self.setCentralWidget(central)
        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(0, 0, 0, 0)

        self.tabs = QTabWidget()
        central_layout.addWidget(self.tabs)

        self.bindings_tab = QWidget()
        self.listening_tab = QWidget()
        self.settings_tab = QWidget()
        self.tabs.addTab(self.bindings_tab, "")
        self.tabs.addTab(self.listening_tab, "")
        self.tabs.addTab(self.settings_tab, "")

        self._build_bindings_tab()
        self._build_listening_tab()
        self._build_settings_tab()
        self._build_status_bar()

        self._populate_mic_list()
        self._populate_target_windows()
        self._load_profiles()
        self._retranslate()

    # ==========================================
    # Build UI
    # ==========================================

    def _build_menu_bar(self):
        self.file_menu = self.menuBar().addMenu("")
        self.view_menu = self.menuBar().addMenu("")
        self.help_menu = self.menuBar().addMenu("")

        self.action_new_profile = QAction(self)
        self.action_new_profile.triggered.connect(self.create_profile)
        self.action_delete_profile = QAction(self)
        self.action_delete_profile.triggered.connect(self.delete_profile)
        self.action_exit = QAction(self)
        self.action_exit.triggered.connect(QApplication.instance().quit)

        self.file_menu.addAction(self.action_new_profile)
        self.file_menu.addAction(self.action_delete_profile)
        self.file_menu.addSeparator()
        self.file_menu.addAction(self.action_exit)

        self.action_theme_toggle = QAction(self)
        self.action_theme_toggle.triggered.connect(self._toggle_theme)
        self.view_menu.addAction(self.action_theme_toggle)

        self.language_menu = self.view_menu.addMenu("")
        self.language_group = QActionGroup(self)
        self.language_group.setExclusive(True)

        self.action_lang_zh = QAction(self)
        self.action_lang_zh.setCheckable(True)
        self.action_lang_zh.triggered.connect(lambda: self._set_language("zh"))
        self.language_group.addAction(self.action_lang_zh)
        self.language_menu.addAction(self.action_lang_zh)

        self.action_lang_en = QAction(self)
        self.action_lang_en.setCheckable(True)
        self.action_lang_en.triggered.connect(lambda: self._set_language("en"))
        self.language_group.addAction(self.action_lang_en)
        self.language_menu.addAction(self.action_lang_en)

        self.action_about = QAction(self)
        self.action_about.triggered.connect(self.show_about)
        self.help_menu.addAction(self.action_about)

    def _build_bindings_tab(self):
        main_layout = QVBoxLayout(self.bindings_tab)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(16, 16, 16, 16)

        # Mic
        mic_layout = QHBoxLayout()
        self.mic_label = QLabel()
        self.mic_label.setObjectName("section_label")
        self.mic_combo = QComboBox()
        self.mic_refresh = QPushButton(ICO_REFRESH)
        self.mic_refresh.setFixedWidth(36)
        self.mic_refresh.clicked.connect(self._populate_mic_list)
        mic_layout.addWidget(self.mic_label)
        mic_layout.addWidget(self.mic_combo, 1)
        mic_layout.addWidget(self.mic_refresh)
        main_layout.addLayout(mic_layout)

        # Profile bar
        profile_layout = QHBoxLayout()
        profile_layout.setSpacing(8)
        self.profile_label = QLabel()
        self.profile_label.setObjectName("section_label")
        self.profile_combo = QComboBox()
        self.profile_combo.currentIndexChanged.connect(self._on_profile_changed)
        self.profile_new_btn = QPushButton()
        self.profile_new_btn.setObjectName("btn_new")
        self.profile_new_btn.clicked.connect(self.create_profile)
        self.profile_delete_btn = QPushButton()
        self.profile_delete_btn.setObjectName("btn_del_profile")
        self.profile_delete_btn.clicked.connect(self.delete_profile)
        profile_layout.addWidget(self.profile_label)
        profile_layout.addWidget(self.profile_combo, 1)
        profile_layout.addWidget(self.profile_new_btn)
        profile_layout.addWidget(self.profile_delete_btn)
        main_layout.addLayout(profile_layout)

        # Add binding
        self.add_group = QGroupBox()
        add_layout = QVBoxLayout(self.add_group)

        row1 = QHBoxLayout()
        self.lbl_name = QLabel()
        self.lbl_name.setObjectName("section_label")
        self.lbl_name.setFixedWidth(70)
        self.input_name = QLineEdit()
        row1.addWidget(self.lbl_name)
        row1.addWidget(self.input_name)
        add_layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.lbl_keys = QLabel()
        self.lbl_keys.setObjectName("section_label")
        self.lbl_keys.setFixedWidth(70)
        self.input_keys = QLineEdit()
        self.input_keys.setFont(QFont("Consolas", 10))
        self.recorder_btn = QPushButton()
        self.recorder_btn.clicked.connect(self._open_keystroke_recorder)
        row2.addWidget(self.lbl_keys)
        row2.addWidget(self.input_keys)
        row2.addWidget(self.recorder_btn)
        add_layout.addLayout(row2)

        row3 = QHBoxLayout()
        self.lbl_voice = QLabel()
        self.lbl_voice.setObjectName("section_label")
        self.lbl_voice.setFixedWidth(70)
        self.input_voice = QLineEdit()
        self.btn_mic = QPushButton(ICO_REC)
        self.btn_mic.setObjectName("btn_rec")
        self.btn_mic.setFixedSize(40, 40)
        self.btn_mic.pressed.connect(self.on_mic_pressed)
        self.btn_mic.released.connect(self.on_mic_released)
        row3.addWidget(self.lbl_voice)
        row3.addWidget(self.input_voice)
        row3.addWidget(self.btn_mic)
        add_layout.addLayout(row3)

        row4 = QHBoxLayout()
        self.lbl_score = QLabel()
        self.lbl_score.setObjectName("section_label")
        self.lbl_score.setFixedWidth(70)
        self.input_score = QLineEdit()
        self.input_score.setPlaceholderText("1.5")
        self.input_score.setFixedWidth(80)
        self.lbl_threshold = QLabel()
        self.lbl_threshold.setObjectName("section_label")
        self.lbl_threshold.setFixedWidth(70)
        self.input_threshold = QLineEdit()
        self.input_threshold.setPlaceholderText("0.2")
        self.input_threshold.setFixedWidth(80)
        row4.addWidget(self.lbl_score)
        row4.addWidget(self.input_score)
        row4.addWidget(self.lbl_threshold)
        row4.addWidget(self.input_threshold)
        row4.addStretch()
        add_layout.addLayout(row4)

        main_layout.addWidget(self.add_group)

        # Action buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        self.btn_save_all = QPushButton()
        self.btn_save_all.setObjectName("btn_save")
        self.btn_save_all.clicked.connect(self.save_macro)
        btn_layout.addWidget(self.btn_save_all)
        btn_layout.addStretch()
        main_layout.addLayout(btn_layout)

        # Bindings table
        self.table_widget = QTableWidget()
        self.table_widget.setColumnCount(6)
        self.table_widget.setHorizontalHeaderLabels(["", "", "", "", "", ""])

        header = self.table_widget.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        header.setSectionResizeMode(4, QHeaderView.Fixed)
        header.setSectionResizeMode(5, QHeaderView.Fixed)

        self.table_widget.setColumnWidth(0, 120)
        self.table_widget.setColumnWidth(3, 65)
        self.table_widget.setColumnWidth(4, 75)
        self.table_widget.setColumnWidth(5, 55)

        self.table_widget.setAlternatingRowColors(True)
        self.table_widget.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table_widget.verticalHeader().setVisible(False)
        self.table_widget.verticalHeader().setDefaultSectionSize(32)
        self.table_widget.cellChanged.connect(self.on_cell_changed)

        main_layout.addWidget(self.table_widget, 1)

    def _build_listening_tab(self):
        layout = QVBoxLayout(self.listening_tab)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # Listen button + VAD
        top_row = QHBoxLayout()
        top_row.setSpacing(10)
        self.listen_btn = QPushButton()
        self.listen_btn.setObjectName("btn_listen")
        self.listen_btn.clicked.connect(self.toggle_listen)
        self.vad_checkbox = QCheckBox()
        self.vad_checkbox.toggled.connect(self._on_vad_toggled)
        top_row.addWidget(self.listen_btn)
        top_row.addWidget(self.vad_checkbox)
        top_row.addStretch()
        layout.addLayout(top_row)

        # Target window
        target_layout = QHBoxLayout()
        target_layout.setSpacing(8)
        self.target_label = QLabel()
        self.target_label.setObjectName("section_label")
        self.target_window_combo = QComboBox()
        self.target_window_combo.currentIndexChanged.connect(self._on_target_window_changed)
        self.target_refresh_btn = QPushButton(ICO_REFRESH)
        self.target_refresh_btn.setFixedWidth(36)
        self.target_refresh_btn.clicked.connect(self._populate_target_windows)
        self.target_elevation_label = QLabel("")
        self.target_elevation_label.setStyleSheet("font-size: 9pt;")
        target_layout.addWidget(self.target_label)
        target_layout.addWidget(self.target_window_combo, 1)
        target_layout.addWidget(self.target_refresh_btn)
        target_layout.addWidget(self.target_elevation_label)
        layout.addLayout(target_layout)

        # Admin banner
        self.admin_banner = QFrame()
        self.admin_banner.setStyleSheet(
            f"QFrame {{ background-color: {theme_color('banner_bg')}; border-radius: 6px; padding: 6px 12px; }}"
        )
        banner_layout = QHBoxLayout(self.admin_banner)
        banner_layout.setContentsMargins(8, 4, 8, 4)
        self.admin_banner_label = QLabel()
        self.admin_banner_label.setStyleSheet(
            f"color: {theme_color('banner_fg')}; font-weight: bold; font-size: 9pt;"
        )
        banner_close = QPushButton(ICO_DELETE)
        banner_close.setFixedSize(24, 24)
        banner_close.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {theme_color('banner_fg')}; font-weight: bold; border: none; }}"
            "QPushButton:hover { color: #f38ba8; }"
        )
        banner_close.clicked.connect(lambda: self.admin_banner.hide())
        banner_layout.addWidget(self.admin_banner_label, 1)
        banner_layout.addWidget(banner_close)
        self.admin_banner.hide()
        layout.addWidget(self.admin_banner)

        # Execution mode
        exec_row = QHBoxLayout()
        self.exec_mode_label = QLabel()
        self.exec_mode_combo = QComboBox()
        self.exec_mode_combo.addItem("", "queue")
        self.exec_mode_combo.addItem("", "latest")
        self.exec_mode_combo.addItem("", "dedup")
        self.exec_mode_combo.addItem("", "instant")
        self.exec_mode_combo.setCurrentIndex(0)
        self.exec_mode_combo.currentIndexChanged.connect(self._on_exec_mode_changed)
        exec_row.addWidget(self.exec_mode_label)
        exec_row.addWidget(self.exec_mode_combo, 1)
        layout.addLayout(exec_row)

        self.exec_mode_desc_label = QLabel()
        self.exec_mode_desc_label.setWordWrap(True)
        self.exec_mode_desc_label.setStyleSheet("font-size: 9pt; color: #888;")
        layout.addWidget(self.exec_mode_desc_label)

        # Embedded log
        self.log_text_edit = QTextEdit()
        self.log_text_edit.setReadOnly(True)
        self.log_text_edit.setStyleSheet("""
            QTextEdit {
                font-family: Consolas, Courier, monospace;
                font-size: 10pt;
            }
        """)
        layout.addWidget(self.log_text_edit, 1)

        log_actions = QHBoxLayout()
        log_actions.addStretch()
        self.clear_log_btn = QPushButton()
        self.clear_log_btn.clicked.connect(self.log_text_edit.clear)
        log_actions.addWidget(self.clear_log_btn)
        layout.addLayout(log_actions)

    def _build_settings_tab(self):
        layout = QVBoxLayout(self.settings_tab)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        self.settings_panel = PerformanceSettingsPanel(self._profile, self.settings_tab)
        layout.addWidget(self.settings_panel)

        save_row = QHBoxLayout()
        save_row.addStretch()
        self.settings_save_btn = QPushButton()
        self.settings_save_btn.clicked.connect(self._save_settings_from_panel)
        save_row.addWidget(self.settings_save_btn)
        layout.addLayout(save_row)

    def _build_status_bar(self):
        self.status_listener_label = QLabel()
        self.status_vad_label = QLabel()
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().addWidget(self.status_listener_label, 1)
        self.statusBar().addPermanentWidget(self.status_vad_label)
        self._refresh_status_bar()

    # ==========================================
    # Microphone
    # ==========================================

    def _populate_mic_list(self):
        current_data = self.mic_combo.currentData()
        blocker = QSignalBlocker(self.mic_combo)
        self.mic_combo.clear()
        self.mic_combo.addItem(tr("combo_system_default"), None)
        devices = _list_input_devices()
        restore_idx = 0
        for i, (dev_id, name) in enumerate(devices):
            self.mic_combo.addItem(name, dev_id)
            if dev_id == current_data:
                restore_idx = i + 1
        self.mic_combo.setCurrentIndex(restore_idx)
        del blocker

    def _selected_device(self):
        return self.mic_combo.currentData()

    # ==========================================
    # Profile
    # ==========================================

    def _ensure_profiles(self):
        names = self._store.list_profiles()
        legacy_skills = "./utils/skills.json"
        legacy_keywords = "./model/keywords_invoker.txt"

        if not names and os.path.exists(legacy_skills) and os.path.exists(legacy_keywords):
            migrated = self._store.migrate_legacy(legacy_skills, legacy_keywords)
            self._store.save_profile(migrated)
            self._profile = migrated
            return

        if not names:
            default = Profile(name="default", kws=dict(DEFAULT_KWS_CONFIG))
            self._store.save_profile(default)
            self._profile = default
            return

        if self._profile is None or self._profile.name not in names:
            self._profile = self._store.load_profile(names[0])

    def _load_profiles(self, preferred=None):
        names = self._store.list_profiles()
        if not names:
            default = Profile(name="default", kws=dict(DEFAULT_KWS_CONFIG))
            self._store.save_profile(default)
            self._profile = default
            names = [default.name]

        target = preferred or (self._profile.name if self._profile else names[0])
        if target not in names:
            target = names[0]

        blocker = QSignalBlocker(self.profile_combo)
        self.profile_combo.clear()
        self.profile_combo.addItems(names)
        self.profile_combo.setCurrentIndex(names.index(target))
        del blocker

        self._on_profile_changed(self.profile_combo.currentIndex())

    @Slot(int)
    def _on_profile_changed(self, index):
        if index < 0:
            return
        name = self.profile_combo.itemText(index).strip()
        if not name:
            return

        self._profile = self._store.load_profile(name)

        blocker = QSignalBlocker(self.vad_checkbox)
        self.vad_checkbox.setChecked(bool((self._profile.vad or {}).get("enabled", False)))
        del blocker

        self.refresh_list()
        self._on_vad_state(False)

        if self.settings_panel is not None:
            self.settings_panel.load_profile(self._profile)

        if self._window_watcher is not None:
            self._window_watcher.current_profile = self._profile.name

        if self.listener and self.listener.is_running:
            self.listener.reload_profile(self._profile)

    def create_profile(self):
        current = self._profile.name if self._profile else "default"
        name, ok = QInputDialog.getText(self, tr("window_title_new_profile"), tr("dialog_new_profile_label"), text=f"{current}_copy")
        if not ok:
            return
        name = name.strip()
        if not name:
            QMessageBox.warning(self, tr("dialog_error"), tr("msg_profile_name_empty"))
            return
        if name.lower() == "window_rules":
            QMessageBox.warning(self, tr("dialog_error"), tr("msg_reserved_name"))
            return
        if name.lower() in [p.lower() for p in self._store.list_profiles()]:
            QMessageBox.warning(self, tr("dialog_error"), tr("msg_profile_exists", name=name))
            return

        new_profile = Profile(
            name=name,
            kws=dict(self._profile.kws or {}) if self._profile else dict(DEFAULT_KWS_CONFIG),
            vad=self._build_vad_config(),
            bindings=[],
        )
        self._store.save_profile(new_profile)
        self._profile = new_profile
        self._load_profiles(name)

    def delete_profile(self):
        if self._profile is None:
            return
        name = self._profile.name
        reply = QMessageBox.question(self, tr("dialog_confirm"), tr("msg_delete_profile", name=name))
        if reply != QMessageBox.Yes:
            return

        path = self._store._profile_path(name)
        if os.path.exists(path):
            os.remove(path)

        remaining = self._store.list_profiles()
        if not remaining:
            default = Profile(name="default", kws=dict(DEFAULT_KWS_CONFIG))
            self._store.save_profile(default)
            self._profile = default
            self._load_profiles(default.name)
            return

        self._profile = self._store.load_profile(remaining[0])
        self._load_profiles(self._profile.name)

    def show_performance_settings(self):
        if self._profile is None:
            return
        dialog = PerformanceSettingsDialog(self._profile, self)
        if dialog.exec() != QDialog.Accepted:
            return
        self._save_kws_values(dialog.values())
        if self.settings_panel is not None:
            self.settings_panel.load_profile(self._profile)

    def _save_kws_values(self, values):
        if self._profile is None:
            return
        kws = dict(self._profile.kws or {})
        kws.update(values)
        self._profile.kws = kws
        self._store.save_profile(self._profile)
        if self.listener and self.listener.is_running:
            self.listener.reload_profile(self._profile)
        self.statusBar().showMessage(tr("dialog_saved"), 2500)

    def _save_settings_from_panel(self):
        if self.settings_panel is not None:
            self._save_kws_values(self.settings_panel.values())

    def _on_exec_mode_changed(self):
        mode = self.exec_mode_combo.currentData()
        if mode and self.listener:
            self.listener.execution_mode = mode

    # ==========================================
    # Theme / Language
    # ==========================================

    def _toggle_theme(self):
        new_theme = "light" if current_theme() == "dark" else "dark"
        style = set_theme(new_theme)
        QApplication.instance().setStyleSheet(style)
        self.action_theme_toggle.setText(
            f"{ICO_SUN if new_theme == 'light' else ICO_MOON} {tr('menu_theme')}"
        )
        self._refresh_theme_colors()

    def _refresh_theme_colors(self):
        self.admin_banner.setStyleSheet(
            f"QFrame {{ background-color: {theme_color('banner_bg')}; border-radius: 6px; padding: 6px 12px; }}"
        )
        self.admin_banner_label.setStyleSheet(
            f"color: {theme_color('banner_fg')}; font-weight: bold; font-size: 9pt;"
        )
        if self.settings_panel is not None:
            self.settings_panel.refresh_theme_colors()
        self._update_target_elevation()
        self._on_vad_state(False)
        self._refresh_status_bar()
        self.refresh_list()

    def _set_language(self, lang):
        if lang and lang != current_lang():
            set_lang(lang)
            self._retranslate()

    def _retranslate(self):
        self.setWindowTitle(tr("window_title_main"))

        # Menu bar
        self.file_menu.setTitle(tr("menu_file"))
        self.view_menu.setTitle(tr("menu_view"))
        self.help_menu.setTitle(tr("menu_help"))
        self.language_menu.setTitle(tr("menu_language"))
        self.action_new_profile.setText(f"{ICO_PLUS} {tr('btn_new')}")
        self.action_delete_profile.setText(f"{ICO_DELETE} {tr('btn_delete')}")
        self.action_exit.setText(tr("menu_exit"))
        self.action_theme_toggle.setText(
            f"{ICO_SUN if current_theme() == 'light' else ICO_MOON} {tr('menu_theme')}"
        )
        self.action_lang_zh.setText(tr("lang_zh"))
        self.action_lang_en.setText(tr("lang_en"))
        self.action_lang_zh.setChecked(current_lang() == "zh")
        self.action_lang_en.setChecked(current_lang() == "en")
        self.action_about.setText(f"{ICO_INFO} {tr('btn_about')}")

        # Tabs
        self.tabs.setTabText(0, f"{ICO_BINDINGS} {tr('tab_bindings')}")
        self.tabs.setTabText(1, f"{ICO_PLAY} {tr('tab_listening')}")
        self.tabs.setTabText(2, f"{ICO_SETTINGS} {tr('tab_settings')}")

        # Bindings tab
        self.mic_label.setText(f"{ICO_MIC} {tr('label_mic')}")
        self.mic_refresh.setToolTip(tr("btn_refresh"))
        self.add_group.setTitle(tr("group_add_binding"))
        self.lbl_name.setText(tr("label_name"))
        self.lbl_keys.setText(tr("label_keys"))
        self.lbl_voice.setText(tr("label_voice"))
        self.lbl_score.setText(tr("label_score"))
        self.lbl_threshold.setText(tr("label_threshold"))
        self.input_name.setPlaceholderText(tr("placeholder_binding_name"))
        self.input_keys.setPlaceholderText(tr("placeholder_binding_keys"))
        self.input_voice.setPlaceholderText(tr("placeholder_binding_voice"))
        self.input_score.setToolTip(tr("tooltip_score"))
        self.input_threshold.setToolTip(tr("tooltip_threshold"))
        self.recorder_btn.setText(f"{ICO_RECORDER} {tr('btn_recorder')}")
        self.btn_save_all.setText(f"{ICO_SAVE} {tr('btn_save')}")
        self.profile_label.setText(tr("label_profile"))
        self.profile_new_btn.setText(f"{ICO_PLUS} {tr('btn_new')}")
        self.profile_delete_btn.setText(f"{ICO_DELETE} {tr('btn_delete')}")
        self._populate_mic_list()
        self.table_widget.setHorizontalHeaderLabels([
            tr("table_header_name"), tr("table_header_pronunciation"),
            tr("table_header_keys"), tr("table_header_score"),
            tr("table_header_threshold"), "",
        ])

        # Listening tab
        is_listening = self.listener and self.listener.is_running
        if is_listening:
            self.listen_btn.setText(f"{ICO_STOP} {tr('btn_stop_listen')}")
        else:
            self.listen_btn.setText(f"{ICO_PLAY} {tr('btn_listen')}")
        self.vad_checkbox.setToolTip(tr("vad_tooltip"))
        self._on_vad_state(False)
        self.target_label.setText(f"{ICO_TARGET} {tr('label_target_window')}")
        self.target_refresh_btn.setToolTip(tr("btn_refresh"))
        self.admin_banner_label.setText(tr("admin_banner"))
        self.clear_log_btn.setText(f"{ICO_TRASH} {tr('btn_clear_log')}")
        self.exec_mode_label.setText(tr("label_exec_mode"))
        mode_keys = ["exec_mode_queue", "exec_mode_latest", "exec_mode_dedup", "exec_mode_instant"]
        for i, key in enumerate(mode_keys):
            self.exec_mode_combo.setItemText(i, tr(key))
        self.exec_mode_desc_label.setText(tr("exec_mode_desc"))
        self._populate_target_windows()

        # Settings tab
        if self.settings_panel is not None:
            self.settings_panel.refresh_texts()
        self.settings_save_btn.setText(f"{ICO_SAVE} {tr('btn_save')}")

        self.refresh_list()
        self._refresh_status_bar()

    # ==========================================
    # Status Bar
    # ==========================================

    def _refresh_status_bar(self, is_speech=None):
        if is_speech is not None:
            self._vad_speaking = is_speech

        listening = self.listener and self.listener.is_running
        self.status_listener_label.setText(
            f"{ICO_STOP if listening else ICO_PLAY} "
            f"{tr('btn_listening') if listening else tr('btn_listen')}"
        )
        self.status_listener_label.setStyleSheet(
            f"color: {theme_color('success') if listening else theme_color('muted')}; font-weight: bold;"
        )

        if self.vad_checkbox.isChecked():
            if self._vad_speaking:
                vad_text = tr("vad_speaking")
                vad_color = theme_color("vad_active")
            else:
                vad_text = tr("vad_label")
                vad_color = theme_color("vad_idle")
        else:
            vad_text = tr("vad_label")
            vad_color = theme_color("muted")
        self.status_vad_label.setText(f"\U0001F39A {vad_text}")
        self.status_vad_label.setStyleSheet(f"color: {vad_color}; font-weight: bold;")

    # ==========================================
    # Target Window / Admin
    # ==========================================

    def _populate_target_windows(self):
        current_hwnd = self._selected_target_hwnd()
        blocker = QSignalBlocker(self.target_window_combo)
        self.target_window_combo.clear()
        self.target_window_combo.addItem(tr("combo_target_auto"), None)
        restore_idx = 0
        for i, (hwnd, title) in enumerate(list_open_windows(), start=1):
            self.target_window_combo.addItem(title, hwnd)
            if hwnd == current_hwnd:
                restore_idx = i
        self.target_window_combo.setCurrentIndex(restore_idx)
        del blocker
        self._on_target_window_changed(self.target_window_combo.currentIndex())

    def _selected_target_hwnd(self):
        data = self.target_window_combo.currentData()
        return data if isinstance(data, int) else None

    @Slot(int)
    def _on_target_window_changed(self, index):
        if self._window_watcher is not None:
            self._window_watcher.set_paused(self._selected_target_hwnd() is not None)
        self._update_target_elevation()

    def _check_admin_elevation(self, hwnd=None):
        is_self_admin = False
        try:
            is_self_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            pass

        target_hwnd = hwnd
        if target_hwnd is None:
            try:
                import win32gui as _wg
                target_hwnd = _wg.GetForegroundWindow()
            except Exception:
                pass

        self_level = get_current_process_integrity_level()
        target_level = get_window_process_integrity_level(target_hwnd)
        if target_level is None:
            return is_self_admin, None

        if self_level is not None and target_level > self_level:
            return is_self_admin, True

        elevated = is_integrity_level_elevated(target_level)
        return is_self_admin, bool(elevated) if elevated is not None else None

    def _update_target_elevation(self):
        hwnd = self._selected_target_hwnd()
        prefix = tr("elevation_fg") if hwnd is None else tr("elevation_sel")
        _, is_elevated = self._check_admin_elevation(hwnd)

        if is_elevated is None:
            self.target_elevation_label.setText(f"{prefix}: {tr('elevation_unknown')}")
            self.target_elevation_label.setStyleSheet("font-size: 9pt;")
            self.admin_banner.hide()
        elif is_elevated:
            self.target_elevation_label.setText(f"{prefix}: {tr('elevation_admin')}")
            self.target_elevation_label.setStyleSheet(f"color: {theme_color('elevation_warn')}; font-weight: bold; font-size: 9pt;")
            self.admin_banner.show()
        else:
            self.target_elevation_label.setText(f"{prefix}: {tr('elevation_normal')}")
            self.target_elevation_label.setStyleSheet(f"color: {theme_color('elevation_ok')}; font-weight: bold; font-size: 9pt;")
            self.admin_banner.hide()

    @Slot(bool)
    def _on_vad_toggled(self, checked):
        if self._profile is None:
            return
        self._profile.vad = self._build_vad_config()
        self._store.save_profile(self._profile)
        self._on_vad_state(False)
        if self.listener and self.listener.is_running:
            self.listener.reload_profile(self._profile)

    @Slot(bool)
    def _on_vad_state(self, is_speech):
        if self.vad_checkbox.isChecked():
            if is_speech:
                self.vad_checkbox.setText(tr("vad_speaking"))
                self.vad_checkbox.setStyleSheet(f"QCheckBox {{ color: {theme_color('vad_active')}; font-weight: bold; }}")
            else:
                self.vad_checkbox.setText(tr("vad_label"))
                self.vad_checkbox.setStyleSheet(f"QCheckBox {{ color: {theme_color('vad_idle')}; font-weight: bold; }}")
        else:
            self.vad_checkbox.setText(tr("vad_label"))
            self.vad_checkbox.setStyleSheet("")
        self._refresh_status_bar(is_speech=is_speech)

    @Slot(str)
    def _on_window_profile_change(self, profile_name):
        if not profile_name:
            return
        index = self.profile_combo.findText(profile_name, Qt.MatchFixedString)
        if index >= 0 and index != self.profile_combo.currentIndex():
            self.profile_combo.setCurrentIndex(index)

    def _build_vad_config(self):
        cfg = dict(self._profile.vad or {}) if self._profile else {}
        cfg["enabled"] = self.vad_checkbox.isChecked()
        return cfg

    def _save_current_profile(self):
        if self._profile is None:
            return False

        bindings = []
        try:
            for row in range(self.table_widget.rowCount()):
                b = self._binding_from_row(row)
                if b is not None:
                    bindings.append(b)
        except ValueError as exc:
            QMessageBox.warning(self, tr("dialog_save_failed"), str(exc))
            return False

        self._profile = Profile(
            name=self._profile.name,
            kws=dict(self._profile.kws or {}),
            vad=self._build_vad_config(),
            bindings=bindings,
        )
        self._store.save_profile(self._profile)

        if self.listener and self.listener.is_running:
            self.listener.reload_profile(self._profile)
        return True

    # ==========================================
    # About / Log
    # ==========================================

    def show_about(self):
        if self.about_window is None or not self.about_window.isVisible():
            self.about_window = AboutWindow()
            self.about_window.show()
            self.about_window.raise_()
            self.about_window.activateWindow()
        else:
            self.about_window.raise_()
            self.about_window.activateWindow()

    def _append_log(self, message):
        if self.log_text_edit is None:
            return
        self.log_text_edit.append(message)
        sb = self.log_text_edit.verticalScrollBar()
        sb.setValue(sb.maximum())

    @Slot(str)
    def _handle_log(self, msg):
        self._append_log(msg)

    @Slot(str)
    def _handle_status(self, status):
        if status == "listening":
            self.listen_btn.setEnabled(True)
            self.listen_btn.setText(f"{ICO_STOP} {tr('btn_stop_listen')}")
            self.listen_btn.setObjectName("btn_listen_active")
            self.listen_btn.style().unpolish(self.listen_btn)
            self.listen_btn.style().polish(self.listen_btn)
            if self._window_watcher is None:
                self._window_watcher = WindowProfileWatcher(self._store, self.window_profile_signal.emit)
            self._window_watcher.current_profile = self._profile.name if self._profile else None
            self._window_watcher.set_paused(self._selected_target_hwnd() is not None)
            self._window_watcher.start()
            self.log_signal.emit("[ON] Voice listener started")
            self._refresh_status_bar()

        elif status == "stopped":
            self._on_vad_state(False)
            self.listen_btn.setEnabled(True)
            self.listen_btn.setText(f"{ICO_PLAY} {tr('btn_listen')}")
            self.listen_btn.setObjectName("btn_listen")
            self.listen_btn.style().unpolish(self.listen_btn)
            self.listen_btn.style().polish(self.listen_btn)
            if self._window_watcher:
                self._window_watcher.stop()
            self.log_signal.emit("[OFF] Voice listener stopped")
            self._refresh_status_bar()

        elif status.startswith("reload_failed"):
            self.log_signal.emit(f"[ERR] Reload failed: {status}")

        elif status.startswith("error"):
            self.listen_btn.setEnabled(True)
            self.listen_btn.setText(f"{ICO_PLAY} {tr('btn_listen')}")
            self.listen_btn.setObjectName("btn_listen")
            self.listen_btn.style().unpolish(self.listen_btn)
            self.listen_btn.style().polish(self.listen_btn)
            if self._window_watcher:
                self._window_watcher.stop()
            self.log_signal.emit(f"[ERR] {status}")
            self._refresh_status_bar()

    # ==========================================
    # Listener
    # ==========================================

    def _on_listener_trigger(self, name, accepted_at=None):
        if accepted_at is not None:
            latency_ms = max(0, int((time.time() - accepted_at) * 1000))
            self.log_signal.emit(f"[HIT] {name} ({latency_ms}ms)")
        else:
            self.log_signal.emit(f"[HIT] {name}")

    def toggle_listen(self):
        if self.listener and self.listener.is_running:
            self.listener.stop()
        else:
            self._update_target_elevation()
            is_self_admin, is_target_elevated = self._check_admin_elevation(self._selected_target_hwnd())
            if is_target_elevated and not is_self_admin:
                QMessageBox.warning(
                    self,
                    tr("dialog_admin_warning"),
                    tr("msg_admin_body"),
                )
            self.listener = VoiceListener(
                on_trigger=self._on_listener_trigger,
                on_status=self.status_signal.emit,
                profile=self._profile,
                on_vad_state=self.vad_state_signal.emit,
                device=self._selected_device(),
            )
            self.listener.execution_mode = self.exec_mode_combo.currentData() or "queue"
            self.listener_thread = threading.Thread(target=self.listener.start, daemon=True)
            self.listener_thread.start()

    # ==========================================
    # Keystroke Recorder
    # ==========================================

    def _open_keystroke_recorder(self):
        actions, ok = KeystrokeRecorderDialog.get_macro(self)
        if ok:
            self.input_keys.setText(self._actions_to_text(actions))

    # ==========================================
    # Table
    # ==========================================

    def refresh_list(self):
        blocker = QSignalBlocker(self.table_widget)
        self.table_widget.setRowCount(0)
        if self._profile is None:
            del blocker
            return

        for row_pos, binding in enumerate(self._profile.bindings):
            self.table_widget.insertRow(row_pos)

            item_name = QTableWidgetItem(binding.name)
            item_name.setFlags(item_name.flags() & ~Qt.ItemIsEditable)
            self.table_widget.setItem(row_pos, 0, item_name)

            self.table_widget.setItem(row_pos, 1, QTableWidgetItem(binding.tokens or ""))
            self.table_widget.setItem(row_pos, 2, QTableWidgetItem(self._actions_to_text(binding.actions)))

            score_text = str(binding.score) if binding.score is not None else "1.5"
            threshold_text = str(binding.threshold) if binding.threshold is not None else "0.2"

            score_item = QTableWidgetItem(score_text)
            threshold_item = QTableWidgetItem(threshold_text)

            if binding.score is None:
                score_item.setForeground(QColor("#888"))
            if binding.threshold is None:
                threshold_item.setForeground(QColor("#888"))

            self.table_widget.setItem(row_pos, 3, score_item)
            self.table_widget.setItem(row_pos, 4, threshold_item)

            btn_del = QPushButton(f"{ICO_DELETE}")
            btn_del.setStyleSheet(f"""
                QPushButton {{ background: {theme_color('row_del_bg')}; color: {theme_color('row_fg')}; border-radius: 4px; font-weight: bold; font-size: 8pt; padding: 3px 8px; }}
                QPushButton:hover {{ background: {theme_color('row_del_hover')}; }}
            """)
            btn_del.clicked.connect(lambda checked, r=row_pos: self.delete_row(r))
            container_del = QWidget()
            ld = QHBoxLayout(container_del)
            ld.addWidget(btn_del)
            ld.setAlignment(Qt.AlignCenter)
            ld.setContentsMargins(2, 2, 2, 2)
            self.table_widget.setCellWidget(row_pos, 5, container_del)

        del blocker

    @Slot(int, int)
    def on_cell_changed(self, row, col):
        if col not in (1, 2, 3, 4):
            return
        if self._profile is None or row < 0 or row >= len(self._profile.bindings):
            return
        try:
            binding = self._binding_from_row(row)
        except ValueError:
            return
        if binding is not None:
            self._profile.bindings[row] = binding
            self._save_current_profile()

    def delete_row(self, row):
        if self._profile is None or row < 0 or row >= len(self._profile.bindings):
            return
        name = self._profile.bindings[row].name
        reply = QMessageBox.question(self, tr("dialog_confirm"), tr("msg_delete_binding", name=name))
        if reply == QMessageBox.Yes:
            self._profile.bindings.pop(row)
            self.refresh_list()
            self._save_current_profile()

    # ==========================================
    # Recording
    # ==========================================

    def on_mic_pressed(self):
        if self._is_recording:
            return
        device = self._selected_device()
        if not start_recording(device=device):
            detail = get_last_recording_error() or tr("msg_mic_generic")
            lower = detail.lower()
            if "no microphone found" in lower:
                guidance = tr("msg_mic_no_device")
            elif "exclusive mode" in lower or "in use by another application" in lower:
                guidance = tr("msg_mic_exclusive")
            elif "sample rate not supported" in lower:
                guidance = tr("msg_mic_sample_rate")
            else:
                guidance = tr("msg_mic_generic")
            QMessageBox.critical(self, tr("dialog_mic_error"), f"{detail}\n\n{guidance}")
            return
        self._is_recording = True
        self.btn_mic.setProperty("active", "true")
        self.btn_mic.style().unpolish(self.btn_mic)
        self.btn_mic.style().polish(self.btn_mic)
        self.input_voice.setText(tr("status_recording"))
        self.input_voice.setStyleSheet(f"color: {theme_color('recording')}; font-weight: bold;")

    def on_mic_released(self):
        if not self._is_recording:
            return
        self.btn_mic.setProperty("active", "false")
        self.btn_mic.style().unpolish(self.btn_mic)
        self.btn_mic.style().polish(self.btn_mic)
        self.input_voice.setText(tr("status_processing"))
        QApplication.processEvents()

        raw_text, pinyin = stop_and_get_result()

        if raw_text == "\u9519\u8BEF":
            self.input_voice.setText(f"{tr('status_error')}: {pinyin}")
            self.input_voice.setStyleSheet(f"color: {theme_color('recording')};")
        elif not raw_text:
            self.input_voice.setText(tr("status_no_speech"))
            self.input_voice.setStyleSheet(f"color: {theme_color('muted')};")
        else:
            self.input_voice.setText(pinyin)
            self.input_voice.setStyleSheet(f"color: {theme_color('success')}; font-weight: bold;")

        self._is_recording = False

    # ==========================================
    # Parsing / Helpers
    # ==========================================

    def parse_user_input(self, text):
        actions = []
        pattern = re.compile(r'\([^)]+\)|\S+')
        matches = pattern.findall(text)

        for part in matches:
            part = part.strip()
            if not part:
                continue

            if part.startswith('(') and part.endswith(')'):
                content = part[1:-1]
                raw_keys = content.split(',')
                clean_keys = []
                for k in raw_keys:
                    k = k.strip()
                    if len(k) >= 2 and (
                        (k.startswith("'") and k.endswith("'")) or
                        (k.startswith('"') and k.endswith('"'))
                    ):
                        k = k[1:-1]
                    if k:
                        clean_keys.append(k)
                if len(clean_keys) == 2 and clean_keys[0] == "delay":
                    try:
                        actions.append(["delay", int(clean_keys[1])])
                    except ValueError:
                        actions.append(list(clean_keys))
                elif clean_keys:
                    actions.append(list(clean_keys))
            elif part.startswith("double_click:"):
                key = part.split(":", 1)[1].strip()
                if len(key) >= 2 and (
                    (key.startswith("'") and key.endswith("'")) or
                    (key.startswith('"') and key.endswith('"'))
                ):
                    key = key[1:-1]
                actions.append(["double_click", key])
            else:
                clean_part = part
                if len(clean_part) >= 2 and (
                    (clean_part.startswith("'") and clean_part.endswith("'")) or
                    (clean_part.startswith('"') and clean_part.endswith('"'))
                ):
                    clean_part = clean_part[1:-1]
                actions.append(clean_part)

        return actions

    def save_macro(self):
        if self._profile is None:
            return

        name = self.input_name.text().strip()
        keys_str = self.input_keys.text().strip()
        voice_pinyin = self.input_voice.text().strip()

        if not name or not keys_str:
            QMessageBox.warning(self, tr("dialog_error"), tr("msg_name_keys_required"))
            return

        if any(b.name == name for b in self._profile.bindings):
            QMessageBox.warning(self, tr("dialog_error"), tr("msg_binding_exists", name=name))
            return

        actions = self.parse_user_input(keys_str)
        if not actions:
            QMessageBox.warning(self, tr("dialog_error"), tr("msg_key_parse_failed"))
            return

        tokens = self._clean_tokens_input(voice_pinyin)

        score = None
        threshold = None
        score_text = self.input_score.text().strip()
        threshold_text = self.input_threshold.text().strip()

        if score_text:
            try:
                score = float(score_text)
            except ValueError:
                pass

        if threshold_text:
            try:
                threshold = float(threshold_text)
            except ValueError:
                pass

        new_binding = Binding(name=name, tokens=tokens, actions=actions, score=score, threshold=threshold)
        self._profile.bindings.append(new_binding)
        self.refresh_list()
        if self._save_current_profile():
            self.input_name.clear()
            self.input_keys.clear()
            self.input_voice.clear()
            self.input_score.clear()
            self.input_threshold.clear()

    def _clean_tokens_input(self, text):
        if not text:
            return ""
        match = re.search(r'\[(.*?)\]', text)
        clean = match.group(1) if match else text
        return " ".join(clean.split())

    def _actions_to_text(self, actions):
        parts = []
        for a in actions or []:
            if isinstance(a, (tuple, list)):
                if a and a[0] == "double_click" and len(a) >= 2:
                    parts.append(f"double_click:{a[1]}")
                elif a and a[0] == "delay" and len(a) >= 2:
                    parts.append(f"(delay,{a[1]})")
                else:
                    parts.append(f"({', '.join(str(x) for x in a)})")
            else:
                parts.append(str(a))
        return " ".join(parts)

    def _binding_from_row(self, row):
        name = self._item_text(row, 0)
        if not name:
            return None
        tokens = self._item_text(row, 1)
        actions_text = self._item_text(row, 2)
        score = self._parse_optional_float(self._item_text(row, 3), tr("table_header_score"), row)
        threshold = self._parse_optional_float(self._item_text(row, 4), tr("table_header_threshold"), row)
        return Binding(
            name=name,
            tokens=tokens,
            actions=self.parse_user_input(actions_text),
            score=score,
            threshold=threshold,
        )

    def _item_text(self, row, col):
        item = self.table_widget.item(row, col)
        return item.text().strip() if item else ""

    def _parse_optional_float(self, value, label, row):
        value = value.strip()
        if not value:
            return None
        try:
            return float(value)
        except ValueError as exc:
            raise ValueError(tr("msg_row_value_invalid", row=row + 1, label=label)) from exc


class AboutWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("window_title_about"))
        self.resize(600, 750)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout()
        central.setLayout(layout)

        disclaimer = QLabel(
            f"<p style='color: #d32f2f; font-weight: bold; font-size: 20pt;'>{tr('about_disclaimer_title')}</p>"
            f"<p style='font-size: 14pt;'>{tr('about_disclaimer_1')}</p>"
            f"<p style='font-size: 14pt;'>{tr('about_disclaimer_2')}</p>"
            f"<p style='font-size: 14pt;'>{tr('about_disclaimer_3')}</p>"
        )
        disclaimer.setWordWrap(True)
        disclaimer.setStyleSheet("padding: 15px; background-color: #ffebee; border-radius: 8px; margin-bottom: 15px;")
        layout.addWidget(disclaimer)

        creator_name = tr("about_creator", name="\u4e56\u5b9d\u55b5\u545c\u545c")
        qq_info = QLabel(
            f"<p style='color: #4a148c; font-size: 16pt;'>{tr('about_community_title')}</p>"
            f"<p style='font-size: 14pt;'>{creator_name}</p>"
            f"<p style='font-size: 14pt;'>{tr('about_qq_player')}</p>"
            f"<p style='font-size: 14pt;'>{tr('about_qq_dev')}</p>"
        )
        qq_info.setWordWrap(True)
        qq_info.setStyleSheet("margin-bottom: 20px;")
        layout.addWidget(qq_info)

        donate_text = QLabel(
            f"<p style='text-align: center; font-size: 14pt; color: #1a5f7a;'>"
            f"{tr('about_donate')}</p>"
        )
        donate_text.setAlignment(Qt.AlignCenter)
        layout.addWidget(donate_text)

        donate_layout = QHBoxLayout()
        donate_layout.setAlignment(Qt.AlignCenter)
        donate_layout.setSpacing(20)

        for name, title in [("wx.jpg", "WeChat"), ("zfb.jpg", "Alipay")]:
            img_path = get_resource_path(f"images/{name}")
            if os.path.exists(img_path):
                pixmap = QPixmap(img_path).scaled(300, 300, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                img_label = QLabel()
                img_label.setPixmap(pixmap)
                img_label.setAlignment(Qt.AlignCenter)
                donate_layout.addWidget(img_label)
            else:
                placeholder = QLabel(tr("about_img_missing", title=title))
                placeholder.setAlignment(Qt.AlignCenter)
                placeholder.setStyleSheet("color: gray; font-size: 10pt;")
                donate_layout.addWidget(placeholder)

        layout.addLayout(donate_layout)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(get_style())
    window = MacroTrainerUI()
    window.show()
    sys.exit(app.exec())
