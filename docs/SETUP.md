# Convo Phase 1 — Setup, Execution & Troubleshooting Guide

## 1. Prerequisites (Windows / Linux)

- **Python 3.11+** (tested on Python 3.11 in Docker and Python 3.13 on Windows)
- **Node.js 20+** and `npm`
- **FFmpeg** (`ffmpeg` and `ffprobe` on `PATH`)
- **Optional GPU**: NVIDIA GPU with CUDA drivers for accelerated `faster-whisper` and `Eureka-Audio-Instruct`

---

## 2. Local Development Setup (Windows PowerShell)

### Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Run backend server (from `Convo/` root or `backend/`):
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## 3. Running Automated Tests

### Backend (`pytest`)
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Frontend (`vitest` + TypeScript build)
```powershell
cd frontend
npm run build
npm test
```

---

## 4. Docker Compose Execution

```powershell
Copy-Item .env.example .env
docker compose up --build
```
- Frontend UI: `http://localhost:3000`
- Backend API Docs: `http://localhost:8000/docs`

---

## 5. Troubleshooting

1. **CUDA Out of Memory (6 GB VRAM GPUs such as RTX 3050)**:
   - Keep `LOW_VRAM_MODE=true` in `.env` so `faster-whisper` and `Eureka-Audio-Instruct` (1.7B) swap cleanly in VRAM.
   - If needed, toggle **Enable Eureka-Audio-Instruct Understanding** off in the Workspace UI or set `ENABLE_AUDIO_UNDERSTANDING=false` in `.env` to run Whisper Large V3 Turbo standalone.
2. **First-Run Model Download Delay**:
   - `faster-whisper` (`large-v3-turbo`) and `cslys1999/Eureka-Audio-Instruct` download into `MODEL_CACHE_DIR` (`./data/models`) on first use.
   - Once cached, set `HF_HUB_OFFLINE=true` in `.env` for 100% offline execution.
3. **FFmpeg Not Found**:
   - Verify `ffmpeg -version` works in a new PowerShell window. On Windows, install via `winget install Gyan.FFmpeg`.
