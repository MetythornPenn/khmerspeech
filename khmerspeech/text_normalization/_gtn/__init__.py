"""Token-based Khmer normalization engine used by ``tts_gemini_normalize``.

Adapted into khmerspeech from the khmer-normalizer reference so GTN can match
that spec. The public entry point is :func:`normalize`.
"""

from .normalizer_core import Normalizer, get_normalizer, normalize

__all__ = ["Normalizer", "get_normalizer", "normalize"]
