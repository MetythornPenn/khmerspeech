"""Recognize web addresses, codes, fractions, license plates, and Roman numerals."""

import re

from .word_tables import *
from .number_reading import *


def _case_variants(table):
  out = {}
  for k, v in table.items():
    for variant in (k, k.lower(), k.upper(), k.capitalize()):
      out.setdefault(variant, v)
  return out


TLD_VARIANTS = _case_variants(TLDS)
DOMAIN_WORD_VARIANTS = _case_variants(DOMAIN_WORDS)
RE_LABEL = re.compile(r"[A-Za-z0-9-]+")
RE_USER = re.compile(r"[A-Za-z0-9+_\-]+(?:\.[A-Za-z0-9+_\-]+)*(?=@)")


def _spell_web(text):
  """digits and + spelled inside web addresses"""
  out = ""
  for c in text:
    if c.isdigit():
      out += SEP + (ZERO if c == "0" else DIGITS[int(c)]) + SEP
    elif c == "+":
      out += SEP + PLUS + SEP
    elif c == ".":
      out += SEP + DOT + SEP
    else:
      out += c
  return out


def _domains_at(s, i):
  """yield (end, spoken, cost): labels joined by dots ending in a TLD"""
  labels, cost, k = [], 0, i
  while True:
    m = RE_LABEL.match(s, k)
    if not m:
      return
    run = m.group()
    if labels:  # the last label is a TLD (possibly a prefix of the run)
      for L in range(1, len(run) + 1):
        if run[:L] in TLD_VARIANTS:
          yield k + L, SEP.join(labels + [DOT, TLD_VARIANTS[run[:L]]]), cost
    if run in DOMAIN_WORD_VARIANTS:
      word = DOMAIN_WORD_VARIANTS[run]
    else:
      word, cost = _spell_web(run), cost + 0.01
    labels = labels + ([DOT] if labels else []) + [word]
    k = m.end()
    if s[k : k + 1] != ".":
      return
    k += 1


def cls_electronic(s, i):
  """example@gmail.com, https://www.acleda.com.kh/, google.com"""
  # url
  st = i
  for scheme in ("http://", "https://"):
    for v in (scheme, scheme.upper(), scheme.capitalize()):
      if s.startswith(v, i):
        st = i + len(v)
  for start in {i, st}:
    for j, dom, cost in _domains_at(s, start):
      yield j, dom, cost
      if s[j : j + 1] == "/":
        yield j + 1, dom, cost
  # e-mail
  m = RE_USER.match(s, i)
  if m:
    user = _spell_web(m.group())
    for j, dom, cost in _domains_at(s, m.end() + 1):
      yield j, user + SEP + AT + SEP + dom, cost


def spell_letters(text):
  return SEP.join(LATIN_LETTERS[c] for c in text)


def cls_license_plate(s, i):
  """1A 1234, 2AB-4444 -> ពីរ▁អេ▁ប៊ី▁ការ៉េ▁បួន"""
  m = re.compile(r"([0-9]{1,2})([A-Z]{1,2})[- ]([0-9]{4})").match(s, i)
  if not m:
    return
  province, letters, number = m.groups()
  head = read_zero_padded(province) + SEP + spell_letters(letters) + SEP
  pairs = read_zero_padded(number[:2]) + SEP + read_zero_padded(number[2:])
  yield m.end(), head + pairs, 0.01
  if len(set(number)) == 1:  # 4444 -> ការ៉េ▁បួន
    yield m.end(), head + SQUARE + SEP + read_plain(number[0]), 0


def cls_code(s, i):
  """U19, U-23, MH370, G20, 5G (spelled letters + a number)"""
  m = re.compile(r"([A-Z]{1,3})-?([0-9]{1,4})").match(s, i)
  if m and run_end(s, m.start(2)) == m.end():
    w = read_any(m.group(2))
    if w:
      yield m.end(), spell_letters(m.group(1)) + SEP + w, 0
  m = re.compile(r"([0-9]{1,4})([A-Z]{1,2})").match(s, i)
  if m:
    w = read_any(m.group(1))
    if w:
      yield m.end(), w + SEP + spell_letters(m.group(2)), 0


def cls_fraction(s, i):
  """1/2, ¾, 1½ -> មួយ▁និង▁មួយ▁ភាគ▁ពីរ"""
  for st, neg in minus_at(s, i):
    neg = neg or ""

    def frac(n, d):
      return number_to_words(n) + SEP + OVER + SEP + number_to_words(d)

    j = run_end(s, st)
    whole = read_plain(s[st:j]) if j > st else None
    if whole and s[j : j + 1] == "/":
      k = run_end(s, j + 1)
      den = s[j + 1 : k]
      if read_plain(den) and den != "0":
        # "24/7" is the around-the-clock idiom ("24 hours, 7 days"), not a
        # fraction. Read the numerator as hours and the denominator as days.
        if not neg and s[st:j] == "24" and den == "7":
          yield k, number_to_words(24) + SEP + HOUR + SEP + number_to_words(7) + SEP + "ថ្ងៃ", 0
        else:
          yield k, neg + whole + SEP + OVER + SEP + read_plain(den), 0
    if s[st : st + 1] in FRACTIONS:
      yield st + 1, neg + frac(*FRACTIONS[s[st]]), 0
    if whole:
      for k in opt_space(s, j):
        if s[k : k + 1] in FRACTIONS:
          yield k + 1, neg + whole + SEP + AND + SEP + frac(*FRACTIONS[s[k]]), 0


def to_roman(n: int) -> str:
  out = ""
  for value, numeral in (
    (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
    (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
  ):
    while n >= value:
      out += numeral
      n -= value
  return out


ROMAN = {to_roman(n): n for n in range(1, 4000)}


def cls_roman(s, i):
  """ជំពូក II -> ជំពូក▁ពីរ (only after ROMAN_PREFIXES)"""
  for p in ROMAN_PREFIXES:
    if s.startswith(p, i):
      for k in opt_space(s, i + len(p)):
        m = re.compile(r"[IVXLCDM]+").match(s, k)
        if m:
          for L in range(1, len(m.group()) + 1):
            if m.group()[:L] in ROMAN:
              yield k + L, p + SEP + number_to_words(ROMAN[m.group()[:L]]), 0


RE_ROMAN_MARKER = re.compile(r"[IVXLCDM]+")


def cls_roman_marker(s, i):
  """line-start list marker "I. ...", "II ..." -> ចំណុចទី▁មួយ / ចំណុចទី▁ពីរ"""
  if i != 0:
    return
  m = RE_ROMAN_MARKER.match(s, i)
  if not m or m.group() not in ROMAN:
    return
  end = m.end()
  if s.startswith(".", end):  # the trailing dot is part of the marker
    end += 1
  # only treat it as a marker when Khmer text follows: "I. បង្ខាំង", "II ជ្រើស"
  if re.match(r"\s+[ក-៿]", s[end:]):
    yield end, ROMAN_MARKER_WORD + SEP + number_to_words(ROMAN[m.group()]), 0
