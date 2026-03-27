from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from PySide6.QtCore import Qt, QSignalBlocker, QEvent
from PySide6.QtGui import QCloseEvent, QColor, QKeyEvent, QKeySequence, QMouseEvent
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QDialogButtonBox,
    QHBoxLayout, QHeaderView, QInputDialog, QLabel,
    QMenu, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QApplication, QWidget,
)

from utils.i18n import tr


@dataclass(slots=True)
class RecordedStep:
    action: str
    step_type: str
    duration_ms: int
    key_token: str | None = None
    modifiers_before: tuple[str, ...] = ()


@dataclass(slots=True)
class _PressedKey:
    token: str
    name: str
    pressed_at_ms: int
    modifiers_before: tuple[str, ...] = ()
    used_as_modifier: bool = False


class KeystrokeRecorderDialog(QDialog):
    MODIFIER_NAMES = {"ctrl", "shift", "alt", "win"}
    DOUBLE_CLICK_GAP_MS = 400
    MOUSE_BUTTON_NAMES = {
        Qt.LeftButton: "left",
        Qt.RightButton: "right",
        Qt.MiddleButton: "middle",
    }

    SPECIAL_KEY_NAMES = {
        int(Qt.Key_Control): "ctrl", int(Qt.Key_Shift): "shift",
        int(Qt.Key_Alt): "alt", int(Qt.Key_Meta): "win",
        int(Qt.Key_Return): "enter", int(Qt.Key_Enter): "enter",
        int(Qt.Key_Tab): "tab", int(Qt.Key_Space): "space",
        int(Qt.Key_Backspace): "backspace", int(Qt.Key_Delete): "delete",
        int(Qt.Key_Insert): "insert", int(Qt.Key_Home): "home",
        int(Qt.Key_End): "end", int(Qt.Key_PageUp): "pageup",
        int(Qt.Key_PageDown): "pagedown",
        int(Qt.Key_Left): "left", int(Qt.Key_Right): "right",
        int(Qt.Key_Up): "up", int(Qt.Key_Down): "down",
        int(Qt.Key_Escape): "esc", int(Qt.Key_CapsLock): "caps_lock",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setModal(True)
        self.setWindowTitle(tr("recorder_title"))
        self.setMinimumSize(700, 480)
        self.resize(780, 520)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)

        self._steps: list[RecordedStep] = []
        self._pressed: dict[str, _PressedKey] = {}
        self._recording = False
        self._pending_dbl: dict | None = None
        self._last_idle_ms: int | None = None

        self._build_ui()
        self._sync_states()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.info_label = QLabel(tr("recorder_instructions"))
        self.info_label.setWordWrap(True)
        self.info_label.setStyleSheet(
            "padding: 10px; border-radius: 8px;"
            "background: rgba(0,0,0,0.15); font-size: 9pt;"
        )
        layout.addWidget(self.info_label)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([
            tr("recorder_col_action"), tr("recorder_col_type"), tr("recorder_col_duration"),
        ])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._ctx_menu)
        self.table.itemChanged.connect(self._on_item_changed)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        layout.addWidget(self.table, 1)

        self.status_label = QLabel(tr("recorder_ready"))
        self.status_label.setStyleSheet("font-size: 9pt; color: #888;")

        self.toggle_btn = QPushButton()
        self.toggle_btn.setFocusPolicy(Qt.NoFocus)
        self.toggle_btn.setMinimumWidth(132)
        self.toggle_btn.pressed.connect(self._toggle_recording)

        self.button_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok_btn = self.button_box.button(QDialogButtonBox.Ok)
        cancel_btn = self.button_box.button(QDialogButtonBox.Cancel)
        if ok_btn:
            ok_btn.setText(tr("btn_ok"))
        if cancel_btn:
            cancel_btn.setText(tr("btn_cancel"))
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        bottom.addWidget(self.status_label, 1)
        bottom.addWidget(self.toggle_btn)
        bottom.addWidget(self.button_box)
        layout.addLayout(bottom)

    @classmethod
    def get_macro(cls, parent=None) -> tuple[list[Any], bool]:
        dlg = cls(parent)
        if dlg.exec() != QDialog.Accepted:
            return [], False
        return dlg.macro_actions(), True

    def macro_actions(self) -> list[Any]:
        return self._compress(self._build_actions())

    def _toggle_recording(self):
        if self._recording:
            self._stop()
        else:
            self._start()

    def _start(self):
        if self._recording:
            return
        self._pressed.clear()
        self._pending_dbl = None
        self._recording = True
        self._last_idle_ms = self._now()
        self.status_label.setText(tr("recorder_recording"))
        self.activateWindow()
        self.setFocus(Qt.ActiveWindowFocusReason)
        self.grabKeyboard()
        QApplication.instance().installEventFilter(self)
        self._sync_states()

    def _stop(self):
        if not self._recording:
            return
        self._flush_pressed()
        self._recording = False
        QApplication.instance().removeEventFilter(self)
        self.releaseKeyboard()
        self.status_label.setText(tr("recorder_stopped"))
        self._sync_states()

    def _is_dialog_mouse_event(self, event) -> bool:
        if not isinstance(event, QMouseEvent):
            return False
        global_pos = event.globalPosition().toPoint()
        widget = QApplication.widgetAt(global_pos)
        if widget is None:
            return False
        return widget is self or self.isAncestorOf(widget)

    def eventFilter(self, obj, event):
        if not self._recording:
            return False
        if event.type() not in (QEvent.MouseButtonPress, QEvent.MouseButtonRelease):
            return False
        if self._is_dialog_mouse_event(event):
            return False
        name = self.MOUSE_BUTTON_NAMES.get(event.button())
        if not name:
            return False
        if event.type() == QEvent.MouseButtonPress:
            self._handle_mouse_press(name)
        else:
            self._handle_mouse_release(name)
        return True

    def _handle_mouse_press(self, name):
        mods = self._cur_mods()
        token = f"mouse:{name}"
        if token in self._pressed:
            return
        now = self._now()
        if self._try_begin_double_click(token, name, now, mods):
            self._refresh(len(self._steps) - 1 if self._steps else None)
            return
        if self._steps and not self._pressed and self._last_idle_ms is not None:
            gap = now - self._last_idle_ms
            if gap > 0:
                self._steps.append(RecordedStep("Delay", "delay", gap))
        self._pressed[token] = _PressedKey(token, name, now, mods)
        self._steps.append(RecordedStep(name, "press", 0, token, mods))
        self._refresh(len(self._steps) - 1)

    def _handle_mouse_release(self, name):
        token = f"mouse:{name}"
        pressed = self._pressed.pop(token, None)
        if pressed is None:
            return
        now = self._now()
        if self._pending_dbl and self._pending_dbl["token"] == pressed.token:
            self._steps.append(RecordedStep(
                action=f"double_click:{pressed.name}",
                step_type="double_click",
                duration_ms=max(0, now - self._pending_dbl["first_press_ms"]),
                key_token=pressed.token,
                modifiers_before=pressed.modifiers_before,
            ))
            self._pending_dbl = None
            if not self._pressed:
                self._last_idle_ms = now
            self._refresh(len(self._steps) - 1)
            return
        self._steps.append(RecordedStep(
            pressed.name, "release", max(0, now - pressed.pressed_at_ms),
            pressed.token, pressed.modifiers_before,
        ))
        if not self._pressed:
            self._last_idle_ms = now
        self._refresh(len(self._steps) - 1)

    def _add_delay(self, pos=None):
        if self._recording:
            return
        ms, ok = QInputDialog.getInt(
            self, tr("recorder_delay_title"), tr("recorder_delay_label"),
            250, 1, 600000, 10,
        )
        if not ok:
            return
        if pos is None:
            pos = self.table.currentRow() + 1 if self.table.currentRow() >= 0 else len(self._steps)
        self._steps.insert(pos, RecordedStep(action="Delay", step_type="delay", duration_ms=ms))
        self._refresh(pos)

    def _clear(self):
        if self._recording:
            return
        self._steps.clear()
        self._pressed.clear()
        self._pending_dbl = None
        self._refresh()

    def keyPressEvent(self, event: QKeyEvent):
        if not self._recording:
            if event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
                row = self.table.currentRow()
                if 0 <= row < len(self._steps):
                    self._steps.pop(row)
                    self._refresh(min(row, len(self._steps) - 1) if self._steps else None)
                event.accept()
                return
            super().keyPressEvent(event)
            return

        if event.isAutoRepeat():
            event.accept()
            return

        mods = self._cur_mods()
        name = self._key_name(event, mods)
        if not name:
            event.accept()
            return

        token = self._token(event, name)
        if token in self._pressed:
            event.accept()
            return

        now = self._now()

        # Double-click detection: same non-modifier key pressed again within gap
        if self._try_begin_double_click(token, name, now, mods):
            self._refresh(len(self._steps) - 1 if self._steps else None)
            event.accept()
            return

        if self._steps and not self._pressed and self._last_idle_ms is not None:
            gap = now - self._last_idle_ms
            if gap > 0:
                self._steps.append(RecordedStep("Delay", "delay", gap))

        self._pressed[token] = _PressedKey(token, name, now, mods)
        self._steps.append(RecordedStep(name, "press", 0, token, mods))
        self._refresh(len(self._steps) - 1)
        event.accept()

    def keyReleaseEvent(self, event: QKeyEvent):
        if not self._recording:
            super().keyReleaseEvent(event)
            return
        if event.isAutoRepeat():
            event.accept()
            return

        name = self._key_name(event)
        if not name:
            event.accept()
            return

        token = self._token(event, name)
        pressed = self._pressed.pop(token, None)
        if pressed is None:
            for t in reversed(list(self._pressed)):
                if self._pressed[t].name == name:
                    pressed = self._pressed.pop(t)
                    break
        if pressed is None:
            event.accept()
            return

        now = self._now()

        # Complete pending double-click
        if self._pending_dbl and self._pending_dbl["token"] == pressed.token:
            self._steps.append(RecordedStep(
                action=f"double_click:{pressed.name}",
                step_type="double_click",
                duration_ms=max(0, now - self._pending_dbl["first_press_ms"]),
                key_token=pressed.token,
                modifiers_before=pressed.modifiers_before,
            ))
            self._pending_dbl = None
            if not self._pressed:
                self._last_idle_ms = now
            self._refresh(len(self._steps) - 1)
            event.accept()
            return

        self._steps.append(RecordedStep(pressed.name, "release", max(0, now - pressed.pressed_at_ms), pressed.token, pressed.modifiers_before))
        if not self._pressed:
            self._last_idle_ms = now
        self._refresh(len(self._steps) - 1)
        event.accept()

    def accept(self):
        if self._recording:
            self._stop()
        super().accept()

    def reject(self):
        if self._recording:
            self._stop()
        super().reject()

    def closeEvent(self, event: QCloseEvent):
        if self._recording:
            self._stop()
        super().closeEvent(event)

    def _flush_pressed(self):
        pending = self._pending_dbl
        now = self._now()
        for p in sorted(self._pressed.values(), key=lambda x: x.pressed_at_ms, reverse=True):
            if pending and pending["token"] == p.token:
                self._steps.append(RecordedStep(
                    action=f"double_click:{p.name}",
                    step_type="double_click",
                    duration_ms=max(0, now - pending["first_press_ms"]),
                    key_token=p.token,
                    modifiers_before=p.modifiers_before,
                ))
                pending = None
                continue
            self._steps.append(RecordedStep(p.name, "release", max(0, now - p.pressed_at_ms), p.token, p.modifiers_before))
        self._pressed.clear()
        self._pending_dbl = None
        self._last_idle_ms = now
        self._refresh(len(self._steps) - 1 if self._steps else None)

    def _try_begin_double_click(self, token: str, name: str, now: int, mods: tuple[str, ...]) -> bool:
        if name in self.MODIFIER_NAMES or mods or self._pressed:
            return False
        if self._last_idle_ms is None:
            return False
        gap = now - self._last_idle_ms
        if gap < 0 or gap > self.DOUBLE_CLICK_GAP_MS:
            return False

        # Need at least press + release (and optionally a delay before them)
        if len(self._steps) < 2:
            return False

        last = self._steps[-1]
        prev = self._steps[-2]

        # Check for delay + press + release pattern (3 steps)
        if last.step_type == "release" and prev.step_type == "press":
            if prev.action != name or last.action != name:
                return False
            if prev.modifiers_before or last.modifiers_before:
                return False
        else:
            return False

        first_press_ms = self._last_idle_ms - max(0, last.duration_ms)

        # Remove the first press + release (and preceding delay if it exists)
        del self._steps[-2:]
        if self._steps and self._steps[-1].step_type == "delay":
            del self._steps[-1]

        self._pressed[token] = _PressedKey(token, name, now, mods)
        self._pending_dbl = {"token": token, "name": name, "first_press_ms": first_press_ms}
        return True

    def _refresh(self, select: int | None = None):
        blocker = QSignalBlocker(self.table)
        self.table.setRowCount(len(self._steps))
        colors = {"press": QColor("#153b2f"), "release": QColor("#30313a"), "delay": QColor("#4c3412"), "double_click": QColor("#173f5f")}
        for row, step in enumerate(self._steps):
            action_item = QTableWidgetItem(step.action)
            action_item.setBackground(colors.get(step.step_type, QColor("#242833")))
            action_item.setFlags(action_item.flags() | Qt.ItemIsEditable)
            self.table.setItem(row, 0, action_item)

            type_item = QTableWidgetItem(step.step_type)
            type_item.setBackground(colors.get(step.step_type, QColor("#242833")))
            type_item.setFlags(type_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, 1, type_item)

            duration_item = QTableWidgetItem(str(step.duration_ms))
            duration_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            duration_item.setBackground(colors.get(step.step_type, QColor("#242833")))
            duration_item.setFlags(duration_item.flags() | Qt.ItemIsEditable)
            self.table.setItem(row, 2, duration_item)
        if select is not None and 0 <= select < len(self._steps):
            self.table.selectRow(select)
            self.table.scrollToItem(self.table.item(select, 0))
        del blocker
        self._sync_states()

    def _sync_states(self):
        has = bool(self._steps)
        self.toggle_btn.setEnabled(True)
        if self._recording:
            self.toggle_btn.setText(f"\u23F9 {tr('recorder_stop')}")
            self.toggle_btn.setStyleSheet(
                "QPushButton { background: #d7263d; color: white; border-radius: 6px;"
                " font-weight: 800; padding: 8px 14px; }"
                "QPushButton:hover { background: #ef3048; }"
            )
            self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        else:
            self.toggle_btn.setText(f"\U0001F534 {tr('recorder_record')}")
            self.toggle_btn.setStyleSheet("")
            self.table.setEditTriggers(
                QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed
            )
        ok = self.button_box.button(QDialogButtonBox.Ok)
        if ok:
            ok.setEnabled(has and not self._recording)

    def _on_item_changed(self, item: QTableWidgetItem):
        if self._recording:
            return
        row = item.row()
        col = item.column()
        if row < 0 or row >= len(self._steps):
            return
        step = self._steps[row]
        if col == 0:
            text = item.text().strip()
            if not text:
                blocker = QSignalBlocker(self.table)
                item.setText(step.action)
                del blocker
                return
            step.action = text
        elif col == 2:
            try:
                step.duration_ms = max(0, int(item.text().strip()))
            except ValueError:
                blocker = QSignalBlocker(self.table)
                item.setText(str(step.duration_ms))
                del blocker

    def _ctx_menu(self, pos):
        if self._recording:
            return
        row = self.table.rowAt(pos.y())
        if row >= 0:
            self.table.selectRow(row)

        menu = QMenu(self)
        insert_pos = (row + 1) if row >= 0 else len(self._steps)

        act_add_key = menu.addAction(f"\U0001F3B9 {tr('recorder_add_key')}")
        mouse_menu = menu.addMenu(f"\U0001F5B1 {tr('recorder_add_mouse')}")
        act_mouse_left = mouse_menu.addAction(tr("recorder_mouse_left"))
        act_mouse_right = mouse_menu.addAction(tr("recorder_mouse_right"))
        act_mouse_middle = mouse_menu.addAction(tr("recorder_mouse_middle"))
        act_delay = menu.addAction(f"\u23F1 {tr('recorder_add_delay')}")
        menu.addSeparator()
        act_delete = menu.addAction(f"\u2715 {tr('btn_delete')}") if row >= 0 and self._steps else None
        act_clear = menu.addAction(f"\U0001F5D1 {tr('recorder_clear')}") if self._steps else None

        chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
        if chosen is None:
            return

        if chosen == act_add_key:
            key, ok = QInputDialog.getText(self, tr("recorder_add_key"), tr("label_keys"))
            if ok and key.strip():
                self._steps.insert(insert_pos, RecordedStep(key.strip(), "press", 0))
                self._steps.insert(insert_pos + 1, RecordedStep(key.strip(), "release", 50))
                self._refresh(insert_pos)
        elif chosen == act_mouse_left:
            self._insert_mouse_click(insert_pos, "left")
        elif chosen == act_mouse_right:
            self._insert_mouse_click(insert_pos, "right")
        elif chosen == act_mouse_middle:
            self._insert_mouse_click(insert_pos, "middle")
        elif chosen == act_delay:
            self._add_delay(insert_pos)
        elif chosen == act_delete and row >= 0 and row < len(self._steps):
            self._steps.pop(row)
            self._refresh()
        elif chosen == act_clear:
            self._clear()

    def _insert_mouse_click(self, pos, button):
        self._steps.insert(pos, RecordedStep(button, "press", 0, f"mouse:{button}"))
        self._steps.insert(pos + 1, RecordedStep(button, "release", 50, f"mouse:{button}"))
        self._refresh(pos)

    def _build_actions(self) -> list[Any]:
        actions: list[Any] = []
        opens: dict[str, _PressedKey] = {}
        for i, step in enumerate(self._steps):
            if step.step_type == "double_click":
                name = step.action.split(":", 1)[1] if step.action.startswith("double_click:") else step.action
                if name:
                    actions.append(["double_click", name])
                continue
            if step.step_type == "delay":
                if step.duration_ms > 0:
                    actions.append(["delay", step.duration_ms])
                continue
            if step.step_type == "press":
                token = step.key_token or f"p:{i}:{step.action}"
                opens[token] = _PressedKey(token, step.action, 0, step.modifiers_before)
                continue
            if step.step_type != "release":
                continue
            token = step.key_token or ""
            pressed = opens.pop(token, None)
            if pressed is None:
                for t in reversed(list(opens)):
                    if opens[t].name == step.action:
                        pressed = opens.pop(t)
                        break
            if pressed is None:
                continue
            mods = [m for m in pressed.modifiers_before if m != pressed.name]
            if mods and pressed.name not in self.MODIFIER_NAMES:
                for p in opens.values():
                    if p.name in mods:
                        p.used_as_modifier = True
                actions.append(mods + [pressed.name])
            elif pressed.name in self.MODIFIER_NAMES:
                if not pressed.used_as_modifier:
                    actions.append(pressed.name)
            else:
                actions.append(pressed.name)
        return actions

    def _compress(self, actions: list[Any]) -> list[Any]:
        out: list[Any] = []
        i = 0
        while i < len(actions):
            cur = actions[i]
            if isinstance(cur, str) and cur not in self.MODIFIER_NAMES:
                j = i + 1
                gap = 0
                while j < len(actions) and isinstance(actions[j], list) and len(actions[j]) == 2 and actions[j][0] == "delay":
                    gap += actions[j][1]
                    j += 1
                if j < len(actions) and actions[j] == cur and gap <= self.DOUBLE_CLICK_GAP_MS:
                    out.append(["double_click", cur])
                    i = j + 1
                    continue
            out.append(cur)
            i += 1
        return out

    def _cur_mods(self) -> tuple[str, ...]:
        return tuple(
            p.name for p in sorted(self._pressed.values(), key=lambda x: x.pressed_at_ms)
            if p.name in self.MODIFIER_NAMES
        )

    def _key_name(self, event: QKeyEvent, mods: tuple[str, ...] = ()) -> str | None:
        k = int(event.key())
        if k in self.SPECIAL_KEY_NAMES:
            return self.SPECIAL_KEY_NAMES[k]
        if Qt.Key_F1 <= event.key() <= Qt.Key_F24:
            return f"f{event.key() - Qt.Key_F1 + 1}"
        text = (event.text() or "").strip()
        if text:
            return text.lower() if len(text) == 1 else text
        seq = QKeySequence(event.key()).toString(QKeySequence.NativeText).strip().lower()
        return seq or None

    @staticmethod
    def _token(event: QKeyEvent, name: str) -> str:
        return f"{int(event.key())}:{int(event.nativeScanCode())}:{name}"

    @staticmethod
    def _now() -> int:
        return int(time.monotonic() * 1000)
