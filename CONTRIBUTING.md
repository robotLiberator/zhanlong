# 贡献指南

感谢你对斩龙项目的关注！以下是参与贡献的指引。

---

## 如何贡献

### 报告问题

1. 在 [Issues](../../issues) 中搜索是否已有相同问题
2. 如未找到，创建新 Issue，并包含：
   - 操作系统版本
   - Python 版本
   - 复现步骤
   - 预期行为 vs 实际行为
   - 相关日志输出（如有）

### 提交代码

1. Fork 本仓库
2. 基于 `main` 分支创建功能分支：`git checkout -b feature/your-feature`
3. 编写代码并测试
4. 提交 PR，描述改动内容和动机

---

## 开发环境搭建

```bash
git clone https://github.com/<your-fork>/zhanlong.git
cd zhanlong
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
python main.py
```

核心运行依赖：`sherpa-onnx`, `sounddevice`, `pyautogui`, `PySide6`, `numpy`, `pywin32`

---

## 代码规范

- Python 3.10+，使用类型注解
- 缩进：4 空格
- 命名：函数和变量用 `snake_case`，类用 `PascalCase`
- 注释语言：代码注释可中英文混用，docstring 用中文或英文均可
- 不要添加不必要的注释 — 代码本身应当清晰
- 不要引入未使用的依赖
- GUI 相关的跨线程通信必须使用 Qt Signal，禁止直接从工作线程操作 UI 控件

---

## 项目架构要点

- `ProfileStore` 是唯一的数据持久化层，所有配置读写都经过它
- `VoiceListener` 在独立线程运行，通过回调 + Signal 与 GUI 通信
- `WindowProfileWatcher` 在独立守护线程轮询前台窗口
- 热重载通过 `_reload_event` 机制实现，只有 `_process_audio` 线程触碰 KWS/Stream 对象

---

## PR 要求

- 一个 PR 只做一件事
- 提交信息简洁明了，说明"为什么"而非"做了什么"
- 不破坏现有功能
- 如涉及新依赖，说明必要性

---

## 行为准则

- 尊重所有参与者
- 技术讨论对事不对人
- 不接受恶意代码或后门
