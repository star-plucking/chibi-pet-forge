<p align="center"><strong>English</strong>　·　<a href="README.zh-CN.md"><strong>简体中文</strong></a></p>

<h1 align="center">ChibiPet Forge</h1>

<p align="center">
  <strong>Turn a sentence or a picture into a desktop companion.</strong><br>
  Share tea with Shion, let Tenshi cheer you on, or make your own pet with Gemini.
</p>

<p align="center">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-4774B7?style=flat-square&amp;logo=python&amp;logoColor=white">
  <img alt="PyQt5" src="https://img.shields.io/badge/Qt-PyQt5-24897E?style=flat-square&amp;logo=qt&amp;logoColor=white">
  <img alt="Windows, macOS, Linux" src="https://img.shields.io/badge/Windows%20%C2%B7%20macOS%20%C2%B7%20Linux-495779?style=flat-square">
  <a href="LICENSE"><img alt="MIT code license" src="https://img.shields.io/badge/Code-MIT-C65B64?style=flat-square"></a>
</p>

<p align="center">
  <a href="#send-this-to-gemini-or-antigravity">Create by chat</a>　·　<a href="#quick-start">Quick start</a>　·　<a href="#two-pets">Two pets</a>　·　<a href="#make-a-pet">Make a pet</a>　·　<a href="#screen-commentary">Screen commentary</a>
</p>

<table align="center">
  <tr>
    <td align="center" width="33%">
      <a href="examples/shion/"><img src="examples/shion/frames/tea.png" width="200" alt="Shion holding a cup of tea"></a><br>
      <strong>Shion Yorigami</strong><br>
      <sub>“Tea’s still warm. Want half?”</sub><br><br>
      <a href="examples/shion/character.json">Chinese dialogue</a> · 23 sprites
    </td>
    <td align="center" width="34%">
      <a href="examples/pixel_fox/"><img src="examples/pixel_fox/frames/wave.png" width="200" alt="Kitsu the fox waving hello"></a><br>
      <strong>Kitsu</strong><br>
      <sub>“Tests green! Ship it!”</sub><br><br>
      <a href="examples/pixel_fox/character.json">English dialogue</a> · 4 sprites
    </td>
    <td align="center" width="33%">
      <a href="examples/tenshi/"><img src="examples/tenshi/frames/cheer.png" width="200" alt="Tenshi cheering with both fists raised"></a><br>
      <strong>Tenshi Hinanawi</strong><br>
      <sub>“Go for it. I’ve got your back!”</sub><br><br>
      <a href="examples/tenshi/character.json">Chinese dialogue</a> · 24 sprites
    </td>
  </tr>
</table>

## Send this to Gemini or Antigravity

Copy the prompt and replace the last line with your idea. You can attach a picture, too. [简体中文示例](README.zh-CN.md#把这段话发给-gemini-或-antigravity)

```text
https://github.com/star-plucking/chibi-pet-forge
Read GEMINI.md at the repository root. Draw the poses, write the dialogue, set up the pet and launch it for me.
I want an orange fox called Chestnut. She wears a blue scarf and pretends not to care when she tells me to go to bed.
```

An agent with local tools can follow the [creation guide](GEMINI.md) and run your pet. Agents with image generation built in can draw the sprites without a separate Gemini API key. A chat-only assistant can help prepare files but cannot launch apps on your computer.

## Quick start

All three pets run offline with **no API key**. Use Python 3.10 or newer. Clone the project below or [download the ZIP](https://github.com/star-plucking/chibi-pet-forge/archive/refs/heads/main.zip) and open a terminal in the extracted folder.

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
<summary><strong>Windows · PowerShell commands</strong></summary>

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m chibi_pet run
```

</details>

Kitsu appears in the bottom-right corner. Click to say hello, press <kbd>P</kbd> for a headpat, or press <kbd>Esc</kbd> to quit. To try a different pet, run either command below.

```bash
python -m chibi_pet run examples/shion
python -m chibi_pet run examples/tenshi
```

## Two pets

Launch one pet per terminal with the virtual environment active, or start both from one terminal as shown below. Both appear in the same corner, so drag the top pet aside to see the other.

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

Shion and Tenshi discover each other over local UDP at `127.0.0.1`. Set up [screen commentary](#screen-commentary) to let them trade remarks about what’s on your screen.

| Control | Action |
| --- | --- |
| Click / four quick clicks | Wave or wake up / cry |
| Drag and release / scroll | Toss the pet / resize from 110 to 360 px |
| <kbd>Space</kbd> / <kbd>T</kbd> / <kbd>G</kbd> | Wave / tea break / cheer |
| <kbd>P</kbd> / <kbd>S</kbd> | Headpat / sleep |
| <kbd>M</kbd> then <kbd>W</kbd> <kbd>A</kbd> <kbd>S</kbd> <kbd>D</kbd> | Fly manually. Press <kbd>M</kbd> again to stop. |
| Right-click → **Poses** | Try typing, watching, facepalming and more |

**Adaptive refresh** redraws only changed areas while the pet is idle. Walking, dragging and manual flight target 60 FPS. Poses that reuse the same artwork share a cache of up to 12 scaled sprites per pet.

## Make a pet

<p align="center"><img src="assets/hero_banner.png" width="84%" alt="Illustration of a character sketch becoming waving, typing and tea-drinking sprites"></p>

**By hand** — Copy the [manifest template](characters/template/character.json) to `characters/nova/character.json`. Set `id` to `nova`, then edit the name and dialogue. Add a transparent `frames/idle_1.png` next to the manifest and run `python -m chibi_pet run characters/nova`. For consistent sizing, use a 512 × 512 canvas with the feet at `y=481`.

**With Gemini** — Preview the pose list and sample prompts with a bundled image. A dry run makes no API calls and writes no files.

```bash
python -m chibi_pet forge examples/pixel_fox/frames/wave.png --id nova --lang en --preset mini --dry-run
```

Save your own reference image as `nova.png`, install the generation dependencies and set your key. In PowerShell, replace the `export` line with `$env:GEMINI_API_KEY="your-key"`.

```bash
python -m pip install -r requirements-forge.txt
export GEMINI_API_KEY="your-key"
python -m chibi_pet forge nova.png --id nova --name "Nova" --lang en --preset standard
python -m chibi_pet list
python -m chibi_pet run characters/nova
```

| Preset | Sprites | What you get |
| --- | ---: | --- |
| `mini` | 4 | Idle, wave, happy and typing |
| `standard` | 17 | Adds blinking, walking, dragging, sleeping, tea, cheering and more |
| `full` | 24 | Adds second frames, dizziness, peeking and pouting |

<details>
<summary><strong>Custom poses, model choices and sprite previews</strong></summary>

Specify `--poses idle_1,wave,typing,shock` to override the preset. The [pose catalog](chibi_pet/schema.py) maps missing poses to available artwork. For example, Shion uses her facepalm sprite for the pout action.

The generator sends the reference image to Gemini. It defaults to `gemini-helium` for the character profile and dialogue and `gemini-nano-banana-3` for sprites. Change them with `--text-model` and `--image-model`. Use `--image-model gemini-nano-banana-2.1` for the white-background cutout workflow.

Open `characters/nova/qa_sheet.png` to inspect edges and foot alignment against contrasting backgrounds.

![Kitsu sprite alignment and transparency checks](assets/demo_strip.png)

</details>

## Screen commentary

**Automatic capture is off by default.** When you request commentary or enable the timer, the pet sends a compressed screenshot, character details and any enabled memory context to your chosen OpenAI-compatible vision endpoint.

1. After the first launch, open `~/.config/chibi_pet_forge/roaster_config.json`. Set `base_url` and `model`.
2. Set `CHIBI_ROASTER_API_KEY` in the terminal you use to launch the pets, then start them.
3. Right-click a pet and choose **AI Screen Roast → Roast screen now** for a single response. Enable **Auto-roast timer** for periodic commentary.

<details>
<summary><strong>Example configuration, platform setup and memory</strong></summary>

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

| Platform | Screen capture |
| --- | --- |
| Windows / Linux X11 | Qt `QScreen.grabWindow(0)` |
| macOS | Native `screencapture`. Allow Screen Recording on first use. |
| Linux Wayland | Desktop portal and PipeWire. Requires PyGObject, GStreamer and `pipewiresrc`. |

The timer skips nearly unchanged screens. Each pet saves memories in `~/.config/chibi_pet_forge/memory_<id>.json`. Use the context menu to view, summarize or clear history. Clearing history preserves character lore. Leave `memory_model` empty to summarize with the same model.

</details>

## Development and licensing

[CLI](chibi_pet/__main__.py) · [Character format](chibi_pet/schema.py) · [Generator](chibi_pet/forge.py) · [Sprite processing](chibi_pet/sprites.py) · [Desktop window](chibi_pet/runtime.py) · [Pet communication](chibi_pet/pet_link.py) · [Screen capture](chibi_pet/roaster.py) · [Memory](chibi_pet/memory.py)

<details>
<summary><strong>How the pieces fit together</strong></summary>

```mermaid
flowchart LR
    A[Reference image] --> B[Gemini]
    B --> C[Character profile]
    B --> D[Sprite cleanup]
    C --> E[Character pack]
    D --> E
    E --> F[PyQt5 window]
    F <-->|Local UDP| G[Second pet]
    F -->|Optional screenshot| H[Vision model]
    I[Character memory] --> H
    H -->|Dialogue and poses| F
```

</details>

```bash
python -m chibi_pet doctor
python -m pip install -r requirements-forge.txt
python -m unittest discover -s tests -v
```

The framework and original Kitsu mascot use the [MIT license](LICENSE). The Shion and Tenshi fan artwork is for personal study and non-commercial personal use only. See [sprite credits and terms](examples/NOTICE.md).
