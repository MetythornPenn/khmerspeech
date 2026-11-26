"""Read Khmer and Arabic numerals as spoken Khmer."""

import re

from .word_tables import *

# ========================================================= 2. NUMBER READING
KHMER_DIGITS = str.maketrans("០១២៣៤៥៦៧៨៩", "0123456789")
RE_RUN = re.compile(r"[0-9]+")


def is_digits(s: str) -> bool:
  return bool(s) and RE_RUN.fullmatch(s) is not None


def number_to_words(n) -> str:
  """12345 -> មួយម៉ឺន▁ពីរពាន់▁បីរយ▁សែសិបប្រាំ

  Take the biggest magnitude that fits (ម៉ឺន for 5 digits), read the part in
  front of it glued to the magnitude (មួយម៉ឺន), then the rest after a SEP.
  """
  n = int(n)
  if n == 0:
    return ZERO
  if n < 10:
    return DIGITS[n]
  if n < 100:
    tens, ones = divmod(n, 10)
    return TENS[tens] + (DIGITS[ones] if ones else "")
  e = max(m for m in MAGNITUDES if m <= len(str(n)) - 1)
  head, tail = divmod(n, 10**e)
  out = number_to_words(head) + MAGNITUDES[e]
  return out + (SEP + number_to_words(tail) if tail else "")


def read_plain(s: str):
  """A number as written, no leading zeros, up to MAX_DIGITS. None if not."""
  if not is_digits(s):
    return None
  if s == "0":
    return ZERO
  if s[0] == "0" or len(s) > MAX_DIGITS:
    return None
  return number_to_words(s)


def read_digits(s: str) -> str:
  """007 -> សូន្យ▁សូន្យ▁ប្រាំពីរ"""
  return SEP.join(ZERO if d == "0" else DIGITS[int(d)] for d in s)


def read_zero_padded(s: str):
  """Leading zeros one by one, the rest as a number: 05 -> សូន្យ▁ប្រាំ"""
  rest = s.lstrip("0")
  zeros = [ZERO] * (len(s) - len(rest))
  if not rest:
    return SEP.join(zeros)
  r = read_plain(rest)
  return None if r is None else SEP.join(zeros + [r])


def read_any(s: str):
  """Any digit string (fractional parts, serial groups)."""
  r = read_zero_padded(s)
  if r is None and len(s) > MAX_DIGITS:
    r = read_digits(s)
  return r


def read_cents(s: str):
  """.5 -> 50 cents, .05 -> 5 cents"""
  if len(s) == 2 and s != "00":
    return number_to_words(int(s))
  if len(s) == 1 and s != "0":
    return number_to_words(int(s) * 10)
  return None


def run_end(s: str, i: int) -> int:
  m = RE_RUN.match(s, i)
  return m.end() if m else i


# integer readings: "plain" 1234, "comma" 1,000, "space" 1 000, "dot" 1.000,
# "digits" 007 / very long numbers, "padded2" 05
WITH_GROUPING = ("plain", "comma", "space")


def integers_at(s: str, i: int, kinds):
  """Yield (end, words, is_dot_grouped) for every integer reading at i."""
  j = run_end(s, i)
  if j == i:
    return
  run = s[i:j]
  if "plain" in kinds:
    w = read_plain(run)
    if w:
      yield j, w, False
  if "digits" in kinds and (
    (run[0] == "0" and len(run) >= 3) or (run[0] != "0" and len(run) > MAX_DIGITS)
  ):
    yield j, read_digits(run), False
  if "padded2" in kinds and len(run) == 2 and run[0] == "0":
    yield j, (ZERO + SEP + ZERO if run == "00" else DIGITS[int(run[1])]), False
  if len(run) <= 3:
    for kind, sep in (("comma", ","), ("space", " "), ("dot", ".")):
      if kind not in kinds:
        continue
      k, digits = j, run
      while s[k : k + 1] == sep and run_end(s, k + 1) == k + 4:
        digits += s[k + 1 : k + 4]
        k += 4
        w = read_plain(digits)
        if w:
          yield k, w, kind == "dot"


def decimals_at(s: str, i: int):
  """Yield (end, words) for 12.5 -> ដប់ពីរ▁ចុច▁ប្រាំ (a comma decimal 1,5 can't
  have comma grouping, a dot decimal can't have dot grouping)."""
  for point, kinds in ((".", WITH_GROUPING), (",", ("plain", "space", "dot"))):
    for j, w, _ in integers_at(s, i, kinds):
      if s[j : j + 1] == point:
        k = run_end(s, j + 1)
        frac = read_any(s[j + 1 : k]) if k > j + 1 else None
        if frac:
          yield k, w + SEP + POINT_WORDS[point] + SEP + frac


def opt_space(s: str, i: int):
  """positions after an optional single space/tab"""
  return [i, i + 1] if s[i : i + 1] in (" ", "\t") else [i]


def minus_at(s: str, i: int):
  """(start of the number, spoken prefix)"""
  if s.startswith(MINUS, i):
    return [(i, None), (i + 1, NEGATIVE + SEP)]
  return [(i, None)]


MINUS = "−"  # a "-" that is a minus sign is turned into this in preprocess
