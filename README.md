<p align="center">
  <img src="assets/zhanlong_icon.png" alt="斩龙" width="128">
</p>

<h1 align="center">斩龙 (Zhanlong) — 语音宏控制器</h1>

<p align="center">用声音操控键盘，让双手专注游戏。</p>

<p align="center">
  <code>Python 3.10+</code> | <code>Windows</code> | <code>离线运行</code> | <code>开源</code>
</p>

<p align="center"><strong><a href="README_EN.md">English Version</a></strong></p>

---

## 这是什么？

斩龙是一个**本地离线**的语音控制工具。你对着麦克风说一个中文词语（如"复制"、"粘贴"），它就会自动帮你按下对应的键盘快捷键。

核心场景是游戏：双手忙于操作时，用语音触发技能、道具、切换视角等操作。

**完全离线** — 不需要联网，不上传任何音频数据。语音识别全部在本地完成。

---

## 功能一览

- **语音触发键盘宏** — 说出关键词，自动执行单键、组合键、连招序列
- **按键录制器** — 录制键盘操作，自动生成宏序列（含双击、延迟）
- **执行模式** — 排队 / 最新优先 / 去重 / 立即覆盖，适配不同游戏场景
- **Profile 系统** — 不同游戏/应用各有独立配置，互不干扰
- **窗口自动切换** — 检测当前前台窗口，自动加载对应 Profile
- **噪音过滤 (VAD)** — Silero VAD 语音活动检测，减少环境噪音误触发
- **自动增益控制 (AGC)** — 动态调整麦克风增益，适应不同音量
- **热重载** — 切换 Profile 无需停止监听，实时生效
- **关键词录入** — 内置录音功能，对着麦克风说一遍即可绑定发音
- **深色/浅色主题** — 支持主题切换
- **中英双语** — 界面支持中文和英文

---

## 快速开始

### 1. 环境准备

```bash
git clone https://github.com/<owner>/zhanlong.git
cd zhanlong
pip install -r requirements.txt
```

> 核心依赖：`sherpa-onnx`, `sounddevice`, `pyautogui`, `PySide6`, `numpy`, `pywin32`

### 2. 模型文件

项目已内置 sherpa-onnx 关键词检测模型（`model/` 目录）。如需 VAD 功能，还需下载 Silero VAD 模型：

```bash
# 下载 silero_vad.onnx 放入 model/ 目录
# https://github.com/snakers4/silero-vad/raw/master/src/silero_vad/data/silero_vad.onnx
```

### 3. 启动

```bash
python main.py
```

### 4. 基本用法

1. 在"名称"输入绑定名称（如 `复制`）
2. 在"按键"输入按键序列（如 `(ctrl,c)`），或点击"录制宏"录制
3. 点击 REC 按钮录入语音发音
4. 点击"保存绑定"
5. 点击"开启监听"

---

## 按键格式说明

| 格式 | 示例 | 说明 |
|------|------|------|
| 单键 | `a` | 按一下 a |
| 组合键 | `(ctrl,c)` | Ctrl+C，括号内逗号分隔 |
| 连续按键 | `a b c` | 依次按 a、b、c |
| 双击 | `double_click:space` | 双击空格 |
| 延迟 | `(delay,250)` | 等待 250 毫秒 |
| 混合 | `a (ctrl,c) (delay,100) double_click:space` | 依次执行 |

---

## 执行模式

| 模式 | 行为 | 适用场景 |
|------|------|---------|
| 排队 | 按顺序执行所有命令 | 制作/菜单操作 |
| 最新优先 | 新命令打断旧命令 | 战斗/通用 |
| 去重 | 忽略重复的相同命令 | 防误触 |
| 立即覆盖 | 最激进打断，立即执行新命令 | 竞技 |

---

## Profile 系统

每个 Profile 是一个独立的 JSON 配置文件，存储在 `profiles/` 目录下。

- **创建** — 点击 "新建" 按钮
- **切换** — 通过下拉框选择
- **删除** — 点击 "删除" 按钮
- **自动切换** — 编辑 `profiles/window_rules.json`，按窗口标题正则匹配自动加载 Profile

```json
{
  "rules": [
    { "pattern": ".*原神.*", "profile": "genshin" },
    { "pattern": ".*VALORANT.*", "profile": "valorant" }
  ]
}
```

---

## 项目结构

```
zhanlong/
├── main.py                  # GUI 入口
├── main.spec                # PyInstaller 打包配置
├── requirements.txt         # Python 依赖
├── assets/
│   ├── zhanlong_icon.ico    # 应用图标
│   └── zhanlong_icon.png    # 项目图标
├── utils/
│   ├── voice_listener.py    # 音频管线 (AGC → VAD → KWS → 执行器)
│   ├── voice_engine.py      # 录音引擎 (用于录入关键词发音)
│   ├── profile_store.py     # Profile 数据模型与持久化
│   ├── keystroke_recorder.py # 按键录制器
│   ├── window_watcher.py    # 前台窗口检测 + Profile 自动切换
│   ├── windows_security.py  # 管理员权限检测
│   ├── log_window.py        # 日志窗口
│   ├── i18n.py              # 国际化 (中/英)
│   └── theme.py             # 深色/浅色主题
├── model/                   # sherpa-onnx 模型文件
│   ├── encoder-*.onnx
│   ├── decoder-*.onnx
│   ├── joiner-*.onnx
│   └── tokens.txt
└── profiles/                # Profile 配置文件 (运行时生成)
```

---

## 技术栈

| 组件 | 技术 |
|------|------|
| 语音识别 | [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) (Zipformer KWS) |
| 噪音过滤 | [Silero VAD](https://github.com/snakers4/silero-vad) |
| GUI | PySide6 (Qt 6) |
| 音频采集 | sounddevice |
| 键盘模拟 | PyAutoGUI |
| 窗口检测 | pywin32 (win32gui) |

---

## 打包为 EXE

```bash
pyinstaller main.spec
```

打包后的文件在 `dist/zhanlong/` 目录下。

---

## FAQ

**Q: 支持哪些语言？**
A: 当前仅支持中文（普通话），模型基于 WenetSpeech 训练。

**Q: 会被游戏反作弊检测吗？**
A: 本工具通过 `pyautogui` 模拟键盘按键，部分游戏的反作弊系统可能将其判定为外挂。使用前请了解风险。

**Q: 需要联网吗？**
A: 不需要。所有语音识别在本地完成，不上传任何数据。

**Q: 延迟多大？**
A: 关键词检测延迟通常在 100-300ms 范围内，取决于硬件和关键词复杂度。

**Q: 如何添加新的语音关键词？**
A: 在 GUI 中输入名称和按键，然后长按 REC 按钮说出发音，系统会自动识别拼音并绑定。

---

## 免责声明

本工具通过模拟键盘按键实现语音控制，可能被部分游戏反作弊系统判定为外挂。使用前请确认您已了解风险，并自行承担一切后果。本软件仅用于技术学习与娱乐，禁止用于商业用途。

---

## 联系方式

- 视频平台全网同名：**乖宝喵呜呜**
- QQ 玩家群：`1070936439`
- QQ 开发群：`810385945`

---

## 致谢

- [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) — 高性能离线语音识别引擎
- [Silero VAD](https://github.com/snakers4/silero-vad) — 轻量级语音活动检测
- [WenetSpeech](https://wenet.org.cn/WenetSpeech/) — 中文语音数据集
