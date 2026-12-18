# System Architecture & Design — Convo Audio Intelligence Platform

## 1. Problem Statement & Core Use Cases

**Convo** is a locally executable, AI-powered audio intelligence platform designed to go beyond conventional Speech-to-Text (STT). Real-world audio contains overlapping speakers, interruptions, environmental sounds, and acoustic context that standard transcription tools miss.

### Core Use Cases (Across All Phases)
1. **Accurate Multilingual Speech Transcription (Phase 1)**: Upload audio files (WAV, MP3, M4A, FLAC, OGG, WEBM) or record directly from a microphone, preprocess audio, detect language, and produce timestamped transcripts.
2. **Holistic Audio Content Understanding (Phase 1)**: Analyze overall acoustic content and audible non-speech/speech context using a local multimodal audio-language model (`Qwen2-Audio-7B-Instruct`), producing structured analysis reports that clearly distinguish *verified model detections* from *inferred interpretations*.
3. **Multi-Speaker Diarization (Phase 2)**: Detect speaker turns, assign consistent anonymous speaker IDs (`Speaker 1`, `Speaker 2`, ...), and attribute transcript segments to speakers.
4. **Overlapping Speech & Environmental Sound Recognition (Phase 3)**: Detect simultaneous speech, separate overlapping speaker streams, and classify non-speech acoustic events (door knocks, footsteps, applause, alarms, etc.) on a unified non-sequential timeline.
5. **Contextual Audio Intelligence & Q&A (Phase 4)**: Correlate speaker activity with environmental events, support audio Q&A, semantic search, and speaker/event analytics using optional local LLMs (Ollama).

---

## 2. Four Development Phases & Upgrade Path

| Phase | Focus | Key Models / Tech | Status |
| :--- | :--- | :--- | :--- |
| **Phase 1** | Speech Recognition & Audio Understanding | `faster-whisper` (`large-v3-turbo`), `Qwen2-Audio-7B-Instruct`, Librosa, FFmpeg | **Current Target** |
| **Phase 2** | Multi-Speaker Recognition & Diarization | `pyannote.audio` (or NVIDIA NeMo) | Planned (Schema & Interfaces Ready) |
| **Phase 3** | Overlapping Speech & Environmental Sound Classification | `SepFormer` / `Asteroid`, `PANNs` / `YAMNet` | Planned (Schema & Interfaces Ready) |
| **Phase 4** | Contextual Audio Intelligence & Complete Integration | Local LLM (`Ollama`), Event Fusion, Q&A, Search | Planned (Schema & Interfaces Ready) |

### How Phase 1 Accommodates Phases 2–4 Without Premature Bloat
- **Pipeline Orchestrator (`PipelineService`)**: Executes modular stage processors in sequence/parallel. Phase 1 runs `PreprocessingStage -> TranscriptionStage -> AudioUnderstandingStage -> ReportBuilderStage`. Future phases plug in `DiarizationStage`, `OverlapSeparationStage`, and `SoundClassificationStage` without rewriting API or DB contracts.
- **Database Schema**: Includes `speakers` and `audio_events` tables (and `speaker_id` foreign key on `transcript_segments`) from Day 1, populated cleanly in Phase 1 (e.g., `audio_events` can store Qwen2-Audio detected acoustic cues or remain empty until Phase 3) and ready for Phase 2/3 without breaking migrations.
- **Storage Abstraction (`StorageBackend`)**: Abstract interface with `LocalFileStorage` implementation, enabling drop-in S3/MinIO object storage later.
- **Unified Timeline Contract**: API responses return `segments` (with optional `speaker_id`, `is_overlapping`) and `events` (with `start_time`, `end_time`, `category`, `source_type`), supporting overlapping intervals rather than forcing a flat text blob.

---

## 3. Overall System Architecture

```mermaid
flowchart TB
    subgraph Frontend["Frontend (React + TypeScript + Vite)"]
        UI["Dashboard / Upload / Recorder"]
        WSClient["WebSocket Client (Live Progress)"]
        Wave["WaveSurfer.js + Interactive Timeline"]
        APIQuery["TanStack Query + Zustand"]
    end

    subgraph Backend["Backend (FastAPI + Python)"]
        REST["REST API (/api/v1/*)"]
        WSEndpoint["WebSocket (/ws/jobs/{job_id})"]
        JobMgr["Async Job Manager & Background Worker"]
        
        subgraph Services["Modular Services"]
            Preproc["AudioPreprocessingService (FFmpeg / Librosa / VAD)"]
            ModelMgr["ModelManager (Lazy Load / Low-VRAM Lifecycle)"]
            WhisperSvc["TranscriptionService (faster-whisper)"]
            QwenSvc["AudioUnderstandingService (Qwen2-Audio)"]
            ReportSvc["ReportService (Structured JSON/Markdown Export)"]
        end
    end

    subgraph Data["Persistence & Storage"]
        DB["SQLAlchemy + Alembic (SQLite dev / PostgreSQL prod)"]
        FS["Local Filesystem Storage (Abstracted)"]
    end

    UI --> APIQuery --> REST
    UI --> Wave
    WSClient <--> WSEndpoint
    REST --> JobMgr
    JobMgr --> Preproc --> WhisperSvc --> QwenSvc --> ReportSvc
    WhisperSvc --> ModelMgr
    QwenSvc --> ModelMgr
    JobMgr --> WSEndpoint
    REST --> DB
    JobMgr --> DB
    Preproc --> FS
```

### Key Architectural Decisions & Justifications

1. **Background Job Execution**:
   - *Alternatives*: (A) Synchronous HTTP request, (B) Celery + Redis, (C) FastAPI `BackgroundTasks` / `asyncio` worker queue with SQLite/PostgreSQL job state + WebSocket progress pub/sub.
   - *Recommendation*: **Option (C) — In-process Async Job Queue with `ThreadPoolExecutor` for CPU/GPU inference + WebSocket progress broadcasting**, backed by DB job state.
   - *Justification*: Long-running AI inference (minutes for long audio) must not block HTTP requests. Celery+Redis adds heavy operational overhead for local Phase 1 development on Windows, whereas a dedicated `JobManager` with a single-GPU worker lock prevents CUDA OOM from concurrent jobs while remaining easy to swap for Celery/RQ in multi-worker production.

2. **GPU Memory Management (`ModelManager`)**:
   - *Context*: Local dev hardware (e.g., RTX 3050 6GB VRAM) cannot hold `Whisper large-v3-turbo` (~2 GB `int8_float16`) and `Qwen2-Audio-7B-Instruct` (~5+ GB 4-bit quantized) simultaneously in VRAM without OOM.
   - *Recommendation*: **Centralized `ModelManager` with `LOW_VRAM_MODE` setting**. When `LOW_VRAM_MODE=true`, models are loaded lazily and unloaded (`del model; gc.collect(); torch.cuda.empty_cache()`) between pipeline stages. Also supports `ENABLE_AUDIO_UNDERSTANDING=true/false` and 4-bit NF4 quantization via `bitsandbytes` when available.

3. **Database**:
   - *Recommendation*: **SQLAlchemy 2.0 (sync/async) + Alembic**, defaulting to **SQLite** for zero-config local dev and **PostgreSQL** via `DATABASE_URL` in Docker/production.

4. **Frontend State**:
   - *Recommendation*: **TanStack Query** for server state (recordings, jobs, reports), **Zustand** for client UI state (active playback timestamp, selected segment, filters), **WaveSurfer.js** for audio waveform playback synchronized with transcript segments.

---

## 4. Repository & Folder Structure

```text
Convo/
├── .env.example
├── .gitignore
├── docker-compose.yml
├── Readme.md
├── docs/
│   ├── ARCHITECTURE.md
│   └── TROUBLESHOOTING.md
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                  # FastAPI app factory, lifespan, CORS, exception handlers
│   │   ├── core/
│   │   │   ├── config.py            # Pydantic BaseSettings (.env driven)
│   │   │   ├── logging.py           # Structured logging setup
│   │   │   └── exceptions.py        # Custom domain exceptions & standardized error responses
│   │   ├── db/
│   │   │   ├── base.py              # SQLAlchemy DeclarativeBase
│   │   │   ├── session.py           # Engine & SessionLocal
│   │   │   └── models.py            # ORM models (AudioFile, ProcessingJob, TranscriptSegment, Speaker, AudioEvent, AnalysisReport)
│   │   ├── schemas/
│   │   │   ├── common.py            # Standard APIResponse, ErrorResponse, Pagination
│   │   │   ├── audio.py             # Audio upload/metadata schemas
│   │   │   ├── job.py               # Job status & WebSocket event schemas
│   │   │   └── report.py            # Transcript, Event, Report & Export schemas
│   │   ├── storage/
│   │   │   ├── base.py              # Abstract StorageBackend
│   │   │   └── local.py             # LocalStorageBackend
│   │   ├── services/
│   │   │   ├── audio_preprocessing.py # FFmpeg conversion, normalization, metadata, chunking/VAD
│   │   │   ├── model_manager.py     # Centralized model loading, device/VRAM management
│   │   │   ├── transcription.py     # faster-whisper service
│   │   │   ├── audio_understanding.py # Qwen2-Audio-7B-Instruct service
│   │   │   ├── report_service.py    # Report aggregation & JSON/TXT/SRT/MD export
│   │   │   ├── pipeline.py          # Phase 1 orchestrator
│   │   │   └── job_manager.py       # Background execution & WebSocket progress manager
│   │   └── api/
│   │       ├── deps.py              # FastAPI dependencies (DB session, storage, job manager)
│   │       ├── v1/
│   │       │   ├── router.py        # v1 router aggregator
│   │       │   ├── health.py        # /health, /health/models
│   │       │   ├── audio.py         # Upload, list, get, stream audio, delete
│   │       │   ├── jobs.py          # Create/trigger job, status, list
│   │       │   └── reports.py       # Get report, timeline, export
│   │       └── ws.py                # WebSocket endpoint /ws/jobs/{job_id}
│   └── tests/
│       ├── conftest.py
│       ├── test_health.py
│       ├── test_storage.py
│       ├── test_preprocessing.py
│       ├── test_api_audio_jobs.py
│       └── test_pipeline_mocked.py
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── index.html
    └── src/
        ├── main.tsx
        ├── App.tsx
        ├── index.css
        ├── types/
        │   └── api.ts               # TypeScript interfaces matching backend schemas
        ├── lib/
        │   ├── api-client.ts        # Fetch/Axios wrapper + error normalization
        │   ├── formatters.ts        # Timestamp, duration, file-size formatters
        │   └── utils.ts             # Tailwind class merge helper
        ├── stores/
        │   └── playerStore.ts       # Zustand store (currentTime, playing, activeSegmentId)
        ├── hooks/
        │   ├── useAudioQueries.ts   # TanStack Query hooks
        │   └── useJobWebSocket.ts   # WebSocket live job progress hook
        ├── components/
        │   ├── layout/
        │   │   └── AppLayout.tsx    # Sidebar/Header navigation shell
        │   ├── ui/                  # Reusable shadcn-style UI primitives (Button, Card, Badge, Progress, Tabs)
        │   ├── audio/
        │   │   ├── AudioUploader.tsx
        │   │   ├── MicRecorder.tsx
        │   │   └── WaveformPlayer.tsx
        │   ├── analysis/
        │   │   ├── TranscriptView.tsx
        │   │   ├── UnifiedTimeline.tsx
        │   │   ├── AudioInsightsPanel.tsx
        │   │   └── JobProgressBanner.tsx
        │   └── history/
        │       └── HistoryTable.tsx
        ├── pages/
        │   ├── DashboardPage.tsx
        │   ├── AnalysisPage.tsx
        │   └── HistoryPage.tsx
        └── test/
            ├── setup.ts
            └── formatters.test.ts
```

---

## 5. API Contracts & Database Schemas

### Database Schema (SQLAlchemy)
1. **`audio_files`**:
   - `id` (UUID/String PK), `original_filename`, `stored_path`, `mime_type`, `file_size_bytes`, `duration_seconds`, `sample_rate`, `channels`, `format`, `source_type` (`upload` | `microphone`), `created_at`
2. **`processing_jobs`**:
   - `id` (UUID/String PK), `audio_file_id` (FK -> `audio_files.id`), `status` (`queued` | `preprocessing` | `transcribing` | `understanding` | `completed` | `failed`), `progress_percent` (float 0–100), `current_stage` (str), `error_message` (nullable str), `model_config_json` (JSON), `started_at`, `completed_at`, `created_at`
3. **`speakers`** *(Phase 2 ready)*:
   - `id` (UUID/String PK), `audio_file_id` (FK), `speaker_label` (e.g. `Speaker 1`), `display_name` (nullable), `confidence` (nullable float)
4. **`transcript_segments`**:
   - `id` (UUID/String PK), `job_id` (FK -> `processing_jobs.id`), `speaker_id` (nullable FK -> `speakers.id`), `segment_index` (int), `start_time` (float), `end_time` (float), `text` (Text), `language` (str), `confidence` (nullable float), `is_overlapping` (bool, default False)
5. **`audio_events`** *(Phase 1 Qwen cues + Phase 3 sound classification)*:
   - `id` (UUID/String PK), `job_id` (FK), `category` (str), `label` (str), `start_time` (float), `end_time` (float), `confidence` (nullable float), `source_type` (`verified_detection` | `model_interpretation`), `description` (nullable Text)
6. **`analysis_reports`**:
   - `id` (UUID/String PK), `job_id` (FK unique), `detected_language` (str), `language_probability` (float), `full_transcript` (Text), `audio_description` (Text — Qwen2-Audio output), `summary` (Text), `acoustic_environment` (nullable str), `verified_detections_json` (JSON), `inferred_interpretations_json` (JSON), `processing_metrics_json` (JSON), `created_at`

### REST & WebSocket API Contracts (`/api/v1`)
- `GET /api/v1/health` — Service health, DB connectivity, FFmpeg availability, GPU/VRAM info.
- `GET /api/v1/health/models` — Loaded/configured model status and device info.
- `POST /api/v1/audio/upload` — Multipart upload (file + optional `source_type`), validates format/size, extracts metadata, saves to storage & DB. Returns `AudioFileResponse`.
- `GET /api/v1/audio` — List uploaded/recorded audio files with latest job status.
- `GET /api/v1/audio/{audio_id}` — Get audio metadata.
- `GET /api/v1/audio/{audio_id}/stream` — Stream audio file (supports HTTP Range requests for WaveSurfer seeking).
- `DELETE /api/v1/audio/{audio_id}` — Delete audio file and associated records.
- `POST /api/v1/jobs` — Start a Phase 1 processing job for `audio_id` (optional config overrides: `language`, `enable_audio_understanding`). Returns `ProcessingJobResponse`.
- `GET /api/v1/jobs/{job_id}` — Get job status, progress, and stage.
- `GET /api/v1/reports/by-job/{job_id}` — Get full structured report (transcript segments, audio events, unified timeline, verified vs inferred sections, metrics).
- `GET /api/v1/reports/by-job/{job_id}/export?format=json|txt|srt|md` — Download formatted report.
- `WS /ws/jobs/{job_id}` — Real-time JSON progress updates: `{ job_id, status, progress_percent, current_stage, message, error }`.

---

## 6. Model Dependencies & Hardware Requirements

| Component | Model / Library | VRAM (GPU) | RAM (CPU) | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Speech Recognition** | `faster-whisper` (`large-v3-turbo`) | ~1.5–2.5 GB (`int8_float16`) | ~4 GB (`int8`) | Fast local CTranslate2 inference; supports CUDA & CPU |
| **Audio Understanding** | `Qwen/Qwen2-Audio-7B-Instruct` | ~5.5 GB (4-bit NF4) / ~15 GB (FP16) | ~16+ GB | Optional/toggleable via `ENABLE_AUDIO_UNDERSTANDING`; sequential unloading in `LOW_VRAM_MODE` |
| **Audio Preprocessing** | `ffmpeg`, `librosa`, `soundfile` | N/A | <500 MB | Normalizes to 16kHz mono WAV for AI models |

### Recommended Hardware
- **Minimum (CPU-only Whisper)**: 4-core CPU, 8–16 GB RAM, 10 GB disk.
- **Recommended (Local GPU — e.g. RTX 3050 6GB)**: NVIDIA GPU with >= 6 GB VRAM, CUDA 12.x, 16 GB+ system RAM, `LOW_VRAM_MODE=true`.
- **Production GPU**: NVIDIA GPU with >= 16–24 GB VRAM (runs Whisper + Qwen2-Audio simultaneously without unloading).

---

## 7. Environment & Installation Instructions

- **OS**: Windows 10/11 or Linux (Ubuntu 22.04+).
- **System Dependencies**: Python 3.11+ (3.11 recommended in Docker), Node.js 20+, FFmpeg on system `PATH`.
- **Configuration**: All paths, model IDs, device settings, and limits are driven by `.env` (documented in `.env.example`). No hardcoded paths or credentials.

---

## 8. Potential Technical Limitations & Mitigations

1. **6 GB VRAM Constraint**: Loading `Qwen2-Audio-7B-Instruct` alongside `Whisper large-v3-turbo` on a 6 GB GPU causes CUDA OOM.
   - *Mitigation*: `ModelManager` enforces `LOW_VRAM_MODE=true` (sequential load/unload + `torch.cuda.empty_cache()`), 4-bit quantization via `bitsandbytes` when available, and graceful degradation if `Qwen2-Audio` cannot fit or is disabled.
2. **Long-Duration Audio**: `Qwen2-Audio-7B-Instruct` has a ~30-second audio window limit per prompt.
   - *Mitigation*: Chunked audio understanding (sampling/segmenting long recordings into <=30s windows and aggregating observations) while `faster-whisper` transcribes the full recording with VAD chunking.
3. **First-Run Model Downloads**: `large-v3-turbo` (~1.6 GB) and `Qwen2-Audio-7B-Instruct` (~15 GB) download from Hugging Face on first run.
   - *Mitigation*: Explicit model cache directory (`MODEL_CACHE_DIR`), clear status reporting via WebSocket (`"Downloading/loading model..."`), and offline mode support (`HF_HUB_OFFLINE`).
4. **Python 3.13 Wheel Availability**: Some ML packages (`bitsandbytes`, `ctranslate2`, `torch`) lag on brand-new Python versions on Windows.
   - *Mitigation*: Pin compatible versions in `pyproject.toml`, verify installation in a local `.venv`, and provide a Python 3.11 Docker environment as a guaranteed reproducible runtime.
