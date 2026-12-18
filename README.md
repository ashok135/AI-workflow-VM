# 5-VM Agentic Workforce & Automated YouTube Studio

Complete infrastructure, orchestration scripts, role definitions, skills, cron schedules, and Telegram assistant code for the **Oracle + 4 Instabox Worker VMs** architecture.

> **Security Note:** All API keys, OAuth tokens, SSH private keys, and Telegram bot tokens are intentionally excluded and read from `.env` / `~/.ssh/` on each host.

---

## 1. 5-VM Architecture Overview

| Node | Host / Alias | Role | Primary Models / Tools | Key Paths |
| :--- | :--- | :--- | :--- | :--- |
| **Oracle (24/7)** | `140.245.199.53` (`hermusaget`) | **Nila** — 24/7 Coordinator, Cron Scheduler, NilaTrack Bridge (`:8787` via Caddy) | `nvidia/nemotron-3.5-super-vl-120b-a12b`, FB `step-5-preview`, `gemini-2.5-flash` | `/home/opc/team/`, `/home/opc/.hermes/cron/` |
| **VM1** | `instabox-ai` | **Personal Assistant** + `@Beetle_juice135bot` Telegram Self-Bot | `gemini-3.5-flash-lite` / `nvidia/nemotron-3.5-super-vl-120b-a12b` | `/data/workspace/personal-assistant/`, `/data/home/beetlejuice-bot/` |
| **VM2** | `bold-maple-7380` | **Video Editor & Renderer** (Runner: Hermes; Creator: `agy` ONLY) | `agy` (`gemini-4-hydrogen-medium` + Nano Banana), `render_router.py`, `tts_and_qc.py`, Kaggle T4, Lightning AI SSH | `/data/workspace/video-editor/`, `/data/home/.hermes/skills/` |
| **VM3** | `hemusyoutube` | **YouTube Manager** (`@deepminute-t6k` uploads, Drive, Sheets) | `yt-manager-flow`, `yt-thumbnail-studio` (`agy`-only) | `/data/workspace/youtube-manager/` |
| **VM4** | `keen-comet-6631` | **n8n Workflow Manager** (`:5678`) | `n8n-manager-flow` | `/data/workspace/n8n-manager/` |

---

## 2. Repository Layout

```text
vm-infra-repo/
├── oracle/
│   ├── MEMORY.md                   # Oracle Nila 24/7 coordinator memory
│   ├── cron/jobs.json              # Daily 5:00 AM IST autonomous 3-video cron
│   ├── team/                       # Delegation & health scripts + NilaTrack HTTP bridge
│   │   ├── _ssh_common.sh
│   │   ├── wake_vm.sh
│   │   ├── delegate_vm.sh
│   │   ├── check_vm.sh
│   │   ├── pull_artifact.sh
│   │   ├── cleanup_job.sh
│   │   ├── keep_vm1_awake.sh
│   │   └── nilatrack_bridge.py
│   └── templates/                  # Canonical ROLE.md & workforce skill templates
├── vm1-assistant/
│   ├── ROLE.md
│   └── beetlejuice-bot/
│       ├── bot.py                  # 1st-person Ashok Telegram bot (auto-lang, friends roast, escalation)
│       └── about_ashok.md          # Complete 17-section personal profile knowledge base
├── vm2-video-editor/
│   ├── ROLE.md
│   ├── config.yaml
│   ├── scripts/
│   │   ├── render_router.py        # Native 1080p web3d / Kaggle Blender router + qc_verify_mp4
│   │   ├── tts_and_qc.py           # edge-tts + kokoro-onnx voices & visual frame QC
│   │   ├── run_agy_thumbnail.sh    # agy Nano Banana thumbnail runner (9:16 & 16:9)
│   │   └── kaggle_gpu_runner.py    # Kaggle T4 headless notebook runner
│   └── skills/
│       ├── video-scriptwriter/     # agy-only scriptwriting + zero-gap speech rule
│       ├── viral-16-styles/        # 16 animation styles + Three.js/TTS templates
│       ├── agy-thumbnail-studio/   # Viral high-CTR thumbnail workflow
│       └── kaggle-gpu-video/       # Kaggle GPU offload skill
├── vm3-youtube-manager/
│   ├── ROLE.md
│   └── skills/
│       ├── yt-manager-flow/
│       └── yt-thumbnail-studio/
└── vm4-n8n-manager/
    └── ROLE.md
```

---

## 3. Daily Autonomous 5:00 AM IST Pipeline (`oracle/cron/jobs.json`)

Runs daily at **`30 23 * * *` UTC (5:00 AM IST)** with zero approval prompts:

1. **Wake & Quota Check:** Wakes `vm2` & `vm3`, checks `agy usage` (`nisha2001t@gmail.com`). If `0%`, skips `agy` tasks and marks them `PENDING` in the report (never uses Flux or NVIDIA codegen).
2. **Video 1 — Short #1 (`9:16`, 35–45s):** Style `#5 Zelva Studio` (2.5D), Voice A (`en-US-AndrewMultilingualNeural` `+8%` / `am_michael`), `9:16` `agy` thumbnail.
3. **Video 2 — Short #2 (`9:16`, 35–45s):** Style `#1 Rick's Clips` (2D-in-3D), Voice B (`en-US-AvaMultilingualNeural` `+6%` / `af_heart`), `9:16` `agy` thumbnail.
4. **Video 3 — Kids Long-Form (`16:9`, 3–4 min):** Bright storybook animation (`#5 Zelva Studio` / `#15 Three D Series`), Voice C (`en-US-AnaNeural` `+2%` child voice / `af_bella`), music + SFX, rendered via Kaggle T4 (`kaggle_gpu_runner.py` / `lightning` fallback) + `1280x720` `agy` thumbnail.
5. **QC & Auto-Publish:** Verifies `qc_verify_mp4(check_visual=True)`, uploads directly to YouTube (`@deepminute-t6k`, `--privacy public`) via VM3, syncs Google Drive & Sheet, cleans up job folders, and sends one final Telegram report.

---

## 4. Uploading as a New GitHub Repo

```bash
cd vm-infra-repo
git init
git add .
git commit -m "chore: export 5-VM workforce, Oracle coordinator, and video pipeline"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-vm-repo>.git
git push -u origin main
```
