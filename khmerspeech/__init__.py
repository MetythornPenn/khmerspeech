import regex as re

from . import inverse_text_normalization, text_normalization
from .inverse_text_normalization import inverse_normalize
from .text_normalization import _gtn as _gtn_engine
from .text_normalization.khmer_dict_verbalize import (
  RE_KHMER_ACRONYM as _RE_KHMER_ACRONYM,
  _spell_khmer_acronym as _spell_khmer_acronym,
)
from .text_normalization import (
  ascii_lines,
  cardinals,
  currency,
  datetime,
  decimals,
  dictionary,
  hashtags,
  license_plate,
  normalize,
  ordinals,
  parenthesis,
  phone_numbers,
  punctuations,
  quotings,
  repeater,
  spellings,
  urls,
)
from .text_normalization.dictionary import dict_verbalize

_RE_SPACES = re.compile(r"\s+")
# GTN: a hyphen directly between two Khmer letters (not digits) becomes a space,
# so "លោក-អ្នក" -> "លោក អ្នក". Khmer digits are excluded so the engine still
# reads "១-ដំណាក់" -> "មួយ▁ដំណាក់" and "កូវីដ-១៩" -> "កូវីដ▁ដប់ប្រាំបួន".
_RE_KHMER_HYPHEN = re.compile(r"(?<=[ក-៝])-(?=[ក-៝])")
# GTN: a slash directly between two Khmer letters becomes a space, so
# "អគ្គិសនីកម្ពុជា/រដ្ឋាករទឹក" -> "អគ្គិសនីកម្ពុជា រដ្ឋាករទឹក". Slashes with a
# non-Khmer neighbour (URLs, dates like 2024/01, codes) are left for the engine.
_RE_KHMER_SLASH = re.compile(r"(?<=[ក-៝])/(?=[ក-៝])")


def _verbalize(text: str) -> str:
  """Shared verbalization steps for both TTS and ASR normalization."""
  text = phone_numbers.processor(text, chunk_size=3)
  text = datetime.date_processor(text)
  text = datetime.time_processor(text)
  text = urls.processor(text)
  text = repeater.processor(text)
  text = currency.processor(text)
  text = cardinals.processor(text)
  text = decimals.processor(text)
  text = ordinals.processor(text)
  text = punctuations.processor(text)
  return text


def tts_normalize(text: str) -> str:
  """Normalize written text into a verbalized form for TTS training."""
  text = normalize.processor(text)
  text = dict_verbalize(text)
  text = _verbalize(text)
  text = text.replace("…", " ").replace("•", " ")
  return _RE_SPACES.sub(" ", text).strip()


def tts_gemini_normalize(text: str) -> str:
  """Normalize written text for TTS using the token-based GTN engine.

  Numbers, money, dates, times, ranges, ordinals, fractions, phone numbers,
  URLs/emails, roman numerals, codes, etc. follow the khmer-normalizer spec
  (see :mod:`khmerspeech.text_normalization._gtn`), with ``▁`` joining the
  words of a single token.

  The earlier GTN-only features are kept as layers around that engine:

  * ``spellings.processor`` first applies the acronym/spelling dictionary
    (ACLEDA → អេស៊ីលីដា, POS, KHQR, OTP, IOS, …);
  * leftover dotted Khmer acronyms are spelled out (``ប.ស.ស`` → ``ប ស ស``);
  * ``>`` is left as-is (the engine does not verbalize it).
  """
  text = spellings.ascii_processor(text)
  text = _RE_KHMER_HYPHEN.sub(" ", text)
  text = _RE_KHMER_SLASH.sub(" ", text)
  text = _gtn_engine.normalize(text, separator="▁")
  text = _RE_KHMER_ACRONYM.sub(_spell_khmer_acronym, text)
  return text


def asr_normalize(text: str) -> str:
  """Normalize written text into a verbalized form for ASR training."""
  text = normalize.processor(text)
  text = _verbalize(text)
  text = dict_verbalize(text)
  return _RE_SPACES.sub(" ", text).strip()


# Backward-compatible alias for the pre-0.3 name.
TN = tts_normalize
ITN = inverse_normalize
GTN = tts_gemini_normalize


__all__ = [
  "ascii_lines",
  "cardinals",
  "currency",
  "datetime",
  "decimals",
  "dictionary",
  "dict_verbalize",
  "hashtags",
  "inverse_normalize",
  "inverse_text_normalization",
  "license_plate",
  "normalize",
  "ordinals",
  "parenthesis",
  "phone_numbers",
  "punctuations",
  "quotings",
  "repeater",
  "text_normalization",
  "urls",
  "tts_normalize",
  "asr_normalize",
  "TN",
  "ITN",
  "GTN",
]
