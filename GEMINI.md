# ChibiPet Forge · 给创建桌宠的 AI

收到仓库链接和一句角色描述时，你负责把想法做成能运行的桌宠。用户只需描述想要谁，也可以附图。用用户的语言回复。若用户只想了解项目、改代码或审查仓库，按原任务处理。

> 例如「做一只叫栗子的橘色小狐狸，戴蓝围巾，嘴硬心软，看我加班就催我睡觉。」

## 1. 判断用户想做什么

- **运行已有角色**。仓库自带 `examples/shion`、`examples/tenshi`、`examples/pixel_fox`。安装 `requirements.txt`，用第 5 步的 `run` 命令启动对应目录即可。
- **新建角色**。从描述中提取外观、性格、口癖、语言和特殊要求。缺省细节自行补全。没有名字就起一个，不要追问 JSON、文件名、尺寸、动作表或模型参数。
- **只有链接，没有角色需求**。只问一次「想养一只什么样的桌宠？一句话或一张图就够了。」
- **只有聊天能力**。能导出文件时，交付包含你写好的配置和可用立绘的角色包。没有本地文件或终端权限时，说明哪些步骤未执行，并给用户一段可以带到 Antigravity 的完整指令，保留原始角色描述。只读网页时，可在 `https://raw.githubusercontent.com/star-plucking/chibi-pet-forge/main/` 后拼接下文的仓库相对路径来读取模板或源码。

## 2. 准备本地环境

已在项目中就复用当前目录。否则克隆 https://github.com/star-plucking/chibi-pet-forge 再进入仓库。使用 Python 3.10+ 和项目虚拟环境。从仓库根目录运行，优先复用已有环境。

| 平台 | 创建虚拟环境 | 后文的 PY |
| --- | --- | --- |
| macOS / Linux | `python3 -m venv .venv` | `.venv/bin/python` |
| Windows | `py -3 -m venv .venv` | `.venv\Scripts\python.exe` |

将命令中的 `PY` 替换为上表的解释器路径。用自己的生图工具制作角色时，运行 `PY -m pip install -r requirements-pack.txt`。这条路径无需额外的 Gemini API Key。

## 3. 由你写好角色

为角色取一个简短的小写英文 ID，仅用字母、数字和下划线，如 `lizi`。先检查 `characters/` 和 `examples/`，同名就另取新 ID。以下示例均把 `lizi` 换成实际 ID。每个新角色放在独立目录，保留已有角色和源文件。

依据 [模板](characters/template/character.json) 和 [完整示例](examples/shion/character.json)，直接写入 `characters/lizi/character.json`。打开 [schema.py](chibi_pet/schema.py) 核对字段。不要把模板交给用户填写。

- `id` 与目录名一致。填写 `display_name`、`tagline`、`visual_description`、`personality`、`speech_style`、`lore` 和 `theme`。把外观特征写具体，让画师能认出同一个角色。
- `sprite` 采用 `{"frames_dir":"frames","default_size":180,"foot_y":481}`。按角色设定填写 `flight_enabled`。
- 按 `DEFAULT_LINES` 的每个键写 2 句符合角色口吻的台词，另补 `wave` 和 `happy`。用用户指定的语言，避免遗留模板文案。例如栗子会说「我才没等你下班。是可可要凉了。」

## 4. 画出同一只角色的不同动作

有内置生图工具时直接使用。先画 `idle_1`，有用户参考图就以它为准。后续动作始终引用第一张定稿，保持脸、服装、配饰、比例和线条一致。每个动作一张方形 PNG，全身入画，留边，透明底或纯白底，无文字、投影或边框。不要把同一张图片复制成多个动作。

默认做快速版，文件名如下。

| 角色原图 | 动作 |
| --- | --- |
| `characters/lizi/raw/idle_1.png` | 正面自然站立 |
| `characters/lizi/raw/wave.png` | 举手打招呼 |
| `characters/lizi/raw/happy_1.png` | 开心蹦跳 |
| `characters/lizi/raw/typing.png` | 坐着敲笔记本电脑 |

用户要更多动作时，按 [schema.py](chibi_pet/schema.py) 中的 `POSE_PRESETS` 和 `STANDARD_POSES` 补齐。标准版 `standard` 有 17 张，完整版 `full` 有 24 张。原图准备好后执行对应预设。

```sh
PY -m chibi_pet pack characters/lizi --preset mini
```

该命令只处理本地图片，自动去底、对齐脚底、输出 512 × 512 透明帧和 `qa_sheet.png`。原图保留在 `raw/`。在本机有图形桌面时，命令末尾加 `--run` 即可在打包后直接启动。检查预览图，修正被裁掉的耳朵、白底残留或角色跑样，再重新打包。

**用户已有参考图并希望调用 Gemini API 时**，也可用仓库已有的 `forge` 生成动作。先安装 `requirements-forge.txt`，使用本机已有的 `GEMINI_API_KEY`，不要索取聊天中的明文密钥。用 `PY -m chibi_pet forge "参考图.png" --id lizi --preset mini --lang zh --skip-persona`，再写入第 3 步设计的个性化配置，因为此命令会生成默认配置。这条路径产出的 `frames/` 可直接运行，无需再执行 `pack`。

没有生图能力时，优先使用用户提供的可用原图。仅有一张图时，可以先制作只有 `idle_1` 的静态预览，明确说明缺少哪些动作。没有任何图片时，交付已完成的角色设定和逐张绘图提示，指出还需要的生图能力。

## 5. 验收和交付

运行 `PY -m chibi_pet list` 核对名称和帧数。在用户的图形桌面用后台进程启动一次（如果已经用了 `--run` 就跳过启动），检查窗口可见、能打招呼和切换动作。若在无桌面的远程环境中，交付含 `character.json`、`frames/`、`qa_sheet.png` 的角色文件夹或 ZIP，并注明没有实机启动。

```sh
PY -m chibi_pet run characters/lizi
```

最后只需给出角色名字、预览图、实际保存位置、启动状态和下次打开的方法。创建角色不需要开启读屏、设置自启动、改写其他宠物的配置或推送私有素材。若用户明确要求这些额外操作，再按对应任务处理。
