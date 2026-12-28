<p align="center">
  <img src="assets/hero_banner.png" width="100%" alt="ChibiPet Forge — From 1 character image to a living multi-pet AI desktop companion">
</p>

<h1 align="center">ChibiPet Forge</h1>

<p align="center">
  <strong>Drop one character image. Forge a living, talking, multi-pet AI desktop companion in minutes.</strong><br>
  Powered by <strong>Gemini Nano Banana 3</strong> + <strong>Gemini Helium</strong> · Zero-bloat <strong>PyQt5</strong> runtime · Cross-platform screen awareness &amp; memory.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/PyQt5-60_FPS-41CD52?style=for-the-badge&logo=qt&logoColor=white" alt="PyQt5 60 FPS">
  <img src="https://img.shields.io/badge/Gemini-Nano_Banana_3-4285F4?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Gemini Nano Banana 3">
  <img src="https://img.shields.io/badge/OS-Windows_%7C_macOS_%7C_Linux-FF7F6B?style=for-the-badge" alt="Cross-platform">
  <img src="https://img.shields.io/badge/License-MIT-F5C542?style=for-the-badge" alt="MIT License">
</p>

<p align="center">
  <a href="#-quick-start"><strong>Quick Start</strong></a> ·
  <a href="#-forge-your-own-character-with-gemini"><strong>Forge with Gemini</strong></a> ·
  <a href="#-multi-pet-banter--screen-roaster"><strong>Multi-Pet AI</strong></a> ·
  <a href="#-architecture"><strong>Architecture</strong></a> ·
  <a href="#-privacy-by-design"><strong>Privacy</strong></a> ·
  <a href="README.zh-CN.md"><strong>简体中文</strong></a>
</p>

---

<p align="center">
  <img src="assets/demo_strip.png" width="100%" alt="One reference image forged into normalized 512x512 RGBA desktop-pet poses">
</p>

<p align="center">
  <sub>▲ Bundled 100% original demo mascot <strong>Kitsu</strong> (<code>examples/pixel_fox</code>) — generated, cleaned, edge-defringed, and grounded on <code>y=481</code>.</sub>
</p>

---

## Why ChibiPet Forge?

Most desktop pets are locked to one hardcoded character, require manual sprite sheets, or rely on brittle platform-specific hacks. **ChibiPet Forge** splits the **engine** from the **character pack** so anyone can bring *any* original character, mascot, or OC to life in one command:

| Capability | What you get |
| --- | --- |
| **One-image Gemini Forge** | Upload 1 reference image → `gemini-helium` drafts `character.json` (persona, speech style, lore, lines) and `gemini-nano-banana-3` generates consistent RGBA sprites + a dark/teal QA contact sheet. |
| **Zero-bloat 60 FPS Runtime** | Frameless transparent desktop pet with blinking, spring drag/throw physics, headpat/tease-cry reactions, scroll-wheel zoom (`110–360px`), timed naps, and `WASD`/`M` manual flight. |
| **Manifest-Driven Character Packs** | Every pet is just `character.json` + `frames/*.png`. No Python edits required to add a new character, swap themes, or tune bubble colors. |
| **Multi-Pet Loopback Bus** | Launch 2+ pets side by side — they auto-discover each other over `127.0.0.1` UDP, sync focus timers, and perform dynamic multi-beat AI banter in character. |
| **Cross-Platform AI Screen Roaster** | Opt-in screen awareness powered by stdlib `urllib` + Qt `QImage` (zero extra runtime deps): **Wayland PipeWire**, **Windows/X11 `grabWindow(0)`**, and **macOS silent `screencapture`**. |
| **Lore + Compactable Memory** | Immutable character `lore` (survives history clears!) paired with LLM-compressed screen-session summaries stored safely outside the repo (`0600`). |

---

## Architecture

```mermaid
flowchart LR
    Ref["1 Character Reference Image"] --> GeminiText["gemini-helium<br/>Persona · Lore · Lines"]
    Ref --> GeminiImg["gemini-nano-banana-3<br/>Consistent Pose Sprites"]
    GeminiText --> Pack["characters/&lt;id&gt;/<br/>character.json"]
    GeminiImg --> Clean["sprites.py<br/>Alpha / Defringe / y=481 QA"]
    Clean --> Pack
    Pack --> RuntimeA["ChibiPet Runtime A<br/>60 FPS PyQt5 + WASD/M"]
    PackB["Second Character Pack"] --> RuntimeB["ChibiPet Runtime B<br/>60 FPS PyQt5"]
    RuntimeA <-->|"127.0.0.1 UDP Bus"| RuntimeB
    OS["Wayland PipeWire · Win/X11 Qt · macOS screencapture"] --> Roaster["Screen Roaster + Memory<br/>OpenAI-compatible VLM"]
    Roaster --> RuntimeA
    Roaster --> RuntimeB
```

---

## Quick Start

### 1. Run the bundled demo mascot (zero API key needed)

```bash
git clone https://github.com/star-plucking/chibi-pet-forge.git
cd chibi-pet-forge

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python3 -m chibi_pet doctor        # Check PyQt5, screen capture backend, and SDKs
python3 -m chibi_pet run           # Launches Kitsu (examples/pixel_fox)
```

> **Linux Wayland tip:** `chibi_pet.runtime` automatically switches Qt to `xcb` (XWayland) so transparent always-on-top dragging and global positioning work smoothly on GNOME Wayland.

---

## Forge Your Own Character with Gemini

Install the optional forge dependencies (`google-genai >= 3.8.0`, `Pillow`, `numpy`, `scipy`):

```bash
pip install -r requirements-forge.txt
export GEMINI_API_KEY="your-gemini-api-key"
```

Preview prompts and pose plans first with `--dry-run` (free, no API key required):

```bash
python3 -m chibi_pet forge path/to/your_oc.png --id nova --name "Nova" --preset mini --dry-run
```

Then forge the real character pack:

```bash
# Quick 4-pose starter (idle_1, wave, happy_1, typing)
python3 -m chibi_pet forge path/to/your_oc.png --id nova --name "Nova" --preset mini

# Standard 17-pose companion
python3 -m chibi_pet forge path/to/your_oc.png --id nova --name "Nova" --preset standard

# Full 24-pose pack (or pick exact poses with --poses idle_1,wave,typing,shock,pout)
python3 -m chibi_pet forge path/to/your_oc.png --id nova --name "Nova" --preset full

# Optional: use fast gemini-nano-banana-2.1 (solid white bg + automatic floodfill cutout & defringe)
python3 -m chibi_pet forge path/to/your_oc.png --id nova --image-model gemini-nano-banana-2.1 --preset standard
```

Launch your brand-new companion:

```bash
python3 -m chibi_pet list
python3 -m chibi_pet run characters/nova
```

### Pose Presets

| Preset | Count | Included poses |
| --- | :---: | --- |
| `mini` | **4** | `idle_1`, `wave`, `happy_1`, `typing` |
| `standard` | **17** | `idle_1/2`, `wave`, `happy_1/2`, `walk_1/2`, `drag_1`, `sleep_1`, `cry_1`, `eat`, `tea`, `cheer`, `watch_1`, `typing`, `facepalm`, `shock` |
| `full` | **24** | All standard poses + `drag_2`, `sleep_2`, `cry_2`, `watch_2`, `dizzy`, `peek_edge`, `pout` |

> Missing poses automatically fall back to the closest available sprite via `FRAME_FALLBACKS`, so even a 4-pose `mini` pack feels immediately alive.

---

## Multi-Pet Banter & Screen Roaster

Launch any two (or more!) character packs in separate terminals — they discover each other automatically over localhost UDP and perform dynamic multi-beat banter with each character's own personality and lore:

```bash
python3 -m chibi_pet run examples/pixel_fox &
python3 -m chibi_pet run characters/nova &
```

### Enabling AI Screen Awareness (Default OFF)

Right-click any pet → **AI Screen Roast**. On first launch, a neutral config file is created outside the repo at `~/.config/chibi_pet_forge/roaster_config.json` (mode `0600`):

```json
{
  "enabled": false,
  "interval_seconds": 300,
  "diff_threshold": 0.025,
  "base_url": "https://your-openai-compatible-endpoint/v1",
  "model": "your-vision-model",
  "api_key": "",
  "api_key_env": "CHIBI_ROASTER_API_KEY",
  "max_tokens": 1024,
  "memory_enabled": true,
  "memory_model": ""
}
```

### Cross-Platform Capture Matrix

| Platform | Backend | Extra setup |
| --- | --- | --- |
| **Windows 10/11** | Qt `QScreen.grabWindow(0)` | None — works out of the box |
| **macOS** | `/usr/sbin/screencapture -x -t jpg` (silent) | Allow *Screen Recording* in System Settings once |
| **Linux (X11)** | Qt `QScreen.grabWindow(0)` | None — works out of the box |
| **Linux (Wayland)** | `xdg-desktop-portal` ScreenCast + `pipewiresrc` | Grant once; `restore_token` remembers across restarts |

---

## Controls

| Action | Effect |
| --- | --- |
| **Left click** | Friendly wave / wake from sleep |
| **Rapid click (×4)** | Tease-cry with raincloud |
| **Double click** | Toggle nap mode |
| **Drag & release** | Spring-physics throw & bounce |
| **Scroll wheel** | Smooth resize (`110–360px`) |
| **Press `M` + `WASD`** | Manual flight mode (press `M` again to exit) |
| **Shortcuts** | `Space` wave · `T` tea · `G` cheer · `P` happy · `S` sleep · `Esc` quit |
| **Right click** | AI Screen Roast, Memory viewer/compaction, Pose picker, toggles |

---

## Privacy by Design

- **Offline by default:** Screen roasting is `enabled: false` until you explicitly configure an endpoint and turn it on.
- **No secrets in git:** API keys, `restore_token`, and memory files live strictly under `~/.config/chibi_pet_forge/` (`chmod 0600` on POSIX).
- **Loopback-only IPC:** Multi-pet discovery and banter stay strictly on `127.0.0.1` UDP.
- **Frame-diff skip & prompt guardrails:** Unchanged screens skip API calls; system prompts forbid repeating passwords, keys, tokens, emails, URLs, or private chat text.
- **Clean character packs:** Each character's `lore` survives **Clear roast history**, so clearing logs never erases personality.

---

## Project Layout

```text
chibi-pet-forge/
├── assets/                   # README banner & transformation showcase
├── chibi_pet/
│   ├── __main__.py           # CLI: run / forge / list / doctor
│   ├── schema.py             # character.json loader, pose catalog & fallbacks
│   ├── forge.py              # Gemini Helium persona + Nano Banana 3 sprite forge
│   ├── sprites.py            # Alpha/white-bg cleanup, defringe, y=481 align, QA sheet
│   ├── runtime.py            # 60 FPS PyQt5 desktop pet engine
│   ├── pet_link.py           # Cross-platform 127.0.0.1 UDP multi-pet bus
│   ├── roaster.py            # Cross-platform capture + OpenAI-compatible VLM client
│   ├── memory.py             # 0600 JSON memory store + LLM summary compaction
│   └── doctor.py             # Environment readiness checker
├── characters/template/      # Blank starter character.json
├── examples/pixel_fox/       # 100% original runnable demo mascot (Kitsu)
└── tests/                    # Fast unit tests
```

Run the test suite:

```bash
python3 -m unittest discover -s tests -v
```

---

## License

Code and the original **Kitsu** demo mascot are released under the [MIT License](LICENSE). Always ensure you have rights to any reference image you feed into `chibi-forge`.
