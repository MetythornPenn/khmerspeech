import csv
from pathlib import Path

import regex as re


def _load_spellings():
  """Load spelling/acronym → Khmer-reading pairs from dict/spellings.tsv."""
  mapping = {}
  path = Path(__file__).with_name("dict") / "spellings.tsv"
  with open(path, encoding="utf-8") as infile:
    for row in csv.reader(infile, delimiter="\t"):
      if not row or row[0].startswith("#"):
        continue
      key, value = row[0], row[1]
      mapping[key.lower()] = value
  return mapping


spellings_dict = _load_spellings()

# Match a whole English word/acronym (not glued to other ASCII letters, so
# "POS" matches in "ប្រើ POS" or "(POS)" but not inside "POSITION"). Longest
# keys first so multi-token entries win over their prefixes.
if spellings_dict:
  _alternation = "|".join(
    re.escape(k) for k in sorted(spellings_dict, key=len, reverse=True)
  )
  RE_NAMES = re.compile(
    rf"(?<![A-Za-z])(?:{_alternation})(?![A-Za-z])", re.IGNORECASE
  )
else:
  RE_NAMES = None


def _replace(match):
  return spellings_dict[match.group(0).lower()]


def processor(text: str) -> str:
  """Replace known names/acronyms with their Khmer reading (case-insensitive)."""
  if RE_NAMES is None:
    return text
  return RE_NAMES.sub(_replace, text)


# ASCII-only acronym subset (ACLEDA, POS, KHQR, OTP, IOS, …): entries whose key
# contains a latin letter. Used by GTN so its acronym reading stays, without the
# Khmer spelling-normalization entries (ម្តង → ម្ដង, ៘ → ល៉ៈ, …) that the
# token-based GTN engine handles differently.
_RE_ASCII = re.compile(r"[A-Za-z]")
_ascii_dict = {k: v for k, v in spellings_dict.items() if _RE_ASCII.search(k)}
if _ascii_dict:
  _ascii_alt = "|".join(re.escape(k) for k in sorted(_ascii_dict, key=len, reverse=True))
  RE_ASCII_NAMES = re.compile(
    rf"(?<![A-Za-z])(?:{_ascii_alt})(?![A-Za-z])", re.IGNORECASE
  )
else:
  RE_ASCII_NAMES = None


def ascii_processor(text: str) -> str:
  """Apply only the ASCII-acronym entries (case-insensitive)."""
  if RE_ASCII_NAMES is None:
    return text
  return RE_ASCII_NAMES.sub(lambda m: _ascii_dict[m.group(0).lower()], text)


__all__ = ["processor", "ascii_processor", "spellings_dict"]
