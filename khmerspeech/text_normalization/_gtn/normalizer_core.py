"""Text tagging, verbalization, and the public normalization operations."""

import functools
import re

from .word_tables import *
from .number_reading import *
from .token_classes import *
from .repetition import *

# ============================================================ 6. NORMALIZER
CURRENCY_CHARS = "".join(re.escape(k) for k in CURRENCIES if len(k) == 1)
# a hyphen is a minus sign only when not glued to a word/number on its left
RE_MINUS = re.compile(
  r"(?:(?<=^)|(?<=[^A-Za-z0-9ក-៝.,\-−]))-(?=[0-9]|[" + CURRENCY_CHARS + r"][ \t]?[0-9])"
)
RE_ALPHA = re.compile(r"[A-Za-z]")
RE_SCALE_AFTER = re.compile(r" ?(?:" + "|".join(SCALE_WORDS) + ")")
RE_REPEATED_SEP = re.compile(f"{SEP}+")
RE_LETTER_HYPHEN_END = re.compile(r"(?<=[A-Za-zក-៓៝])-$")
RE_LETTER_HYPHEN_START = re.compile(r"^-(?=[A-Za-zក-៓៝])")
RE_RANGE_DASH = re.compile(r"^(\s*)[-–—](\s*)$")
RE_TIMES = re.compile(r"^(\s*)[xX](\s*)$")
RE_LATIN_END = re.compile(r"[A-Za-z]\s+$")
RE_LATIN_START = re.compile(r"^\s+[A-Z]")
RE_RANGE_CONTEXT = re.compile("(?:" + "|".join(RANGE_CONTEXT) + r")\s*$")
# list bullets have no spoken form: replace them with a space
BULLET_CHARS = "•●◦▪▫‣○∙◆◇■□☆★"
RE_BULLET = re.compile(r"[ \t]*[" + re.escape(BULLET_CHARS) + r"]+[ \t]*")
VULGAR_IN_TEXT = {
  c: number_to_words(n) + OVER + number_to_words(d) for c, (n, d) in FRACTIONS.items()
}


class Normalizer:
  def __init__(
    self, separator=SEP, dot_thousands=True, scores=True, word_tokenizer=None, flatten=True
  ):
    """separator: joins the words of one token ("▁", " ", "", "_" ...)
    dot_thousands: 1.000 is one thousand (usual in Khmer text)
    scores: N-N is a score (ទល់) in lines about sports
    word_tokenizer: for ៗ; None = khmercut if installed else built-in,
                    False = leave ៗ as is
    flatten: collapse every line into one, joined by a space (drops blanks);
             default True — pass flatten=False to keep line breaks"""
    self.separator = separator
    self.dot_thousands = dot_thousands
    self.scores = scores
    self.word_tokenizer = word_tokenizer
    self.flatten = flatten

  # ---- 1. preprocess
  def preprocess(self, text):
    if RE_BULLET.search(text):  # list bullets become a plain space
      text = RE_BULLET.sub(" ", text).lstrip()
    if "៖" in text:  # Khmer colon (camnuc pii kuuh) becomes a single space
      text = re.sub(r"[ \t]*៖[ \t]*", " ", text)
    if "ៗ" in text and self.word_tokenizer is not False:
      if self.word_tokenizer is None:
        self.word_tokenizer = default_tokenizer()
      text = expand_repeat(text, self.word_tokenizer, "")
    text = text.translate(KHMER_DIGITS)
    return RE_MINUS.sub(MINUS, text)

  # ---- 2. tag: cheapest split of the line into plain text and tokens
  def candidates(self, s, i):
    for name, fn, weight in CLASSES:
      if name == "cardinal":
        results = fn(s, i, self.dot_thousands)
      else:
        results = ((*r, False) for r in fn(s, i))
      for end, spoken, cost, dot in results:
        if end > i:
          yield name, end, spoken, weight + cost, dot

  def tag(self, s):
    """[("name", text) | (class, spoken)] for one line"""
    n = len(s)
    # state: "name" (last was plain text, or start) or (class, dot) after a token
    best = [dict() for _ in range(n + 1)]
    best[0]["name"] = (0.0, None)
    for i in range(n):
      for state, (cost, _) in list(best[i].items()):
        after_token = state != "name"
        # plain text character (never a digit)
        c = s[i]
        if not ("0" <= c <= "9"):
          ok = True
          if after_token:
            cls, dot = state
            if cls in RIGHT_BOUNDED and RE_ALPHA.match(c):
              ok = False
            if dot and RE_SCALE_AFTER.match(s, i):
              ok = False  # ២.១៦៦លាន is 2.166 million
          if ok:
            self._relax(best[i + 1], "name", cost + 1.0, (i, state, None))
        # a token (never right after another token)
        if after_token:
          continue
        for cls, end, spoken, w, dot in self.candidates(s, i):
          if cls in LEFT_BOUNDED and i > 0 and RE_ALPHA.match(s[i - 1]):
            continue
          self._relax(best[end], (cls, dot), cost + w, (i, state, (cls, spoken)))
    # walk back the cheapest path
    if not best[n]:
      return [("name", s)]
    state = min(best[n], key=lambda k: best[n][k][0])
    pos, pieces = n, []
    while pos > 0:
      _, (prev, prev_state, token) = best[pos][state]
      pieces.append(token if token else ("name", s[prev:pos]))
      pos, state = prev, prev_state
    pieces.reverse()
    tokens = []  # merge characters into name tokens, speak symbols
    for kind, value in pieces:
      if kind == "name":
        value = SYMBOLS.get(value, VULGAR_IN_TEXT.get(value, value))
        if tokens and tokens[-1][0] == "name":
          tokens[-1] = ("name", tokens[-1][1] + value)
          continue
      tokens.append((kind, value))
    return tokens

  @staticmethod
  def _relax(cell, state, cost, back):
    if state not in cell or cost < cell[state][0] - 1e-9:
      cell[state] = (cost, back)

  # ---- 3. verbalize
  def _between(self, tokens, i, classes):
    return 0 < i < len(tokens) - 1 and tokens[i - 1][0] in classes and tokens[i + 1][0] in classes

  def verbalize(self, tokens):
    text = "".join(v for n, v in tokens if n == "name")
    sports = self.scores and any(w in text for w in SCORE_CONTEXT)
    out = []
    for i, (name, value) in enumerate(tokens):
      if name != "name":
        value = RE_REPEATED_SEP.sub(SEP, value).strip(SEP)
        out.append(value.replace(SEP, self.separator))
        continue
      m = RE_RANGE_DASH.match(value)
      if (
        m
        and self._between(tokens, i, RANGE_CLASSES)
        and not (i >= 2 and RE_RANGE_DASH.match(tokens[i - 2][1]))  # 2024-13-40
        and not (i + 2 < len(tokens) and RE_RANGE_DASH.match(tokens[i + 2][1]))
      ):
        before = tokens[i - 2][1] if i >= 2 else ""
        after = tokens[i + 2][1] if i + 2 < len(tokens) else ""
        teams = bool(RE_LATIN_END.search(before) and RE_LATIN_START.match(after))
        score = (
          self.scores
          and (sports or teams)
          and tokens[i - 1][0] == tokens[i + 1][0] == "cardinal"
          and not RE_RANGE_CONTEXT.search(before)
        )
        word = SCORE_WORD if score else RANGE_WORD
        out.append((m[1] or self.separator) + word + (m[2] or self.separator))
        continue
      m = RE_TIMES.match(value)
      if m and self._between(tokens, i, TIMES_CLASSES):
        out.append((m[1] or self.separator) + TIMES_WORD + (m[2] or self.separator))
        continue
      if i + 1 < len(tokens):  # COVID-19 / ១-ដំណាក់: hyphen is a pause
        value = RE_LETTER_HYPHEN_END.sub(self.separator, value)
      if i > 0:
        value = RE_LETTER_HYPHEN_START.sub(self.separator, value)
      out.append(value)
    return "".join(out)

  def normalize(self, text):
    lines = []
    for line in str(text).split("\n"):
      line = self.preprocess(line)
      lines.append(self.verbalize(self.tag(line)) if line else "")
    if self.flatten:  # one line: drop blanks, join the rest with a space
      return " ".join(part for part in (ln.strip() for ln in lines) if part)
    return "\n".join(lines)


@functools.lru_cache(maxsize=None)
def get_normalizer(
  separator=SEP, dot_thousands=True, scores=True, expand_repeat=True, flatten=True
):
  return Normalizer(
    separator, dot_thousands, scores, None if expand_repeat else False, flatten
  )


def normalize(text, separator=SEP, **options):
  """Written Khmer text -> spoken words.
  options: dot_thousands=True, scores=True, expand_repeat=True,
           flatten=True (collapses all lines into one, joined by a space;
                         pass flatten=False to keep line breaks)"""
  return get_normalizer(separator, **options).normalize(text)
