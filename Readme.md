# PROJECT MASTER PROMPT
## Local AI-Powered Multi-Speaker Audio Intelligence & Environmental Sound Understanding System

### 1. PROBLEM STATEMENT

We aim to develop a production-grade, locally executable AI-powered audio intelligence system that goes beyond conventional Speech-to-Text (STT) applications.

Traditional speech recognition systems primarily focus on converting spoken language into textual representations. However, real-world audio environments contain multiple simultaneous speakers, interruptions, background conversations, environmental sounds, and other acoustic events.

Most conventional transcription applications cannot comprehensively understand these different audio components within a unified system.

Our objective is to develop an intelligent audio processing platform capable of:

- Accurately transcribing spoken conversations.
- Detecting and distinguishing multiple speakers.
- Identifying simultaneous and overlapping speech.
- Separating overlapping speakers wherever technically possible.
- Recognizing environmental and non-speech audio events.
- Understanding the overall acoustic environment.
- Generating a chronological, timestamped representation of everything detected in an audio recording.

The entire AI inference pipeline must run locally using open-source pretrained models, without depending on paid cloud-based speech recognition or audio intelligence APIs.

The system must be modular, scalable, maintainable, and designed to accommodate increasingly sophisticated audio intelligence capabilities across multiple development phases.

---

### 2. DETAILED SOLUTION

Develop a unified audio intelligence platform consisting of specialized AI processing modules integrated through a common backend.

#### A. Audio Input Management

The application must support:

- Audio file uploads.
- WAV, MP3, and other commonly supported audio formats.
- Microphone-based audio recording.
- Long-duration audio recordings.
- Audio validation and metadata extraction.
- Configurable audio preprocessing.

#### B. Audio Preprocessing

Implement a dedicated preprocessing pipeline responsible for:

- Audio format validation.
- Sampling-rate normalization.
- Channel handling (mono/stereo).
- Audio segmentation and chunking.
- Noise handling.
- Voice Activity Detection (VAD).
- Maintaining original timestamps across processing stages.

Preprocessing must preserve the information necessary for downstream AI models.

#### C. Speech Recognition

Integrate locally hosted pretrained speech recognition models to:

- Convert speech into accurate text.
- Support multilingual transcription.
- Identify the spoken language where possible.
- Generate timestamped speech segments.
- Preserve punctuation and sentence boundaries.
- Handle long recordings through chunked inference.

The transcription module must be independent of speaker diarization and environmental sound classification.

#### D. Speaker Diarization

Implement a speaker identification and diarization module that can:

- Detect different speakers.
- Assign consistent anonymous speaker identifiers.
- Identify when each speaker starts and stops speaking.
- Generate speaker-specific timestamps.
- Track speakers throughout an audio recording.

Future extensions may include optional consent-based speaker enrollment and voice-profile matching.

#### E. Overlapping Speech Processing

Implement a dedicated module to:

- Detect simultaneous speech.
- Identify overlapping speech intervals.
- Attempt to separate individual speaker audio streams.
- Transcribe separated speech independently.
- Reconcile separated transcripts with the original audio timeline.

The system must not assume that speaker diarization automatically separates overlapping audio.

#### F. Environmental Sound Recognition

Implement an independent audio event classification module capable of detecting sounds such as:

- Door knocking.
- Footsteps.
- Clapping and applause.
- Laughter.
- Alarms.
- Vehicle sounds.
- Glass breaking.
- Animal sounds.
- Machinery and background noise.

Each detected event should contain:

- Event category.
- Start timestamp.
- End timestamp.
- Confidence score.
- Optional descriptive interpretation.

#### G. Audio Intelligence and Context Understanding

Develop a contextual intelligence layer that combines:

- Speech transcripts.
- Speaker information.
- Overlapping speech intervals.
- Environmental sound events.
- Audio timestamps.

The system should generate structured audio summaries and chronological event reports.

An optional locally hosted Large Language Model may be used for summarization and contextual interpretation.

The system must distinguish verified model detections from inferred interpretations. It must never invent speakers, conversations, or environmental events.

#### H. Unified Audio Timeline

The application must provide a synchronized timeline representing all detected events.

Example:

00:00–00:05 | Speaker 1 | Spoken sentence.

00:03–00:07 | Speaker 2 | Overlapping spoken sentence.

00:08–00:09 | Environmental Sound | Door knocking.

00:10–00:12 | Speaker 1 | Spoken sentence.

The timeline must support overlapping events instead of forcing all events into a sequential representation.

---

### 3. TECHNOLOGY STACK

Build the application using a modern, maintainable, production-oriented technology stack.

#### FRONTEND

- React.js with TypeScript.
- Vite as the frontend build tool.
- Tailwind CSS for styling.
- shadcn/ui for reusable interface components.
- React Router for application navigation.
- TanStack Query for server-state management.
- Zustand for lightweight client-side state management.
- WaveSurfer.js for audio waveform visualization.
- Recharts for analytical visualizations.
- WebSocket client for live processing updates.

Frontend requirements:

1. Professional, modern, responsive dashboard.
2. Audio upload and microphone recording interface.
3. Audio playback with synchronized transcripts.
4. Speaker-specific transcript visualization.
5. Environmental sound event visualization.
6. Interactive audio timeline.
7. Processing progress and status indicators.
8. Model confidence and error indicators.
9. Audio analysis history.
10. Export functionality for generated reports.

The frontend must be modular and use reusable components rather than a single large application component.

#### BACKEND

- Python 3.11 or compatible supported version.
- FastAPI as the primary backend framework.
- Pydantic for request and response validation.
- SQLAlchemy for database operations.
- Alembic for database migrations.
- WebSockets for real-time communication.
- PyTorch as the primary AI framework.
- Hugging Face Transformers for supported pretrained models.
- faster-whisper for optimized Whisper inference.

Backend requirements:

1. Modular API architecture.
2. Dedicated services for each AI processing task.
3. Centralized model management.
4. Audio preprocessing service.
5. Asynchronous processing for long recordings.
6. Background task execution and job management.
7. Standardized API responses.
8. Centralized exception handling.
9. Logging and processing metrics.
10. Configurable model loading and inference settings.

Long-duration AI inference must not block ordinary API requests.

#### AI / MACHINE LEARNING STACK

Primary models and tools:

**Speech Recognition**
- OpenAI Whisper Large V3 Turbo.
- faster-whisper for local inference.

**Audio Understanding**
- Qwen2-Audio-7B-Instruct.

**Speaker Diarization (Future Phase)**
- pyannote.audio.
- NVIDIA NeMo as an alternative evaluation framework.

**Overlapping Speech Separation (Future Phase)**
- SepFormer.
- Asteroid toolkit.
- Other suitable pretrained source separation models.

**Environmental Sound Classification (Future Phase)**
- PANNs.
- YAMNet.
- Other suitable pretrained audio event classification models.

**Audio Processing**
- Librosa.
- SoundFile.
- FFmpeg.
- DeepFilterNet where appropriate.

**Optional Local LLM**
- Ollama for local language-model orchestration and summarization.

All AI models must be downloaded and executed locally. Model selection must consider inference speed, hardware availability, accuracy, memory requirements, licensing, and offline deployment feasibility.

Do not introduce unnecessary AI frameworks or redundant models.

#### DATABASE AND STORAGE

Initial database:
- SQLite for early development and local prototyping.

Production-ready database architecture:
- PostgreSQL.

File storage:
- Local filesystem initially.
- Abstract storage interface to support future object-storage integration.

Store:
- Audio metadata.
- Processing job information.
- Transcription segments.
- Speaker information.
- Audio event information.
- Model configuration.
- Processing status.
- Generated reports.

Avoid storing large binary audio files directly inside relational database tables.

#### DEVOPS AND ENVIRONMENT

- Docker for containerization.
- Docker Compose for multi-service orchestration.
- Environment variables for configuration.
- `.env.example` for environment documentation.
- Structured application logging.
- Health-check endpoints.
- Automated testing with Pytest.
- Frontend testing using Vitest.
- Git and GitHub for version control.
- CI/CD readiness.

The system must support local development on Windows and Linux, with GPU acceleration where supported.

Do not make Kubernetes a prerequisite for the initial implementation.

---

### 4. CURRENT PHASE PLAN

The complete project will be implemented through FOUR major phases.

The architecture must account for all four phases, but implementation must proceed incrementally.

#### PHASE 1 — Speech Recognition and Audio Understanding

CURRENT IMPLEMENTATION PHASE.

Objective:

Build the foundation of the audio intelligence platform.

Required capabilities:

1. Upload audio recordings.
2. Record audio using a microphone.
3. Preprocess audio.
4. Perform local speech-to-text conversion.
5. Generate timestamped transcripts.
6. Identify spoken language.
7. Analyze overall audio content.
8. Generate descriptions of audible events using an audio-understanding model.
9. Combine transcription and audio understanding into a structured report.
10. Store audio metadata, transcription, and analysis results.

Primary models:

- Whisper Large V3 Turbo.
- Qwen2-Audio-7B-Instruct.

Phase 1 deliverables:

- Functional React frontend.
- Functional FastAPI backend.
- Local AI inference pipeline.
- Audio upload and recording.
- Accurate timestamped transcription.
- Audio content description.
- Structured audio analysis report.
- Database integration.
- Docker-based development environment.
- Automated tests.

Phase 1 must establish a stable foundation for subsequent phases.

#### PHASE 2 — Multi-Speaker Recognition and Diarization

Objective:

Enable the system to distinguish different speakers within the same recording.

Required capabilities:

1. Detect speaker changes.
2. Assign consistent speaker IDs.
3. Generate speaker-specific transcripts.
4. Identify the start and end of each speaker segment.
5. Maintain speaker identity consistency across long recordings.
6. Display individual speaker timelines.
7. Evaluate diarization accuracy.

Primary technologies:

- pyannote.audio.
- NVIDIA NeMo as an alternative.

Phase 2 deliverable:

A speaker-aware transcription system that identifies who spoke and when, without yet claiming reliable separation of simultaneous voices.

#### PHASE 3 — Overlapping Speech and Environmental Sound Classification

Objective:

Expand the platform to understand simultaneous speech and non-speech acoustic events.

Required capabilities:

1. Detect overlapping speech.
2. Attempt to separate simultaneous speakers.
3. Independently transcribe separated speech streams.
4. Recognize environmental sound events.
5. Classify non-speech audio.
6. Generate timestamps for every detected event.
7. Merge speech and environmental event information.

Primary technologies:

- SepFormer.
- Asteroid.
- PANNs.
- YAMNet.
- Appropriate pretrained audio event detection models.

Phase 3 deliverable:

A multi-speaker and environmental sound-aware audio processing system.

#### PHASE 4 — Contextual Audio Intelligence and Complete Integration

Objective:

Transform the entire platform into a unified audio intelligence system.

Required capabilities:

1. Integrate all previous AI modules.
2. Construct a chronological event timeline.
3. Correlate speaker activity and environmental events.
4. Generate contextual audio summaries.
5. Provide audio question-answering functionality.
6. Support advanced audio search.
7. Provide speaker and event analytics.
8. Generate structured reports.
9. Optimize inference performance.
10. Complete end-to-end testing and deployment preparation.

Optional technologies:

- Locally hosted LLMs.
- Ollama.
- Advanced event fusion and temporal reasoning.

Phase 4 deliverable:

A complete local AI-powered audio intelligence platform.

---
