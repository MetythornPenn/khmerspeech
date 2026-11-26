"""Recognize cardinal numbers, money, units, and measures."""

import re

from .word_tables import *
from .number_reading import *

# ========================================================= 3. TOKEN CLASSES
# Each class is a function (text, i) -> yields (end, spoken, extra_cost)
# for every way it can read the text starting at position i.


def cls_whitelist(s, i):
  for key, value in WHITELIST.items():
    if s.startswith(key, i):
      yield i + len(key), value, 0


def cls_cardinal(s, i, dot_thousands=True):
  """1234, 1,000,000, 1 000, 1.000, 007, 05, -5, #5, No. 5, លេខ#190"""
  starts = []
  for st, neg in minus_at(s, i):
    if neg:
      starts.append((st, neg))
  # number signs, optionally after លេខ (not said twice)
  heads = [i]
  if s.startswith(NUMBER_SIGN, i):
    heads += opt_space(s, i + len(NUMBER_SIGN))
  for h in heads:
    for sign in NUMBER_SIGNS:
      if s.startswith(sign, h):
        for st in opt_space(s, h + len(sign)):
          starts.append((st, NUMBER_SIGN + SEP))
  starts.append((i, ""))
  kinds = WITH_GROUPING + ("digits", "padded2") + (("dot",) if dot_thousands else ())
  for st, prefix in starts:
    for j, w, dot in integers_at(s, st, kinds):
      yield j, prefix + w, 0, dot


def cls_decimal(s, i):
  for st, neg in minus_at(s, i):
    for j, w in decimals_at(s, st):
      yield j, (neg or "") + w, 0


def cls_serial(s, i):
  """1.2.10 -> មួយ▁ចុច▁ពីរ▁ចុច▁ដប់, 1,2,3 -> មួយ,ពីរ,បី (3+ groups)"""
  for sep, spoken in ((".", SEP + POINT_WORDS["."] + SEP), (",", ",")):
    j = run_end(s, i)
    if j == i:
      return
    parts = [read_any(s[i:j])]
    while parts[-1] and s[j : j + 1] == sep and run_end(s, j + 1) > j + 1:
      k = run_end(s, j + 1)
      parts.append(read_any(s[j + 1 : k]))
      j = k
      if len(parts) >= 3 and all(parts):
        yield j, spoken.join(parts), 0


def cls_ordinal(s, i):
  """1st, 21ST -> ទី▁ម្ភៃមួយ"""
  j = run_end(s, i)
  w = read_plain(s[i:j]) if j > i else None
  if w:
    for suf in ORDINAL_SUFFIXES:
      for v in (suf, suf.upper(), suf.capitalize()):
        if s.startswith(v, j):
          yield j + len(v), ORDINAL + SEP + w, 0
          break


def money_body(s, i, minor):
  """Yield (end, spoken amount, minor part or None, cost) for the amount."""
  for j, w, dot in integers_at(s, i, WITH_GROUPING + ("dot",)):
    cost = 0.05 if dot else 0
    yield j, w, None, cost
    if minor and s[j : j + 1] == ".":
      k = run_end(s, j + 1)
      tail = s[j + 1 : k]
      if tail in ("0", "00"):
        yield k, w, None, cost  # $1.00
      cents = read_cents(tail)
      if cents and s[i:j] != "0":
        yield k, w, cents, cost  # $100.01
    # $5 លាន, 10K$
    for k in opt_space(s, j):
      for key, scale in MONEY_SCALES.items():
        if s.startswith(key, k):
          yield k + len(key), w + SEP + scale, None, cost
  for j, w in decimals_at(s, i):
    yield j, w, None, 0.1  # 100.32៛, $1.9999
    for k in opt_space(s, j):
      for key, scale in MONEY_SCALES.items():
        if s.startswith(key, k):
          yield k + len(key), w + SEP + scale, None, 0  # $1.5M
  if minor and s.startswith("0.", i):
    k = run_end(s, i + 2)
    cents = read_cents(s[i + 2 : k])
    if cents:
      yield k, None, cents, 0  # $0.50


def cls_money(s, i):
  """$100, 100$, USD 100, $1.05, 100៛, $5 លាន, -$5"""
  for st, neg in minus_at(s, i):
    neg = neg or ""
    for key, word in CURRENCIES.items():
      minor = CURRENCY_MINOR.get(key)

      def spoken(amount, cents, word=word, minor=minor, neg=neg):
        parts = []
        if amount is not None:
          parts.append(amount + SEP + word)
        if cents is not None:
          parts.append(cents + SEP + minor)
        return neg + SEP.join(parts)

      # key first: $100, USD 100
      if s.startswith(key, st):
        for b in opt_space(s, st + len(key)):
          for j, amount, cents, cost in money_body(s, b, minor):
            yield j, spoken(amount, cents), cost
      # key after: 100$, 100 KHR
      for j, amount, cents, cost in money_body(s, st, minor):
        for k in opt_space(s, j):
          if s.startswith(key, k):
            yield k + len(key), spoken(amount, cents), cost


def cls_measure(s, i):
  """5km, 12.5 %, 10 km/h, −3.5°C"""
  for st, neg in minus_at(s, i):
    quantities = [(j, w, 0) for j, w, _ in integers_at(s, st, WITH_GROUPING)]
    quantities += [(j, w, 0.1) for j, w in decimals_at(s, st)]
    for j, w, cost in quantities:
      for k in opt_space(s, j):
        for unit, spoken in MEASURES.items():
          if s.startswith(unit, k):
            yield k + len(unit), (neg or "") + w + SEP + spoken, cost
