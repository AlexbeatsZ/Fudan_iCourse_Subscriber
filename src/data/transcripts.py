"""Timeline validation shared by desktop archives and cloud processing."""


def official_transcript_usable(segments: list[dict] | None,
                               max_gap_minutes: int = 20,
                               duration_hint_s: float = 0) -> bool:
    """True if the official transcript is complete enough to use.

    Looks for a >``max_gap_minutes`` hole in three places: before the
    first segment (head truncation), between segments, and — when a
    duration hint is known (the last PPT screenshot offset, a lower
    bound on lecture length) — after the last segment (tail
    truncation)."""
    if not segments:
        return False
    max_gap_ms = max_gap_minutes * 60_000
    if segments[0]["start_ms"] > max_gap_ms:
        return False
    prev_end = segments[0]["end_ms"]
    for seg in segments[1:]:
        if seg["start_ms"] - prev_end > max_gap_ms:
            return False
        prev_end = max(prev_end, seg["end_ms"])
    if duration_hint_s and duration_hint_s * 1000 - prev_end > max_gap_ms:
        return False
    return True
