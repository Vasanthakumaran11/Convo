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
        self._qwen_model: Any = None
        self._qwen_processor: Any = None
        self._configure_hf_environment()

    def _configure_hf_environment(self) -> None:
        cache_dir = self.settings.model_cache_dir.resolve()
        cache_dir.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("HF_HOME", str(cache_dir))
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
        except Exception:
            pass

    def unload_whisper(self) -> None:
        """Unload faster-whisper from memory/VRAM."""
        if self._whisper_model is not None:
            logger.info("Unloading Whisper model to free memory.")
            self._whisper_model = None
            self._clear_cuda_cache()

    def unload_qwen_audio(self) -> None:
        """Unload Qwen2-Audio from memory/VRAM."""
        if self._qwen_model is not None or self._qwen_processor is not None:
            logger.info("Unloading Qwen2-Audio model to free memory.")
            self._qwen_model = None
            self._qwen_processor = None
            self._clear_cuda_cache()

    def get_whisper_model(self) -> Any:
        """Load and return faster-whisper WhisperModel."""
        with self._lock:
            if self._whisper_model is not None:
                return self._whisper_model

            if self.settings.low_vram_mode:
                self.unload_qwen_audio()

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
                )
                return self._whisper_model
            except Exception as exc:
                raise ModelInferenceError(
                    f"Failed to load faster-whisper model '{self.settings.whisper_model_size}': {exc}"
                ) from exc

    def get_qwen_audio_model(self) -> tuple[Any, Any]:
        """Load and return (processor, model) for Qwen2-Audio-7B-Instruct."""
        with self._lock:
            if self._qwen_model is not None and self._qwen_processor is not None:
                return self._qwen_processor, self._qwen_model

            if self.settings.low_vram_mode:
                self.unload_whisper()

            hw = self.get_hardware_info()
            model_id = self.settings.qwen_audio_model_id
            cache_dir = str(self.settings.model_cache_dir.resolve())

            logger.info("Loading Qwen2-Audio model '%s' on device='%s'", model_id, hw.device)
            try:
                import torch
                from transformers import AutoProcessor, Qwen2AudioForConditionalGeneration

                processor = AutoProcessor.from_pretrained(
                    model_id,
                    cache_dir=cache_dir,
                    local_files_only=self.settings.hf_hub_offline,
                )

                load_kwargs: dict[str, Any] = {
                    "cache_dir": cache_dir,
                    "local_files_only": self.settings.hf_hub_offline,
                    "low_cpu_mem_usage": True,
                }

                quant = self.settings.qwen_quantization
                use_4bit = quant == "4bit" or (
                    quant == "auto"
                    and hw.device == "cuda"
                    and (hw.vram_total_mb or 0) <= 12288
                )

                if use_4bit and hw.device == "cuda":
                    try:
                        from transformers import BitsAndBytesConfig

                        load_kwargs["quantization_config"] = BitsAndBytesConfig(
                            load_in_4bit=True,
                            bnb_4bit_compute_dtype=torch.float16,
                            bnb_4bit_use_double_quant=True,
                            bnb_4bit_quant_type="nf4",
                        )
                        load_kwargs["device_map"] = "auto"
                    except Exception as bnb_exc:
                        logger.warning(
                            "4-bit quantization unavailable (%s); falling back to auto device_map.",
                            bnb_exc,
                        )
                        load_kwargs["torch_dtype"] = torch.float16
                        load_kwargs["device_map"] = "auto"
                elif hw.device == "cuda":
                    load_kwargs["torch_dtype"] = torch.float16
                    load_kwargs["device_map"] = "auto"
                else:
                    load_kwargs["torch_dtype"] = torch.float32

                model = Qwen2AudioForConditionalGeneration.from_pretrained(model_id, **load_kwargs)
                model.eval()

                self._qwen_processor = processor
                self._qwen_model = model
                return processor, model
            except Exception as exc:
                raise ModelInferenceError(
                    f"Failed to load Qwen2-Audio model '{model_id}': {exc}"
                ) from exc

    def get_models_status(self) -> list[ModelInfo]:
        """Return configuration and load state of Phase 1 models."""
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
                name="Audio Understanding (Qwen2-Audio)",
                model_id=self.settings.qwen_audio_model_id,
                enabled=self.settings.enable_audio_understanding,
                loaded=self._qwen_model is not None,
                device=hw.device,
                notes=f"quantization={self.settings.qwen_quantization}, low_vram={self.settings.low_vram_mode}",
            ),
        ]


_model_manager: ModelManager | None = None


def get_model_manager() -> ModelManager:
    """Return singleton ModelManager instance."""
    global _model_manager
    if _model_manager is None:
        _model_manager = ModelManager()
    return _model_manager
