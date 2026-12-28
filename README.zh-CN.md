<p align="center">
  <img src="assets/hero_banner.png" width="100%" alt="ChibiPet Forge — 上传一张角色图，铸造会动会吐槽的 AI 桌宠">
</p>

<h1 align="center">ChibiPet Forge</h1>

<p align="center">
  <strong>上传一张角色图，几分钟铸造出会眨眼、会飞、会看屏吐槽、能双人说相声的开源 AI 桌宠。</strong><br>
  基于 <strong>Gemini Nano Banana 3</strong> + <strong>Gemini Helium</strong> · 零膨胀 <strong>PyQt5</strong> 60 FPS 引擎 · 跨平台记忆与多宠联动。
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/PyQt5-60_FPS-41CD52?style=for-the-badge&logo=qt&logoColor=white" alt="PyQt5 60 FPS">
  <img src="https://img.shields.io/badge/Gemini-Nano_Banana_3-4285F4?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Gemini Nano Banana 3">
  <img src="https://img.shields.io/badge/平台-Windows_%7C_macOS_%7C_Linux-FF7F6B?style=for-the-badge" alt="Cross-platform">
  <img src="https://img.shields.io/badge/License-MIT-F5C542?style=for-the-badge" alt="MIT License">
</p>

<p align="center">
  <a href="#-快速体验"><strong>快速体验</strong></a> ·
  <a href="#-用-gemini-一键铸造你的角色"><strong>Gemini 生成角色</strong></a> ·
  <a href="#-多宠互动与-ai-看屏吐槽"><strong>AI 吐槽与记忆</strong></a> ·
  <a href="#-架构总览"><strong>架构总览</strong></a> ·
  <a href="README.md"><strong>English</strong></a>
</p>

---

<p align="center">
  <img src="assets/demo_strip.png" width="100%" alt="原创示例角色 Kitsu 的动作帧对齐与双底色验收效果">
</p>

<p align="center">
  <sub>▲ 内置 100% 原创示例角色 <strong>Kitsu</strong>（<code>examples/pixel_fox</code>）—— 去底、边缘去晕边、<code>512×512</code> 脚底对齐 <code>y=481</code>。</sub>
</p>

---

## 核心亮点

- **一张图生成整套角色包**：传一张角色参考图，`gemini-helium` 自动生成人设/口癖/剧情记忆/台词，`gemini-nano-banana-3` 批量生成风格统一的透明底 Q 版动作，并自动输出暗色/青色双底 QA 检查图。
- **配置驱动，不用改引擎代码**：每只桌宠只是一个文件夹（`character.json` + `frames/*.png`），换皮肤、改气泡色、加背景设定全靠 JSON。
- **零额外运行依赖的跨平台引擎**：运行时只依赖 `PyQt5`（HTTP 走标准库 `urllib`，缩图/帧差走 Qt `QImage`），原生适配 **Windows / macOS / Linux（Wayland PipeWire & X11）**。
- **多宠自动组队吐槽**：同时启动两只或多只角色，自动通过 `127.0.0.1` UDP 发现彼此，同步番茄专注、接梗互动。
- **剧情记忆 + 自动压缩**：角色 `lore` 与日常吐槽历史分开存放（清空记录不会失忆），对话攒满自动调用 LLM 压缩成长期摘要，权限 `0600` 存在仓库外。

---

## 架构总览

```mermaid
flowchart LR
    Ref["1 张角色参考图"] --> Helium["gemini-helium<br/>人设 · 口癖 · Lore · 台词"]
    Ref --> NB3["gemini-nano-banana-3<br/>风格一致的多动作立绘"]
    Helium --> Pack["characters/&lt;id&gt;/<br/>character.json"]
    NB3 --> Clean["sprites.py<br/>透明抠图 / 去白边 / y=481 对齐"]
    Clean --> Pack
    Pack --> PetA["桌宠进程 A<br/>60 FPS · WASD/M 飞行"]
    PackB["第二个角色包"] --> PetB["桌宠进程 B<br/>60 FPS · 独立人设"]
    PetA <-->|"127.0.0.1 UDP 回环"| PetB
    OS["Wayland PipeWire · Win/X11 Qt · macOS screencapture"] --> Roast["AI 看屏吐槽 + 记忆压缩"]
    Roast --> PetA
    Roast --> PetB
```

---

## 快速体验

```bash
git clone https://github.com/star-plucking/chibi-pet-forge.git
cd chibi-pet-forge

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python3 -m chibi_pet doctor        # 检查环境与截屏后端
python3 -m chibi_pet run           # 启动内置原创示例 Kitsu
```

---

## 用 Gemini 一键铸造你的角色

```bash
pip install -r requirements-forge.txt
export GEMINI_API_KEY="你的 Gemini API Key"

# 先免费预览提示词与动作清单（不调 API）
python3 -m chibi_pet forge path/to/your_oc.png --id nova --name "Nova" --preset mini --dry-run

# 生成 4 帧体验包 / 17 帧标准包 / 24 帧完整包
python3 -m chibi_pet forge path/to/your_oc.png --id nova --name "Nova" --preset standard

# 或改用高速 gemini-nano-banana-2.1（纯白底 + 自动洪泛抠图去晕边）
python3 -m chibi_pet forge path/to/your_oc.png --id nova --image-model gemini-nano-banana-2.1 --preset standard

# 查看并启动
python3 -m chibi_pet list
python3 -m chibi_pet run characters/nova
```

---

## 多宠互动与 AI 看屏吐槽

直接同时跑两个角色包，它们会自动在局域网回环 UDP 里发现对方并联动吐槽：

```bash
python3 -m chibi_pet run examples/pixel_fox &
python3 -m chibi_pet run characters/nova &
```

右键任意桌宠 → **AI Screen Roast**。默认**关闭**，配置文件在 `~/.config/chibi_pet_forge/roaster_config.json`（POSIX 权限 `0600`），支持任意 OpenAI 兼容多模态网关；可单独配置 `memory_model` 做记忆压缩。

| 系统 | 截屏方案 | 授权说明 |
| --- | --- | --- |
| **Windows 10/11** | Qt `QScreen.grabWindow(0)` | 免授权 |
| **macOS** | `/usr/sbin/screencapture -x -t jpg` | 首次在「系统设置 → 录屏与系统录音」勾选 |
| **Linux X11** | Qt `QScreen.grabWindow(0)` | 免授权 |
| **Linux Wayland** | `xdg-desktop-portal` ScreenCast + `pipewiresrc` | 首次弹窗授权一次，`restore_token` 跨重启记住 |

---

## 许可协议

代码与原创示例角色 **Kitsu** 采用 [MIT License](LICENSE) 开源。使用 `chibi-forge` 生成角色包时，请确保你拥有所上传参考图的合法使用权。
