"""Centralized local AI model lifecycle and VRAM management."""

from __future__ import annotations

import gc
import os
import threading
from dataclasses import dataclass
from typing import Any

from app.core.config import Settings, get_settings
from app.core.exceptions import ModelInferenceError
from app.core.logging import get_logger
from app.schemas.common import ModelInfo

logger = get_logger(__name__)


@dataclass
class HardwareInfo:
    """Detected compute device and GPU memory details."""

    device: str
    cuda_available: bool
    gpu_name: str | None
    vram_total_mb: int | None


def detect_hardware(preferred_device: str = "auto") -> HardwareInfo:
    """Detect PyTorch CUDA availability and GPU VRAM."""
    try:
        import torch

        cuda_ok = torch.cuda.is_available()
        gpu_name = torch.cuda.get_device_name(0) if cuda_ok else None
        vram_mb = (
            int(torch.cuda.get_device_properties(0).total_memory / (1024 * 1024))
            if cuda_ok
            else None
        )
    except Exception:
        cuda_ok = False
        gpu_name = None
        vram_mb = None

    if preferred_device == "cuda" and cuda_ok:
        resolved = "cuda"
    elif preferred_device == "cpu":
        resolved = "cpu"
    else:
        resolved = "cuda" if cuda_ok else "cpu"

    return HardwareInfo(
        device=resolved,
        cuda_available=cuda_ok,
        gpu_name=gpu_name,
        vram_total_mb=vram_mb,
    )


class ModelManager:
    """Manages lazy loading, caching, and low-VRAM unloading of local AI models."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._lock = threading.Lock()
        self._whisper_model: Any = None
        self._pyannote_pipeline: Any = None
        self._sepformer_model: Any = None
        self._panns_sed_model: Any = None
        self._configure_hf_environment()

    def _configure_hf_environment(self) -> None:
        cache_dir = self.settings.model_cache_dir.resolve()
        cache_dir.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("HF_HOME", str(cache_dir))
        os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
        if self.settings.hf_hub_offline:
            os.environ["HF_HUB_OFFLINE"] = "1"

    def get_hardware_info(self) -> HardwareInfo:
        return detect_hardware(self.settings.device)

    def _clear_cuda_cache(self) -> None:
        gc.collect()
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
                torch.cuda.ipc_collect()
        except Exception:
            pass

    def unload_whisper(self) -> None:
        """Unload faster-whisper from memory/VRAM."""
        if self._whisper_model is not None:
            logger.info("Unloading Whisper model to free memory.")
            try:
                inner = getattr(self._whisper_model, "model", None)
                if inner is not None and hasattr(inner, "unload_model"):
                    inner.unload_model()
            except Exception as exc:
                logger.warning("CTranslate2 unload_model warning: %s", exc)
            self._whisper_model = None
            self._clear_cuda_cache()

    def unload_pyannote(self) -> None:
        """Unload pyannote diarization pipeline from memory/VRAM."""
        if self._pyannote_pipeline is not None:
            logger.info("Unloading pyannote diarization pipeline to free memory.")
            try:
                import torch

                self._pyannote_pipeline.to(torch.device("cpu"))
            except Exception:
                pass
            self._pyannote_pipeline = None
            self._clear_cuda_cache()

    def unload_sepformer(self) -> None:
        """Unload SpeechBrain SepFormer model from memory/VRAM."""
        if self._sepformer_model is not None:
            logger.info("Unloading SepFormer model to free memory.")
            try:
                self._sepformer_model.to("cpu")
            except Exception:
                pass
            self._sepformer_model = None
            self._clear_cuda_cache()

    def unload_panns(self) -> None:
        """Unload PANNs CNN14 sound event detection model from memory/VRAM."""
        if self._panns_sed_model is not None:
            logger.info("Unloading PANNs CNN14 model to free memory.")
            self._panns_sed_model = None
            self._clear_cuda_cache()

    def get_whisper_model(self) -> Any:
        """Load and return faster-whisper WhisperModel."""
        with self._lock:
            if self._whisper_model is not None:
                return self._whisper_model

            if self.settings.low_vram_mode:
                self.unload_pyannote()
                self.unload_sepformer()
                self.unload_panns()

            hw = self.get_hardware_info()
            compute_type = self.settings.whisper_compute_type
            if compute_type == "auto":
                compute_type = "int8_float16" if hw.device == "cuda" else "int8"

            logger.info(
                "Loading faster-whisper model '%s' on device='%s' (compute_type='%s')",
                self.settings.whisper_model_size,
                hw.device,
                compute_type,
            )
            try:
                from faster_whisper import WhisperModel

                self._whisper_model = WhisperModel(
                    self.settings.whisper_model_size,
                    device=hw.device,
                    compute_type=compute_type,
                    download_root=str(self.settings.model_cache_dir.resolve()),
                    local_files_only=self.settings.hf_hub_offline,
                )
                return self._whisper_model
            except Exception as exc:
                raise ModelInferenceError(
                    f"Failed to load faster-whisper model '{self.settings.whisper_model_size}': {exc}"
                ) from exc

    def get_pyannote_pipeline(self) -> Any:
        """Load and return pyannote.audio speaker diarization pipeline."""
        with self._lock:
            if self._pyannote_pipeline is not None:
                return self._pyannote_pipeline

            if self.settings.low_vram_mode:
                self.unload_whisper()
                self.unload_sepformer()
                self.unload_panns()

            hw = self.get_hardware_info()
            model_id = self.settings.diarization_model_id
            hf_token = os.environ.get("HF_TOKEN") or None

            logger.info("Loading pyannote pipeline '%s' on device='%s'", model_id, hw.device)
            try:
                import torch
                from pyannote.audio import Pipeline

                try:
                    pipeline = Pipeline.from_pretrained(model_id, token=hf_token)
                except TypeError:
                    pipeline = Pipeline.from_pretrained(model_id, use_auth_token=hf_token)

                pipeline.to(torch.device(hw.device))
                self._pyannote_pipeline = pipeline
                return self._pyannote_pipeline
            except Exception as exc:
                raise ModelInferenceError(
                    f"Failed to load pyannote pipeline '{model_id}': {exc}"
                ) from exc

    def get_sepformer_model(self) -> Any:
        """Load and return SpeechBrain SepFormer WSJ02Mix separation model."""
        with self._lock:
            if self._sepformer_model is not None:
                return self._sepformer_model

            if self.settings.low_vram_mode:
                self.unload_whisper()
                self.unload_pyannote()
                self.unload_panns()

            hw = self.get_hardware_info()
            device = "cuda:0" if hw.device == "cuda" else "cpu"
            model_id = self.settings.sepformer_model_id
            savedir = self.settings.model_cache_dir.resolve() / "sepformer-wsj02mix"

            logger.info("Loading SepFormer model '%s' on device='%s'", model_id, device)
            try:
                from speechbrain.inference.separation import SepformerSeparation
                from speechbrain.utils.fetching import LocalStrategy

                self._sepformer_model = SepformerSeparation.from_hparams(
                    source=model_id,
                    savedir=str(savedir),
                    run_opts={"device": device},
                    local_strategy=LocalStrategy.COPY,
                )
                return self._sepformer_model
            except Exception as exc:
                raise ModelInferenceError(
                    f"Failed to load SepFormer model '{model_id}': {exc}"
                ) from exc

    def get_panns_sed_model(self) -> tuple[Any, list[str]]:
        """Load and return (SoundEventModelWrapper, AudioSet labels) for PANNs CNN14."""
        with self._lock:
            if self._panns_sed_model is not None:
                return self._panns_sed_model

            if self.settings.low_vram_mode:
                self.unload_whisper()
                self.unload_pyannote()
                self.unload_sepformer()

            hw = self.get_hardware_info()
            device = "cuda" if hw.device == "cuda" else "cpu"
            cache_root = self.settings.model_cache_dir.resolve() / "panns_data"
            cache_root.mkdir(parents=True, exist_ok=True)
            ckpt_path = cache_root / "Cnn14_DecisionLevelMax.pth"
            labels_path = cache_root / "class_labels_indices.csv"
            self._ensure_panns_assets(ckpt_path, labels_path)

            logger.info("Loading PANNs CNN14 SED on device='%s'", device)
            try:
                import csv
                import sys
                import types
                import torch

                with labels_path.open("r", encoding="utf-8") as handle:
                    rows = list(csv.reader(handle, delimiter=","))
                labels = [row[2] for row in rows[1:] if len(row) >= 3]

                # Prevent panns_inference/__init__.py -> config.py from reading Path.home()
                if "panns_inference.config" not in sys.modules:
                    cfg_stub = types.ModuleType("panns_inference.config")
                    cfg_stub.sample_rate = 32000
                    cfg_stub.labels = labels
                    cfg_stub.classes_num = len(labels)
                    sys.modules["panns_inference.config"] = cfg_stub

                from panns_inference.models import Cnn14_DecisionLevelMax

                net = Cnn14_DecisionLevelMax(
                    sample_rate=32000,
                    window_size=1024,
                    hop_size=320,
                    mel_bins=64,
                    fmin=50,
                    fmax=14000,
                    classes_num=len(labels),
                    interpolate_mode="nearest",
                )
                checkpoint = torch.load(str(ckpt_path), map_location=device, weights_only=False)
                net.load_state_dict(checkpoint["model"])
                net.to(device)
                net.eval()

                class _PannsSedRunner:
                    def __init__(self, model_nn: Any, dev: str) -> None:
                        self.model = model_nn
                        self.device = dev

                    def inference(self, audio_np: Any) -> Any:
                        tensor = torch.as_tensor(audio_np, dtype=torch.float32, device=self.device)
                        with torch.no_grad():
                            out = self.model(input=tensor, mixup_lambda=None)
                        return out["framewise_output"].detach().cpu().numpy()

                self._panns_sed_model = (_PannsSedRunner(net, device), labels)
                return self._panns_sed_model
            except Exception as exc:
                raise ModelInferenceError(
                    f"Failed to load PANNs CNN14 ({labels_path}): {exc}"
                ) from exc

    def _ensure_panns_assets(self, ckpt_path: Any, labels_path: Any) -> None:
        """Download PANNs AudioSet labels and CNN14 checkpoint via Python (Windows-safe)."""
        import requests

        if not labels_path.is_file() or labels_path.stat().st_size == 0:
            if self.settings.hf_hub_offline:
                raise ModelInferenceError(
                    f"PANNs AudioSet labels missing in offline mode: {labels_path}"
                )
            resp = requests.get(
                "http://storage.googleapis.com/us_audioset/youtube_corpus/v1/csv/class_labels_indices.csv",
                timeout=60,
            )
            resp.raise_for_status()
            labels_path.write_bytes(resp.content)

        if not ckpt_path.is_file() or ckpt_path.stat().st_size < 300_000_000:
            if self.settings.hf_hub_offline:
                raise ModelInferenceError(
                    f"PANNs CNN14 checkpoint missing in offline mode: {ckpt_path}"
                )
            with requests.get(
                "https://zenodo.org/record/3987831/files/Cnn14_DecisionLevelMax_mAP%3D0.385.pth?download=1",
                stream=True,
                timeout=300,
            ) as resp:
                resp.raise_for_status()
                tmp = ckpt_path.with_suffix(".tmp")
                with tmp.open("wb") as handle:
                    for chunk in resp.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            handle.write(chunk)
                tmp.replace(ckpt_path)

    def get_models_status(self) -> list[ModelInfo]:
        """Return configuration and load state of Phase 1, 2, and 3 models."""
        hw = self.get_hardware_info()
        return [
            ModelInfo(
                name="Speech Recognition (faster-whisper)",
                model_id=self.settings.whisper_model_size,
                enabled=True,
                loaded=self._whisper_model is not None,
                device=hw.device,
                notes=f"compute_type={self.settings.whisper_compute_type}",
            ),
            ModelInfo(
                name="Speaker Diarization (pyannote.audio)",
                model_id=self.settings.diarization_model_id,
                enabled=self.settings.enable_diarization,
                loaded=self._pyannote_pipeline is not None,
                device=hw.device,
                notes="offline cached" if self.settings.hf_hub_offline else "online/cached",
            ),
            ModelInfo(
                name="Speech Separation (SepFormer WSJ02Mix)",
                model_id=self.settings.sepformer_model_id,
                enabled=self.settings.enable_overlap_separation,
                loaded=self._sepformer_model is not None,
                device=hw.device,
                notes="8kHz separation -> 16kHz STT",
            ),
            ModelInfo(
                name="Environmental Sound (PANNs CNN14)",
                model_id="Cnn14_DecisionLevelMax",
                enabled=self.settings.enable_sound_events,
                loaded=self._panns_sed_model is not None,
                device=hw.device,
                notes="527 AudioSet classes",
            ),
        ]


_model_manager: ModelManager | None = None


def get_model_manager() -> ModelManager:
    """Return singleton ModelManager instance."""
    global _model_manager
    if _model_manager is None:
        _model_manager = ModelManager()
    return _model_manager
