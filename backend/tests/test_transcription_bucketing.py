"""Unit tests for 5-second interval Whisper transcript bucketing."""

from dataclasses import dataclass

from app.services.transcription import bucket_segments_by_interval


@dataclass
class _MockWord:
    start: float
    end: float
    word: str
    probability: float


@dataclass
class _MockSegment:
    start: float
    end: float
    text: str
    words: list[_MockWord] | None = None
    avg_logprob: float | None = None


def test_bucket_segments_groups_words_every_5_seconds():
    raw = [
        _MockSegment(
            start=0.2,
            end=11.5,
            text="Good morning everyone, let's check our deadline.",
            words=[
                _MockWord(0.2, 0.8, " Good", 0.90),
                _MockWord(0.9, 1.5, " morning", 0.94),
                _MockWord(4.8, 5.4, " everyone,", 0.88),  # midpoint 5.1 -> bucket [5, 10]
                _MockWord(5.6, 6.2, " let's", 0.92),
                _MockWord(10.1, 10.9, " check.", 0.86),     # midpoint 10.5 -> bucket [10, 12]
            ],
        )
    ]

    result = bucket_segments_by_interval(
        raw_segments=raw,
        total_duration=12.0,
        detected_lang="en",
        interval_seconds=5.0,
    )

    assert len(result) == 3
    assert (result[0].start_time, result[0].end_time, result[0].text) == (0.0, 5.0, "Good morning")
    assert result[0].confidence == 0.92
    assert (result[1].start_time, result[1].end_time, result[1].text) == (5.0, 10.0, "everyone, let's")
    assert (result[2].start_time, result[2].end_time, result[2].text) == (10.0, 12.0, "check.")
