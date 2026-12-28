<p align="center"><a href="README.md">English</a>　·　<strong>简体中文</strong></p>

<h1 align="center">ChibiPet Forge</h1>

<p align="center">
  <strong>一句话或一张图，养一只自己的桌宠。</strong><br>
  让紫苑陪你喝茶，让天子给你打气，或用 Gemini 做一只自己的桌宠。
</p>

<p align="center">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-4774B7?style=flat-square&amp;logo=python&amp;logoColor=white">
  <img alt="PyQt5" src="https://img.shields.io/badge/Qt-PyQt5-24897E?style=flat-square&amp;logo=qt&amp;logoColor=white">
  <img alt="Windows, macOS, Linux" src="https://img.shields.io/badge/Windows%20%C2%B7%20macOS%20%C2%B7%20Linux-495779?style=flat-square">
  <a href="LICENSE"><img alt="框架采用 MIT 许可" src="https://img.shields.io/badge/Code-MIT-C65B64?style=flat-square"></a>
</p>

<p align="center">
  <a href="#把这段话发给-gemini-或-antigravity">一句话创建</a>　·　<a href="#快速开始">快速开始</a>　·　<a href="#双宠同屏">双宠同屏</a>　·　<a href="#制作角色">制作角色</a>　·　<a href="#看屏与对话">看屏与对话</a>
</p>

<table align="center">
  <tr>
    <td align="center" width="33%">
      <a href="examples/shion/"><img src="examples/shion/frames/tea.png" width="200" alt="捧着热茶的依神紫苑"></a><br>
      <strong>依神紫苑</strong> · Shion<br>
      <sub>「茶还热着，分你一半。」</sub><br><br>
      <a href="examples/shion/character.json">中文台词</a> · 23 张立绘
    </td>
    <td align="center" width="34%">
      <a href="examples/pixel_fox/"><img src="examples/pixel_fox/frames/wave.png" width="200" alt="挥手打招呼的小狐狸 Kitsu"></a><br>
      <strong>Kitsu</strong> · 原创小狐狸<br>
      <sub>“Tests green! Ship it!”</sub><br><br>
      <a href="examples/pixel_fox/character.json">英文台词</a> · 4 张立绘
    </td>
    <td align="center" width="33%">
      <a href="examples/tenshi/"><img src="examples/tenshi/frames/cheer.png" width="200" alt="握拳加油的比那名居天子"></a><br>
      <strong>比那名居天子</strong> · Tenshi<br>
      <sub>「交给我，你只管往前冲！」</sub><br><br>
      <a href="examples/tenshi/character.json">中文台词</a> · 24 张立绘
    </td>
  </tr>
</table>

## 把这段话发给 Gemini 或 Antigravity

复制下面这段，最后一行换成你想要的角色。也可以直接附一张参考图。

```text
https://github.com/star-plucking/chibi-pet-forge
请先读仓库根目录的 GEMINI.md，帮我画好动作、写好台词、配置并启动桌宠。
我想要一只叫栗子的橘色小狐狸，戴蓝围巾，嘴硬心软，看我加班就催我睡觉。
```

能操作本机的 AI 会按[创建指南](GEMINI.md)完成配置和启动。自带生图工具的 Agent 可以直接画，无需另配 Gemini API Key。普通聊天窗口可以帮你准备角色文件，无法直接操作你的电脑。

## 快速开始

三个示例都能离线运行，**无需 API 密钥**。准备好 Python 3.10 或更高版本，在终端运行以下命令。也可以[下载源码 ZIP](https://github.com/star-plucking/chibi-pet-forge/archive/refs/heads/main.zip)，解压后进入项目目录。

```bash
git clone https://github.com/star-plucking/chibi-pet-forge.git
cd chibi-pet-forge
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m chibi_pet run
```

<details>
<summary><strong>Windows · PowerShell 启动命令</strong></summary>

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m chibi_pet run
```

</details>

Kitsu 会出现在屏幕右下角。点一下打招呼，按 <kbd>P</kbd> 摸摸头，按 <kbd>Esc</kbd> 退出。换角色时，在项目目录里任选一条命令运行。

```bash
python -m chibi_pet run examples/shion
python -m chibi_pet run examples/tenshi
```

## 双宠同屏

在两个已激活虚拟环境的终端里各启动一个角色。两只桌宠默认都在右下角，拖开上面那只就能看到另一只。也可以在同一个终端里一起启动。

**macOS / Linux**

```bash
python -m chibi_pet run examples/shion &
python -m chibi_pet run examples/tenshi
```

**Windows PowerShell**

```powershell
Start-Process .\.venv\Scripts\python.exe -ArgumentList "-m chibi_pet run examples/shion"
python -m chibi_pet run examples/tenshi
```

紫苑和天子通过本机 `127.0.0.1` UDP 自动发现彼此。想让她们围绕屏幕内容接话，按[看屏与对话](#看屏与对话)配置视觉模型。

| 操作 | 桌宠的反应 |
| --- | --- |
| 单击 / 快速连点四次 | 挥手或醒来 / 委屈地哭起来 |
| 拖动后松手 / 滚轮 | 抛起再落下 / 缩放到 110–360 像素 |
| <kbd>空格</kbd> / <kbd>T</kbd> / <kbd>G</kbd> | 挥手 / 喝茶 / 加油 |
| <kbd>P</kbd> / <kbd>S</kbd> | 摸头 / 睡觉 |
| <kbd>M</kbd> 再按 <kbd>W</kbd> <kbd>A</kbd> <kbd>S</kbd> <kbd>D</kbd> | 手动飞行，再按一次 <kbd>M</kbd> 退出 |
| 右键 → **Poses** | 点播打字、托腮、捂脸等动作 |

**自适应刷新**　待机时，桌宠只重画有变化的区域。行走、拖拽和手动飞行时会恢复约 60 FPS。多个动作可以共用同一张立绘，每只桌宠最多缓存 12 张经过缩放的图片。

## 制作角色

<p align="center"><img src="assets/hero_banner.png" width="84%" alt="从一张角色草图生成挥手、打字和喝茶等桌宠动作的示意图"></p>

**手动制作**　复制[角色模板](characters/template/character.json)到 `characters/nova/character.json`，把 `id` 改为 `nova`，填好名字和台词。在同级的 `frames/` 目录放一张透明背景的 `idle_1.png`，就能用 `python -m chibi_pet run characters/nova` 启动。推荐使用 512 × 512 的画布，脚底对齐到 `y=481`。

**用 Gemini 生成**　先用内置图片预览动作清单和提示词。`--dry-run` 不调用 API，也不写入角色文件。

```bash
python -m chibi_pet forge examples/pixel_fox/frames/wave.png --id nova --preset mini --dry-run
```

准备好自己的参考图 `nova.png`，安装生成依赖并设置环境变量。PowerShell 请把 `export` 那行换成 `$env:GEMINI_API_KEY="你的密钥"`。

```bash
python -m pip install -r requirements-forge.txt
export GEMINI_API_KEY="你的密钥"
python -m chibi_pet forge nova.png --id nova --name "Nova" --lang zh --preset standard
python -m chibi_pet list
python -m chibi_pet run characters/nova
```

| 预设 | 张数 | 包含的动作 |
| --- | ---: | --- |
| `mini` | 4 | 站立、挥手、开心、打字 |
| `standard` | 17 | 加入眨眼、走路、拖拽、睡觉、喝茶、加油等 |
| `full` | 24 | 补齐第二帧、眩晕、探头、鼓脸等动作 |

<details>
<summary><strong>自选动作、模型和立绘检查图</strong></summary>

用 `--poses idle_1,wave,typing,shock` 替代预设。缺少的动作会按[动作对照表](chibi_pet/schema.py)选用已有图片，例如紫苑鼓脸时会用捂脸的立绘。

生成器把参考图发给 Gemini，默认用 `gemini-helium` 写人设和台词，用 `gemini-nano-banana-3` 生成动作。可用 `--text-model` 和 `--image-model` 更换模型。`--image-model gemini-nano-banana-2.1` 使用白底抠图流程。

生成后查看 `characters/nova/qa_sheet.png`，检查深浅背景上的边缘和脚底位置。

![Kitsu 的动作对齐与透明边缘检查图](assets/demo_strip.png)

</details>

## 看屏与对话

**默认关闭自动看屏。** 手动触发或开启定时功能后，桌宠会将压缩截图、角色设定和启用的记忆上下文发送到你配置的 OpenAI 兼容视觉模型。

1. 首次启动后，打开 `~/.config/chibi_pet_forge/roaster_config.json`，填写接口地址 `base_url` 和模型名 `model`。
2. 在启动桌宠的终端里设置环境变量 `CHIBI_ROASTER_API_KEY`，再启动角色。
3. 右键打开 **AI Screen Roast → Roast screen now** 试一次。需要定时触发时，勾选 **Auto-roast timer**。

<details>
<summary><strong>配置示例、截屏方式和记忆管理</strong></summary>

```json
{
  "enabled": false,
  "interval_seconds": 300,
  "diff_threshold": 0.025,
  "base_url": "https://your-endpoint.example/v1",
  "model": "your-vision-model",
  "api_key_env": "CHIBI_ROASTER_API_KEY",
  "max_tokens": 1024,
  "memory_enabled": true,
  "memory_model": ""
}
```

| 平台 | 截屏方式 |
| --- | --- |
| Windows / Linux X11 | Qt 的 `QScreen.grabWindow(0)` |
| macOS | 系统 `screencapture`，首次使用时允许屏幕录制 |
| Linux Wayland | 桌面门户和 PipeWire，需要 PyGObject、GStreamer 和 `pipewiresrc` |

定时模式会跳过变化很小的画面。每只桌宠的记忆保存在 `~/.config/chibi_pet_forge/memory_<id>.json`。通过右键菜单可以查看、压缩或清空记录，清空后保留角色的 `lore`。`memory_model` 留空时使用同一个模型压缩记忆。

</details>

## 开发与许可

[命令行](chibi_pet/__main__.py) · [角色格式](chibi_pet/schema.py) · [素材生成](chibi_pet/forge.py) · [立绘处理](chibi_pet/sprites.py) · [桌宠窗口](chibi_pet/runtime.py) · [多宠通信](chibi_pet/pet_link.py) · [看屏](chibi_pet/roaster.py) · [记忆](chibi_pet/memory.py)

<details>
<summary><strong>查看架构图</strong></summary>

```mermaid
flowchart LR
    A[角色参考图] --> B[Gemini]
    B --> C[人设和台词]
    B --> D[立绘去底与对齐]
    C --> E[角色包]
    D --> E
    E --> F[PyQt5 桌宠窗口]
    F <-->|本机 UDP| G[另一只桌宠]
    F -->|可选截图| H[视觉模型]
    I[角色记忆] --> H
    H -->|台词和动作| F
```

</details>

```bash
python -m chibi_pet doctor
python -m pip install -r requirements-forge.txt
python -m unittest discover -s tests -v
```

框架代码和原创角色 Kitsu 采用 [MIT 许可](LICENSE)。依神紫苑和比那名居天子的同人立绘仅供个人学习和非商业自用，详见[素材来源与使用说明](examples/NOTICE.md)。
