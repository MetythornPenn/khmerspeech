"""Tokenize Khmer words and expand the repetition mark ៗ."""

import re

from .word_tables import *

# ===================================================== 5. REPETITION MARK ៗ
# Words known to the built-in tokenizer. ៗ repeats the word before it, so the
# word must be found: add words here if one is repeated wrong. If the

WORDS = {
  "ក្មេង", "ថ្មី", "ម្ដង", "ម្តង", "បន្តិច", "ម្នាក់", "គាត់", "បាន", "ទៅ", "ហើយ",
  "លេង", "រៀងរាល់", "ថ្ងៃ", "សហគមន៍", "ទៀត", "ផ្លែឈើ", "ចេក", "ក្រូច", "ឡើង",
  "ម៉ោង", "ខែ", "ឆ្នាំ", "សប្ដាហ៍", "សប្តាហ៍", "អាទិត្យ", "យប់", "ពេល", "មួយ",
  "ទាំង", "លើក", "តិច", "ច្រើន", "ល្អ", "ធំ", "តូច", "ផ្សេង", "ខ្លះ", "ជា", "នៅ",
  "មាន", "ដែល", "និង", "ក្នុង", "ពី", "ឲ្យ", "ឱ្យ", "គេ", "ខ្ញុំ", "យើង", "ពួក",
  "ស្រុក", "ភូមិ", "ផ្ទះ", "កន្លែង", "ផ្លូវ", "ឆាប់", "យឺត", "ស្រាល", "ធ្ងន់",
  "ឯទៀត", "ដូច", "រួច", "សិន", "ថា", "ការ", "ការងារ", "មនុស្ស", "ក្រុម",
  "ជាប់", "សៀវភៅ", "ដដែរ", "ទទេរ",
}
WORD_MAX = max(len(w) for w in WORDS)
KHMER_CONSONANT = re.compile(r"[ក-អ]")
KHMER_BASE = re.compile(r"[ក-ឳ]")
# A final-consonant cluster: one consonant plus only signs (bantoc ់, nikahit ំ,
# …), no dependent vowel. These attach to the previous syllable (ជា + ប់ ->
# ជាប់), so ៗ repeats the whole word rather than the trailing final.
RE_FINAL_CLUSTER = re.compile(r"[ក-អ][ំ-៓]*$")


def simple_khmer_tokenize(text):
  """Longest match against WORDS; unknown text falls back to syllables."""
  out, i = [], 0
  while i < len(text):
    if text[i].isspace():
      j = i
      while j < len(text) and text[j].isspace():
        j += 1
      out.append(text[i:j])
      i = j
      continue
    for L in range(min(WORD_MAX, len(text) - i), 0, -1):
      if text[i : i + L] in WORDS:
        out.append(text[i : i + L])
        i += L
        break
    else:
      # one orthographic cluster: base + coeng pairs + vowels/signs
      j = i + 1
      while j < len(text) and not text[j].isspace():
        if text[j] == "្" and j + 1 < len(text):
          j += 2
        elif KHMER_BASE.match(text[j]):
          # a base consonant followed by a coeng ្ is a subscript stack that
          # belongs to this cluster (កម្ម, ចង្កូត); otherwise it opens a new
          # syllable, so stop here.
          if j + 1 < len(text) and text[j + 1] == "្":
            j += 1
          else:
            break
        else:
          j += 1
      cluster = text[i:j]
      # a bare consonant after a syllable is its final consonant (ក្មេ + ង,
      # ស + យ -> សយ); a single onset consonant counts as a syllable too (it
      # carries the inherent vowel), so there is no minimum length on `prev`.
      prev = out[-1] if out else ""
      if (
        RE_FINAL_CLUSTER.fullmatch(cluster)
        and prev.strip()
        and KHMER_BASE.match(prev)
        and prev not in WORDS
      ):
        out[-1] = prev + cluster
      else:
        out.append(cluster)
      i = j
  return out


def default_tokenizer():
  try:
    from khmercut import nn  # optional

    return nn.tokenize
  except Exception:
    return simple_khmer_tokenize


def _extended_word_tokenize(text, tokenizer):
  items = []
  for m in re.finditer(r"([^ក-៿\s]+)|([ក-៿\s]+)", text):
    if m.group(1):
      items.append(m.group(1))
      continue
    for item in tokenizer(m.group(2)):
      if item.endswith("ឯទៀត") and item != "ឯទៀត":
        items += [item[: -len("ឯទៀត")], "ឯទៀត"]
      else:
        items.append(item)
  return items


ONCE = {"ម្ដង", "ម្តង"}


def _repeated(tokens):
  """the word(s) a ៗ right after `tokens` stands for"""
  while tokens and not tokens[-1].strip():
    tokens = tokens[:-1]
  for i in range(len(tokens) - 1, -1, -1):
    if not tokens[i].strip():  # a space ends the phrase
      tokens = tokens[i + 1 :]
      break
  tokens = tokens[-3:]
  if not tokens:
    return None
  if len(tokens) == 1:
    return tokens[0]
  replacement = None
  if tokens[-2] in {"1", "មួយ", "ទាំង", "លើក"}:
    replacement = "".join(tokens[-2:])
  if tokens[-1] in {"ឡើង", "ទៅ", "ទៀត"} | ONCE:
    if tokens[-2] in {"ម៉ោង", "ថ្ងៃ", "ខែ", "ឆ្នាំ", "សប្ដាហ៍", "សប្តាហ៍", "អាទិត្យ", "យប់"}:
      replacement = "".join(tokens[-3:])
    elif tokens[-2] == "ពេល":
      replacement = tokens[-1]
    else:
      replacement = "".join(tokens[-2:])
  if tokens[-2] == "ម្នាក់" and tokens[-1] in ONCE:
    replacement = "".join(tokens[-2:])
  if tokens[-1] == "ម្នាក់" and tokens[-2] in ONCE:
    replacement = "".join(tokens[-2:])
  return tokens[-1] if replacement is None else replacement


RE_REPEAT_MARK = re.compile(r"[^\S\r\n]*ៗ+")


def expand_repeat(text, tokenizer, sep=""):
  """ក្មេងៗ -> ក្មេង▁ក្មេង"""
  if "ៗ" not in text:
    return text

  def replace(m):
    before = text[max(0, m.start() - 120) : m.start()]
    before = before[before.rfind("\n") + 1 :]
    word = _repeated(_extended_word_tokenize(before, tokenizer))
    return "" if word is None else sep + word

  return RE_REPEAT_MARK.sub(replace, text)
