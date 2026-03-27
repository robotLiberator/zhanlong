<p align="center">
  <img src="assets/zhanlong_icon.png" alt="Zhanlong" width="128">
</p>

<h1 align="center">Zhanlong — Voice Macro Controller</h1>

<p align="center">Control your keyboard with voice. Keep your hands on the game.</p>

<p align="center">
  <code>Python 3.10+</code> | <code>Windows</code> | <code>Offline</code> | <code>Open Source</code>
</p>

<p align="center"><strong><a href="README.md">中文版</a></strong></p>

---

## What is this?

Zhanlong is a **fully offline** voice-controlled macro tool. Speak a Chinese keyword into your microphone (e.g., "复制" for copy), and it automatically presses the corresponding keyboard shortcut.

Primary use case: gaming — trigger skills, items, or camera switches by voice while both hands stay on keyboard/mouse.

**Fully offline** — no internet required, no audio data uploaded. All speech recognition runs locally.

---

## Features

- **Voice-triggered keyboard macros** — speak a keyword to execute single keys, combos, or action sequences
- **Keystroke recorder** — record keyboard actions, auto-generate macro sequences (with double-click, delays)
- **Execution modes** — Queue / Latest Wins / Dedup / Instant Override for different gaming scenarios
- **Profile system** — separate configs per game/application
- **Auto window detection** — detects the foreground window and loads the matching Profile
- **Noise filtering (VAD)** — Silero VAD filters background noise to reduce false triggers
- **Automatic Gain Control (AGC)** — dynamically adjusts mic gain for consistent recognition
- **Hot-reload** — switch Profiles without stopping the listener
- **Built-in voice recorder** — press and hold the mic button to record a keyword pronunciation
- **Dark/Light theme** — theme switching support
- **Bilingual UI** — Chinese and English interface

---

## Quick Start

### 1. Setup

```bash
git clone https://github.com/<owner>/zhanlong.git
cd zhanlong
pip install -r requirements.txt
```

> Core dependencies: `sherpa-onnx`, `sounddevice`, `pyautogui`, `PySide6`, `numpy`, `pywin32`

### 2. Model Files

The project includes sherpa-onnx keyword spotting models in `model/`. For VAD support, download the Silero VAD model:

```bash
# Download silero_vad.onnx to model/
# https://github.com/snakers4/silero-vad/raw/master/src/silero_vad/data/silero_vad.onnx
```

### 3. Run

```bash
python main.py
```

### 4. Basic Usage

1. Enter a name (e.g., `copy`)
2. Enter the key sequence (e.g., `(ctrl,c)`), or click "Record Macro" to record
3. Hold the REC button and speak the trigger word
4. Click "Save Binding"
5. Click "Start Listening"

---

## Key Format

| Format | Example | Description |
|--------|---------|-------------|
| Single key | `a` | Press a |
| Combo | `(ctrl,c)` | Ctrl+C, comma-separated in parentheses |
| Sequence | `a b c` | Press a, then b, then c |
| Double-click | `double_click:space` | Double-press space |
| Delay | `(delay,250)` | Wait 250 milliseconds |
| Mixed | `a (ctrl,c) (delay,100) double_click:space` | Execute in order |

---

## Execution Modes

| Mode | Behavior | Use Case |
|------|----------|----------|
| Queue | Execute all commands in order | Crafting/menus |
| Latest Wins | New command interrupts old | Combat/general |
| Dedup | Ignore duplicate commands | Anti-panic |
| Instant Override | Most aggressive interrupt | Competitive |

---

## Profile System

Each Profile is an independent JSON config stored in `profiles/`.

- **Create** — click "New"
- **Switch** — select from dropdown
- **Delete** — click "Delete"
- **Auto-switch** — edit `profiles/window_rules.json` to match window titles via regex

```json
{
  "rules": [
    { "pattern": ".*Genshin.*", "profile": "genshin" },
    { "pattern": ".*VALORANT.*", "profile": "valorant" }
  ]
}
```

---

## Project Structure

```
zhanlong/
├── main.py                  # GUI entry point
├── main.spec                # PyInstaller build config
├── requirements.txt         # Python dependencies
├── assets/
│   ├── zhanlong_icon.ico    # Application icon
│   └── zhanlong_icon.png    # Project icon
├── utils/
│   ├── voice_listener.py    # Audio pipeline (AGC → VAD → KWS → executor)
│   ├── voice_engine.py      # Recording engine (for keyword enrollment)
│   ├── profile_store.py     # Profile data model & persistence
│   ├── keystroke_recorder.py # Keystroke recorder
│   ├── window_watcher.py    # Foreground window detection + auto Profile switch
│   ├── windows_security.py  # Admin privilege detection
│   ├── log_window.py        # Log viewer widget
│   ├── i18n.py              # Internationalization (zh/en)
│   └── theme.py             # Dark/Light themes
├── model/                   # sherpa-onnx model files
│   ├── encoder-*.onnx
│   ├── decoder-*.onnx
│   ├── joiner-*.onnx
│   └── tokens.txt
└── profiles/                # Profile configs (created at runtime)
```

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Speech Recognition | [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) (Zipformer KWS) |
| Noise Filtering | [Silero VAD](https://github.com/snakers4/silero-vad) |
| GUI | PySide6 (Qt 6) |
| Audio Capture | sounddevice |
| Keyboard Simulation | PyAutoGUI |
| Window Detection | pywin32 (win32gui) |

---

## Build EXE

```bash
pyinstaller main.spec
```

Output is in `dist/zhanlong/`.

---

## FAQ

**Q: What languages are supported?**
A: Currently only Chinese (Mandarin). The model is trained on WenetSpeech.

**Q: Will anti-cheat detect this?**
A: This tool simulates keyboard input via `pyautogui`. Some anti-cheat systems may flag it. Use at your own risk.

**Q: Does it need internet?**
A: No. All speech recognition runs locally. No data is uploaded.

**Q: What's the latency?**
A: Keyword detection latency is typically 100-300ms, depending on hardware and keyword complexity.

**Q: How do I add a new voice keyword?**
A: In the GUI, enter a name and key sequence, then hold the REC button and speak the trigger word. The system will automatically recognize the pinyin and bind it.

---

## Disclaimer

This tool simulates keyboard input via `pyautogui`. Some games' anti-cheat systems may flag this as cheating software. Use at your own risk. This software is for educational and entertainment purposes only. Commercial use is prohibited.

---

## Contact

- Content creator: **乖宝喵呜呜** (all platforms)
- QQ Player Group: `1070936439`
- QQ Developer Group: `810385945`

---

## Acknowledgements

- [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) — high-performance offline speech recognition
- [Silero VAD](https://github.com/snakers4/silero-vad) — lightweight voice activity detection
- [WenetSpeech](https://wenet.org.cn/WenetSpeech/) — Chinese speech dataset
