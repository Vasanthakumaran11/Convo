"""Report serialization, unified timeline construction, and export formatting."""

from __future__ import annotations

import json

from app.db.models import AnalysisReport, AudioFile, ProcessingJob
from app.schemas.report import (
    AnalysisReportResponse,
    AudioEventResponse,
    OverlapRegionResponse,
    SeparatedTranscriptResponse,
    SpeakerSummaryResponse,
    SpeakerTurnResponse,
    TimelineEntry,
    TranscriptSegmentResponse,
)


def _format_srt_timestamp(seconds: float) -> str:
    millis = int(round(max(0.0, seconds) * 1000))
    hours, rem = divmod(millis, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def _format_mmss(seconds: float) -> str:
    total = int(max(0.0, seconds))
    mins, secs = divmod(total, 60)
    return f"{mins:02d}:{secs:02d}"


class ReportService:
    """Builds AnalysisReportResponse and exports reports in multiple formats."""

    def build_report_response(
        self, job: ProcessingJob, audio: AudioFile, report: AnalysisReport
    ) -> AnalysisReportResponse:
        verified = report.verified_detections_json or {}
        stats_by_label = {
            item["speaker_label"]: item for item in verified.get("speaker_stats", [])
        }
        speaker_by_label = {spk.speaker_label: spk for spk in audio.speakers}

        speakers = sorted(
            [
                SpeakerSummaryResponse(
                    id=spk.id,
                    speaker_label=spk.speaker_label,
                    display_name=spk.display_name,
                    total_duration_seconds=float(
                        stats_by_label.get(spk.speaker_label, {}).get("total_duration_seconds", 0.0)
                    ),
                    segment_count=int(
                        stats_by_label.get(spk.speaker_label, {}).get("segment_count", 0)
                    ),
                    percentage=float(
                        stats_by_label.get(spk.speaker_label, {}).get("percentage", 0.0)
                    ),
                )
                for spk in audio.speakers
            ],
            key=lambda s: (-s.percentage, -s.total_duration_seconds, s.speaker_label),
        )

        speaker_turns = [
            SpeakerTurnResponse(
                speaker_label=turn["speaker_label"],
                display_name=(
                    speaker_by_label[turn["speaker_label"]].display_name
                    if turn["speaker_label"] in speaker_by_label
                    else None
                ),
                start_time=float(turn["start_time"]),
                end_time=float(turn["end_time"]),
            )
            for turn in verified.get("speaker_turns", [])
        ]

        segments = [
            TranscriptSegmentResponse(
                id=seg.id,
                segment_index=seg.segment_index,
                start_time=seg.start_time,
                end_time=seg.end_time,
                text=seg.text,
                language=seg.language,
                confidence=seg.confidence,
                speaker_id=seg.speaker_id,
                speaker_label=(
                    (seg.speaker.display_name or seg.speaker.speaker_label)
                    if seg.speaker
                    else None
                ),
                is_overlapping=seg.is_overlapping,
            )
            for seg in job.segments
        ]

        overlap_regions = [
            OverlapRegionResponse(
                start_time=float(reg["start_time"]),
                end_time=float(reg["end_time"]),
                duration=float(reg["duration"]),
                speaker_labels=list(reg.get("speaker_labels", [])),
                status=reg.get("status", "eligible"),
                reason=reg.get("reason", ""),
            )
            for reg in verified.get("overlap_regions", [])
        ]

        separated_segments = []
        for sseg in verified.get("separated_segments", []):
            raw_spk = sseg.get("matched_speaker_label")
            resolved_spk = (
                (speaker_by_label[raw_spk].display_name or speaker_by_label[raw_spk].speaker_label)
                if raw_spk and raw_spk in speaker_by_label
                else raw_spk
            )
            separated_segments.append(
                SeparatedTranscriptResponse(
                    overlap_index=int(sseg["overlap_index"]),
                    stream_name=sseg["stream_name"],
                    start_time=float(sseg["start_time"]),
                    end_time=float(sseg["end_time"]),
                    text=sseg["text"],
                    language=sseg.get("language"),
                    confidence=sseg.get("confidence"),
                    matched_speaker_label=resolved_spk,
                    match_status=sseg.get("match_status", "uncertain"),
                    match_confidence=sseg.get("match_confidence"),
                    source_type=sseg.get("source_type", "sepformer_wsj02mix"),
                )
            )

        events = [
            AudioEventResponse(
                id=ev.id,
                category=ev.category,
                label=ev.label,
                start_time=ev.start_time,
                end_time=ev.end_time,
                confidence=ev.confidence,
                source_type=ev.source_type,
                description=ev.description,
            )
            for ev in job.events
        ]

        timeline: list[TimelineEntry] = []
        for seg in segments:
            timeline.append(
                TimelineEntry(
                    id=seg.id,
                    entry_type="speech",
                    start_time=seg.start_time,
                    end_time=seg.end_time,
                    label=seg.speaker_label or "Speech",
                    content=seg.text,
                    confidence=seg.confidence,
                    source_type="verified_detection",
                    is_overlapping=seg.is_overlapping,
                )
            )
        for idx, sseg in enumerate(separated_segments):
            spk_disp = (
                sseg.matched_speaker_label
                if sseg.match_status == "matched" and sseg.matched_speaker_label
                else f"Uncertain ({sseg.stream_name})"
            )
            timeline.append(
                TimelineEntry(
                    id=f"sep-{sseg.overlap_index}-{idx}",
                    entry_type="separated_speech",
                    start_time=sseg.start_time,
                    end_time=sseg.end_time,
                    label=f"{spk_disp} · Separated",
                    content=sseg.text,
                    confidence=sseg.match_confidence or sseg.confidence,
                    source_type=sseg.source_type,
                    is_overlapping=True,
                )
            )
        for idx, reg in enumerate(overlap_regions):
            if reg.status != "eligible":
                timeline.append(
                    TimelineEntry(
                        id=f"ov-{idx}",
                        entry_type="overlap_indicator",
                        start_time=reg.start_time,
                        end_time=reg.end_time,
                        label=(
                            "Overlap (3+ Speakers · Unsupported)"
                            if reg.status == "unsupported"
                            else "Brief Overlap (<0.4s)"
                        ),
                        content=f"{', '.join(reg.speaker_labels)} — {reg.reason}",
                        confidence=None,
                        source_type="pyannote_overlap",
                        is_overlapping=True,
                    )
                )
        for ev in events:
            timeline.append(
                TimelineEntry(
                    id=ev.id,
                    entry_type="audio_event",
                    start_time=ev.start_time,
                    end_time=ev.end_time,
                    label=ev.label,
                    content=ev.description or ev.category,
                    confidence=ev.confidence,
                    source_type=ev.source_type,
                    is_overlapping=True,
                )
            )
        timeline.sort(key=lambda item: (item.start_time, item.end_time))

        return AnalysisReportResponse(
            id=report.id,
            job_id=job.id,
            audio_file_id=audio.id,
            original_filename=audio.original_filename,
            duration_seconds=audio.duration_seconds,
            detected_language=report.detected_language,
            language_probability=report.language_probability,
            full_transcript=report.full_transcript,
            audio_description=report.audio_description,
            summary=report.summary,
            acoustic_environment=report.acoustic_environment,
            verified_detections=verified,
            inferred_interpretations=report.inferred_interpretations_json,
            processing_metrics=report.processing_metrics_json,
            speakers=speakers,
            speaker_turns=speaker_turns,
            segments=segments,
            overlap_regions=overlap_regions,
            separated_segments=separated_segments,
            events=events,
            timeline=timeline,
            created_at=report.created_at,
        )

    def export_report(self, report_resp: AnalysisReportResponse, fmt: str) -> tuple[str, str, str]:
        """Return (content, media_type, filename) for json|txt|srt|md."""
        base_name = report_resp.original_filename.rsplit(".", 1)[0]
        fmt_lower = fmt.lower()

        if fmt_lower == "json":
            return (
                json.dumps(report_resp.model_dump(mode="json"), indent=2),
                "application/json",
                f"{base_name}_report.json",
            )

        if fmt_lower == "srt":
            lines = []
            for idx, seg in enumerate(report_resp.segments, start=1):
                lines.append(str(idx))
                lines.append(
                    f"{_format_srt_timestamp(seg.start_time)} --> {_format_srt_timestamp(seg.end_time)}"
                )
                prefix = f"[{seg.speaker_label}] " if seg.speaker_label else ""
                lines.append(f"{prefix}{seg.text}")
                lines.append("")
            return "\n".join(lines), "text/plain; charset=utf-8", f"{base_name}.srt"

        if fmt_lower == "txt":
            lines = [
                f"Convo Audio Intelligence Report: {report_resp.original_filename}",
                f"Language: {report_resp.detected_language or 'unknown'}",
                f"Speakers Detected: {len(report_resp.speakers)}",
                "",
                "=== SUMMARY ===",
                report_resp.summary,
                "",
                "=== VERIFIED TRANSCRIPT ===",
            ]
            for seg in report_resp.segments:
                spk = f" | {seg.speaker_label}" if seg.speaker_label else ""
                lines.append(
                    f"[{_format_mmss(seg.start_time)} - {_format_mmss(seg.end_time)}{spk}] {seg.text}"
                )
            lines.extend(
                [
                    "",
                    "=== AUDIO UNDERSTANDING (MODEL INTERPRETATION) ===",
                    report_resp.audio_description,
                ]
            )
            return "\n".join(lines), "text/plain; charset=utf-8", f"{base_name}_report.txt"

        # Default: Markdown
        lines = [
            f"# Audio Intelligence Report — {report_resp.original_filename}",
            "",
            f"- **Detected Language:** `{report_resp.detected_language or 'unknown'}`",
            f"- **Duration:** {report_resp.duration_seconds or 0:.1f}s",
            f"- **Speakers Detected:** {len(report_resp.speakers)}",
            "",
            "## Summary",
            report_resp.summary,
            "",
            "## Verified Speech Transcript",
        ]
        for seg in report_resp.segments:
            spk = f" ({seg.speaker_label})" if seg.speaker_label else ""
            lines.append(
                f"- **{_format_mmss(seg.start_time)}–{_format_mmss(seg.end_time)}{spk}**: {seg.text}"
            )
        lines.extend(
            [
                "",
                "## Audio Content Understanding (Inferred)",
                report_resp.audio_description,
            ]
        )
        return "\n".join(lines), "text/markdown; charset=utf-8", f"{base_name}_report.md"
