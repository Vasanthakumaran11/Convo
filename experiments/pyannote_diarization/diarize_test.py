"""Standalone pyannote.audio speaker diarization prototype for Phase 2 validation."""

from __future__ import annotations

import argparse
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

import torch


def main() -> int:
    parser = argparse.ArgumentParser(description="Test pyannote.audio speaker diarization locally.")
    parser.add_argument(
        "audio_path",
        type=Path,
        help="Path to an audio file (WAV, MP3, etc.).",
    )
    parser.add_argument(
        "--model",
        default="pyannote/speaker-diarization-3.1",
        help="Hugging Face pyannote diarization pipeline ID.",
    )
    parser.add_argument("--min-speakers", type=int, default=None, help="Optional minimum speakers.")
    parser.add_argument("--max-speakers", type=int, default=None, help="Optional maximum speakers.")
    args = parser.parse_args()

    if not args.audio_path.is_file():
        print(f"Error: Audio file not found: {args.audio_path}", file=sys.stderr)
        return 1

    hf_token = os.environ.get("HF_TOKEN")
    if not hf_token:
        print(
            "Error: HF_TOKEN environment variable is not set.\n"
            "Set it in PowerShell before running:\n"
            '  $env:HF_TOKEN="hf_your_token_here"',
            file=sys.stderr,
        )
        return 1

    from pyannote.audio import Pipeline

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Loading '{args.model}' on device={device}...")
    t0 = time.perf_counter()

    # Support both pyannote.audio 3.x (use_auth_token) and 4.x (token)
    try:
        pipeline = Pipeline.from_pretrained(args.model, token=hf_token)
    except TypeError:
        pipeline = Pipeline.from_pretrained(args.model, use_auth_token=hf_token)

    pipeline.to(device)
    print(f"Pipeline loaded in {time.perf_counter() - t0:.2f}s.")

    print(f"Running diarization on: {args.audio_path}")
    t1 = time.perf_counter()
    diarize_kwargs = {}
    if args.min_speakers is not None:
        diarize_kwargs["min_speakers"] = args.min_speakers
    if args.max_speakers is not None:
        diarize_kwargs["max_speakers"] = args.max_speakers

    # Pre-load audio into a torch tensor to avoid Windows torchcodec/FFmpeg DLL issues
    import librosa

    waveform_np, sr = librosa.load(str(args.audio_path), sr=16000, mono=True)
    audio_input = {
        "waveform": torch.from_numpy(waveform_np).unsqueeze(0).float(),
        "sample_rate": sr,
    }

    output = pipeline(audio_input, **diarize_kwargs)
    # pyannote 4.x returns DiarizeOutput with .speaker_diarization; 3.x returns Annotation directly
    annotation = getattr(output, "speaker_diarization", output)

    print(f"\nDiarization finished in {time.perf_counter() - t1:.2f}s.\n")
    print("=== Speaker Turns ===")

    totals: dict[str, float] = defaultdict(float)
    for turn, _, speaker in annotation.itertracks(yield_label=True):
        duration = turn.end - turn.start
        totals[speaker] += duration
        print(f"[{turn.start:06.2f}s - {turn.end:06.2f}s] {speaker} ({duration:.2f}s)")

    print("\n=== Speaker Summary ===")
    for speaker, total_sec in sorted(totals.items()):
        print(f"- {speaker}: {total_sec:.2f}s total speaking time")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
