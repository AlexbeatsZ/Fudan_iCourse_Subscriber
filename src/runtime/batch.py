"""Bound ASR work before starting prefetch, so results publish in finite batches."""
import os


def select_batch(lectures, limit=None):
    value = os.environ.get("MAX_LECTURES", "0") if limit is None else limit
    try:
        count = int(value)
    except (TypeError, ValueError):
        raise ValueError("MAX_LECTURES must be an integer between 0 and 100") from None
    if not 0 <= count <= 100:
        raise ValueError("MAX_LECTURES must be an integer between 0 and 100")
    return lectures[:count] if count else lectures
