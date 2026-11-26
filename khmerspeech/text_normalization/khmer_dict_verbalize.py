import csv
from pathlib import Path

import regex as re


def file_dict(names):
  m = {}
  base_dir = Path(__file__).with_name("dict")
  for name in names:
    with open(base_dir / name, encoding="utf-8") as infile:
      reader = csv.reader(infile, delimiter="\t")
      for k, v in reader:
        m[k] = v
        m[k.lower()] = v
  return m


spellings_dict = file_dict(["spellings.tsv"])
# Apply longest keys first so a key that is a prefix of another (e.g. "បសស"
# before "បសស.", "ធអក" before "ធអក-ប្រក") does not consume the shorter match
# and leave the trailing "." / "-" behind.
spellings_items = sorted(spellings_dict.items(), key=lambda kv: len(kv[0]), reverse=True)
verbatim_dict = file_dict(["verbatim.tsv"])
verbatim_trans = str.maketrans(verbatim_dict)
abbr_dict = file_dict(
  ["abbreviations_unit.tsv", "computer_measure_unit.tsv", "measure_unit.tsv"]
)

RE_COMMON_UNITS = re.compile(
  rf"([\d\u17e0-\u17e9]([\d\u17e0-\u17e9,\.]+)?[ ]*)({'|'.join(abbr_dict.keys())})([ ]|$)"
)


def _common_unit_replacer(m):
  return f"{m[1]}▁{abbr_dict.get(m[3])} "


# Dotted Khmer acronym written with single letters, e.g. "ប.ស.ស", "ប.ស.ស.",
# "ប. ស. ស." or "ក.ម.ង." — read it as space-separated letters. Each segment is a
# short Khmer cluster (consonants/vowels, not digits), joined by "." with optional
# surrounding spaces and an optional trailing ".". Known full-word abbreviations
# (គ.ស. → គ្រឹស្តសករាជ, …) are handled by the dictionary first, so they never reach
# this pass.
RE_KHMER_ACRONYM = re.compile(
  r"(?<![ក-៝.])([ក-៝]{1,3}(?:\s*\.\s*[ក-៝]{1,3})+)\.?"
)


def _spell_khmer_acronym(m):
  parts = [p for p in m.group(0).replace(" ", "").split(".") if p]
  return " ".join(parts)


def dictionary_verbalize(text: str) -> str:
  text = RE_COMMON_UNITS.sub(_common_unit_replacer, text)
  # Apply the spellings dictionary BEFORE the single-char verbatim swap so that
  # multi-char keys containing "." or "-" (e.g. "ប.ស.ស.", "ធអក-ប្រក") still match;
  # otherwise verbatim would turn "." into "ចុច" first and the key never matches.
  for k, v in spellings_items:
    text = text.replace(k, v)
  # Spell out any remaining dotted Khmer acronym (variants the dictionary misses).
  text = RE_KHMER_ACRONYM.sub(_spell_khmer_acronym, text)
  text = text.translate(verbatim_trans)
  return text
