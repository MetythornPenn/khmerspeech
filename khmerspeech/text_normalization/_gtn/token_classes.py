"""Collect token recognizers and define precedence/boundary rules."""

from .basic_tokens import *
from .calendar_tokens import *
from .text_tokens import *

# ========================================================= 4. CLASS_WEIGHTS
# (name, function, cost). Lower cost wins when several classes read the same
# text: "2022/2023" is a year_range (0.4) rather than a fraction (0.5).
CLASSES = [
  ("whitelist", cls_whitelist, 0.3),
  ("date", cls_date, 0.4),
  ("year_range", cls_year_range, 0.4),
  ("formation", cls_formation, 0.4),
  ("time", cls_time, 0.4),
  ("telephone", cls_telephone, 0.4),
  ("electronic", cls_electronic, 0.4),
  ("license_plate", cls_license_plate, 0.45),
  ("money", cls_money, 0.45),
  ("measure", cls_measure, 0.45),
  ("ordinal", cls_ordinal, 0.45),
  ("roman", cls_roman, 0.45),
  ("roman_marker", cls_roman_marker, 0.4),
  ("fraction", cls_fraction, 0.5),
  ("cardinal", cls_cardinal, 0.5),
  ("decimal", cls_decimal, 0.55),
  ("serial", cls_serial, 0.6),
  ("code", cls_code, 0.55),
]
# classes that may not touch a latin letter on their left / right:
# "x1st", "1stly", "5 mango" (not 5 m + ango)
LEFT_BOUNDED = {
  "ordinal", "time", "date", "telephone", "electronic", "license_plate", "code",
  "year_range", "formation",
}
RIGHT_BOUNDED = LEFT_BOUNDED | {"measure", "money", "serial", "roman", "fraction"}
RANGE_CLASSES = {"cardinal", "decimal", "ordinal", "fraction", "money", "measure", "time", "date"}
TIMES_CLASSES = {"cardinal", "decimal", "measure", "fraction"}
SCALE_WORDS = ["ពាន់", "ម៉ឺន", "សែន", "លាន", "ប៊ីលាន", "ទ្រីលាន"]
