"""Recognize times, dates, year ranges, formations, and phone numbers."""

import re

from .word_tables import *
from .number_reading import *

RE_TWO = re.compile(r"[0-9]{2}(?![0-9])")


def cls_time(s, i):
  """10:23, 10:00, 10:23:45, 9:05pm, 12:30 PM, 5pm, 8h30, ម៉ោង 10:30"""
  starts = [i]
  if s.startswith(HOUR, i):
    starts += opt_space(s, i + len(HOUR))  # "ម៉ោង" is said by the reading
  for st in starts:
    m = re.compile(r"[0-9]{1,2}(?![0-9])").match(s, st)
    if not m:
      continue
    hs, h = m.group(), int(m.group())
    if not (hs == str(h) or (h < 10 and hs == f"{h:02d}")):
      continue
    j = m.end()
    # clock part: (end, minutes, seconds)
    clocks = []
    m2 = RE_TWO.match(s, j + 1) if s[j : j + 1] == ":" else None
    if m2 and int(m2.group()) < 60:
      mm = int(m2.group())
      clocks.append((m2.end(), number_to_words(mm) if mm else None, None))
      m3 = RE_TWO.match(s, m2.end() + 1) if s[m2.end() : m2.end() + 1] == ":" else None
      if m3 and int(m3.group()) < 60:
        clocks.append((m3.end(), number_to_words(mm), number_to_words(int(m3.group()))))
    h_clocks = []  # 8h30
    if s[j : j + 1] in ("h", "H"):
      m4 = RE_TWO.match(s, j + 1)
      if m4 and int(m4.group()) < 60:
        mm = int(m4.group())
        h_clocks.append((m4.end(), number_to_words(mm) if mm else None, None))

    def spoken(minutes, seconds, period=None, h=h):
      out = HOUR + SEP + number_to_words(h)
      if minutes:
        out += SEP + minutes + SEP + MINUTE
      if seconds:
        out += SEP + seconds + SEP + SECOND
      if period:
        out += SEP + period
      return out

    if h <= 24:
      for end, mi, se in clocks + h_clocks:
        yield end, spoken(mi, se), 0
    if 1 <= h <= 12:
      for end, mi, se in clocks + [(j, None, None)]:
        for k in opt_space(s, end):
          for suffixes, pm in ((AM, False), (PM, True)):
            for suf in suffixes:
              if s.startswith(suf, k):
                yield k + len(suf), spoken(mi, se, time_period(h, pm)), 0


RE_DATE = re.compile(r"([0-9]+)([-/.])([0-9]+)\2([0-9]+)")


def cls_date(s, i):
  """2024-01-02, 02/01/2024, 01/13/2024 (month first only if day > 12)"""
  starts = [i]
  for p in DATE_PREFIXES:
    if s.startswith(p, i):
      starts += opt_space(s, i + len(p))
  for st in starts:
    m = RE_DATE.match(s, st)
    if not m:
      continue
    a, b, c = m.group(1), m.group(3), m.group(4)

    def num(x, lo, hi):
      v = int(x)
      return v if lo <= v <= hi and x in (str(v), f"{v:02d}") else None

    def year(x):
      return number_to_words(x) if len(x) == 4 and x[0] != "0" else None

    def spoken(d, mo, y):
      return SEP.join([DAY, number_to_words(d), MONTH, MONTHS[mo], YEAR, y])

    orders = [
      (year(a), num(b, 1, 12), num(c, 1, 31)),  # y-m-d
      (year(c), num(b, 1, 12), num(a, 1, 31)),  # d-m-y
      (year(c), num(a, 1, 12), num(b, 13, 31)),  # m-d-y
    ]
    for y, mo, d in orders:
      if y and mo and d:
        yield m.end(), spoken(d, mo, y), 0


def cls_year_range(s, i):
  """2020-2021, 2020–2021, 2022/23 -> ពីរពាន់▁ម្ភៃពីរ▁ដល់▁ពីរពាន់▁ម្ភៃបី"""
  m = re.compile(r"([0-9]{4})([-–/])").match(s, i)
  if not m:
    return
  a, sep = int(m.group(1)), m.group(2)
  if not 1900 <= a < 2100:
    return
  j = m.end()
  four = s[j : j + 4]
  if is_digits(four) and len(four) == 4 and a < int(four) <= min(a + 50, 2100):
    yield j + 4, number_to_words(a) + SEP + RANGE_WORD + SEP + number_to_words(four), 0
  two = s[j : j + 2]
  b = a + 1
  if sep == "/" and b // 100 == a // 100 and two == f"{b % 100:02d}":
    yield j + 2, number_to_words(a) + SEP + RANGE_WORD + SEP + number_to_words(b), 0


def cls_formation(s, i):
  """football formations 4-4-2, 4-2-3-1 (digits 1-6 adding up to 10)"""
  for n in (3, 4):
    m = re.compile(r"[1-6]" + r"-[1-6]" * (n - 1)).match(s, i)
    if m:
      digits = [int(d) for d in m.group().split("-")]
      if sum(digits) == 10:
        yield m.end(), SEP.join(DIGITS[d] for d in digits), 0


def cls_telephone(s, i):
  """012 345 678, 010123123, +855 96 123 4567, (023) 123 456"""
  heads = []  # position of the 2 digit prefix
  if s.startswith("0", i):
    heads.append((i + 1, False))
  for country in ("+855", "(+855)", "+(855)"):
    if s.startswith(country, i):
      k = i + len(country)
      for k2 in [k] + ([k + 1] if s[k : k + 1] in " -." else []):
        heads.append((k2, False))
        if s.startswith("0", k2):
          heads.append((k2 + 1, False))
  if s.startswith("(0", i):
    heads.append((i + 2, True))
  for p, parens in heads:
    pre = s[p : p + 2]
    if not (len(pre) == 2 and is_digits(pre) and pre[0] != "0"):
      continue
    j = p + 2
    if parens:
      if s[j : j + 1] != ")":
        continue
      j += 1
    for st in [j] + ([j + 1] if s[j : j + 1] in " -." else []):
      # subscriber: 6 or 7 digits, at most one separator between two digits
      digits, k = "", st
      while k < len(s) and len(digits) < 7:
        if s[k].isascii() and s[k].isdigit():
          digits += s[k]
          k += 1
          if len(digits) in (6, 7):
            chunks = [digits[0:2], digits[2:4], digits[4:]]
            yield k, SEP.join(
              [ZERO, number_to_words(pre)] + [read_zero_padded(c) for c in chunks]
            ), 0
        elif s[k] in " -." and digits and s[k + 1 : k + 2].isdigit():
          k += 1
        else:
          break
