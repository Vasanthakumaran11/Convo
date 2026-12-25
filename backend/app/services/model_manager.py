"""Centralized local AI model lifecycle and VRAM management."""

from __future__ import annotations

import gc
import os
import threading
from dataclasses import dataclass
from pathlib import Path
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
        self._eureka_model: Any = None
        self._eureka_tokenizer: Any = None
        self._eureka_feature_extractor: Any = None
        self._campplus_model: Any = None
        self._vad_model: Any = None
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

    def unload_eureka_audio(self) -> None:
        """Unload Eureka-Audio-Instruct from memory/VRAM."""
        if (
            self._eureka_model is not None
            or self._eureka_tokenizer is not None
            or self._eureka_feature_extractor is not None
        ):
            logger.info("Unloading Eureka-Audio model to free memory.")
            self._eureka_model = None
            self._eureka_tokenizer = None
            self._eureka_feature_extractor = None
            self._clear_cuda_cache()

    def unload_campplus(self) -> None:
        """Unload CAM++ speaker embedding model from memory/VRAM."""
        if self._campplus_model is not None:
            logger.info("Unloading CAM++ model to free memory.")
            self._campplus_model = None
            self._clear_cuda_cache()

    def get_whisper_model(self) -> Any:
        """Load and return faster-whisper WhisperModel."""
        with self._lock:
            if self._whisper_model is not None:
                return self._whisper_model

            if self.settings.low_vram_mode:
                self.unload_eureka_audio()
                self.unload_campplus()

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

    def get_eureka_audio_model(self) -> tuple[Any, Any, Any]:
        """Load and return (tokenizer, feature_extractor, model) for Eureka-Audio-Instruct."""
        with self._lock:
            if (
                self._eureka_model is not None
                and self._eureka_tokenizer is not None
                and self._eureka_feature_extractor is not None
            ):
                return self._eureka_tokenizer, self._eureka_feature_extractor, self._eureka_model

            if self.settings.low_vram_mode:
                self.unload_whisper()
                self.unload_campplus()

            hw = self.get_hardware_info()
            model_id = self.settings.eureka_audio_model_id
            cache_dir = str(self.settings.model_cache_dir.resolve())

            logger.info("Loading Eureka-Audio model '%s' on device='%s'", model_id, hw.device)
            try:
                import torch
                from transformers import (
                    AutoConfig,
                    AutoModelForCausalLM,
                    AutoTokenizer,
                    WhisperFeatureExtractor,
                )

                tokenizer = AutoTokenizer.from_pretrained(
                    model_id,
                    cache_dir=cache_dir,
                    local_files_only=self.settings.hf_hub_offline,
                    trust_remote_code=True,
                )
                feature_extractor = WhisperFeatureExtractor.from_pretrained(
                    model_id,
                    cache_dir=cache_dir,
                    local_files_only=self.settings.hf_hub_offline,
                )

                config = AutoConfig.from_pretrained(
                    model_id,
                    cache_dir=cache_dir,
                    local_files_only=self.settings.hf_hub_offline,
                    trust_remote_code=True,
                )
                # Use eager/sdpa attention when flash_attn is not installed (e.g. Windows)
                has_flash_attn = True
                try:
                    import flash_attn  # noqa: F401
                except ImportError:
                    has_flash_attn = False

                attn_impl = "flash_attention_2" if has_flash_attn else "eager"
                if not has_flash_attn and hasattr(config, "_attn_implementation"):
                    config._attn_implementation = "eager"

                load_kwargs: dict[str, Any] = {
                    "config": config,
                    "attn_implementation": attn_impl,
                    "cache_dir": cache_dir,
                    "local_files_only": self.settings.hf_hub_offline,
                    "trust_remote_code": True,
                    "low_cpu_mem_usage": True,
                }

                if hw.device == "cuda":
                    load_kwargs["torch_dtype"] = (
                        torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
                    )
                else:
                    load_kwargs["torch_dtype"] = torch.float32

                if not has_flash_attn:
                    # modeling_eureka_audio.py hardcodes flash_attention_2 for its internal
                    # Qwen3 backbone and WhisperEncoder; fallback to sdpa when flash_attn is absent.
                    from transformers import WhisperConfig
                    from transformers.modeling_utils import PreTrainedModel

                    if not hasattr(PreTrainedModel, "all_tied_weights_keys"):
                        PreTrainedModel.all_tied_weights_keys = {}

                    orig_from_config = AutoModelForCausalLM.from_config
                    orig_whisper_setattr = WhisperConfig.__setattr__

                    def _patched_from_config(cfg, *args, **kwargs):
                        if kwargs.get("attn_implementation") == "flash_attention_2":
                            kwargs["attn_implementation"] = "sdpa"
                        return orig_from_config(cfg, *args, **kwargs)

                    def _patched_whisper_setattr(self_cfg, name, value):
                        if name == "_attn_implementation" and value == "flash_attention_2":
                            value = "sdpa"
                        orig_whisper_setattr(self_cfg, name, value)

                    AutoModelForCausalLM.from_config = _patched_from_config
                    WhisperConfig.__setattr__ = _patched_whisper_setattr
                    try:
                        model = AutoModelForCausalLM.from_pretrained(model_id, **load_kwargs)
                    finally:
                        AutoModelForCausalLM.from_config = orig_from_config
                        WhisperConfig.__setattr__ = orig_whisper_setattr
                else:
                    model = AutoModelForCausalLM.from_pretrained(model_id, **load_kwargs)

                if hw.device == "cuda":
                    model = model.to("cuda")
                model.eval()

                self._eureka_tokenizer = tokenizer
                self._eureka_feature_extractor = feature_extractor
                self._eureka_model = model
                return tokenizer, feature_extractor, model
            except Exception as exc:
                raise ModelInferenceError(
                    f"Failed to load Eureka-Audio model '{model_id}': {exc}"
                ) from exc

    def get_vad_model(self) -> Any:
        """Load and return cached Silero VAD model."""
        with self._lock:
            if self._vad_model is not None:
                return self._vad_model
            try:
                from silero_vad import load_silero_vad

                self._vad_model = load_silero_vad()
                return self._vad_model
            except Exception as exc:
                raise ModelInferenceError(f"Failed to load Silero VAD model: {exc}") from exc

    def get_campplus_model(self) -> Any:
        """Load and return CAM++ speaker embedding model."""
        with self._lock:
            if self._campplus_model is not None:
                return self._campplus_model

            if self.settings.low_vram_mode:
                self.unload_whisper()
                self.unload_eureka_audio()

            hw = self.get_hardware_info()
            model_id = self.settings.diarization_model_id
            ms_cache = self.settings.model_cache_dir.resolve() / "modelscope"
            ms_cache.mkdir(parents=True, exist_ok=True)

            # Check standard ModelScope local snapshot path first
            ms_folder = model_id.replace("/", "--")
            local_dir = ms_cache / "models" / ms_folder / "snapshots" / "master"
            ckpt_path = local_dir / "campplus_cn_common.bin"

            try:
                import torch

                from app.services.campplus_arch import CAMPPlus

                if not ckpt_path.is_file():
                    if self.settings.hf_hub_offline:
                        raise FileNotFoundError(
                            f"CAM++ checkpoint not found locally at {ckpt_path} while HF_HUB_OFFLINE=true."
                        )
                    from modelscope import snapshot_download

                    downloaded_dir = Path(snapshot_download(model_id, cache_dir=str(ms_cache)))
                    ckpt_path = downloaded_dir / "campplus_cn_common.bin"

                model = CAMPPlus(
                    feat_dim=80,
                    embedding_size=192,
                    growth_rate=32,
                    bn_size=4,
                    init_channels=128,
                    config_str="batchnorm-relu",
                    memory_efficient=True,
                )
                state = torch.load(str(ckpt_path), map_location="cpu", weights_only=True)
                model.load_state_dict(state, strict=True)
                model.to(torch.device(hw.device))
                model.eval()
                self._campplus_model = model
                logger.info("Loaded CAM++ model '%s' on device='%s'.", model_id, hw.device)
                return self._campplus_model
            except Exception as exc:
                raise ModelInferenceError(
                    f"Failed to load CAM++ model '{model_id}': {exc}"
                ) from exc

    def get_models_status(self) -> list[ModelInfo]:
        """Return configuration and load state of Phase 1 & Phase 2 models."""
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
                name="Speaker Diarization (CAM++ / 3D-Speaker)",
                model_id=self.settings.diarization_model_id,
                enabled=self.settings.enable_diarization,
                loaded=self._campplus_model is not None,
                device=hw.device,
                notes=f"7.18M params · threshold={self.settings.diarization_cluster_threshold}",
            ),
            ModelInfo(
                name="Audio Understanding (Eureka-Audio-Instruct)",
                model_id=self.settings.eureka_audio_model_id,
                enabled=self.settings.enable_audio_understanding,
                loaded=self._eureka_model is not None,
                device=hw.device,
                notes=f"1.7B ALM · low_vram={self.settings.low_vram_mode}",
            ),
        ]


_model_manager: ModelManager | None = None


def get_model_manager() -> ModelManager:
    """Return singleton ModelManager instance."""
    global _model_manager
    if _model_manager is None:
        _model_manager = ModelManager()
    return _model_manager
