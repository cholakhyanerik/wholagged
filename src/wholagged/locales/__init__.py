"""Translation catalogues, one module per language (`hy`, `ru`, `en`), each with a `MESSAGES` dict.

Keys are dotted, grouped by where the text is used (`app.`, `check.`, `verdict.`, `report.`, `gui.`).
Armenian (`hy`) is the source: add a key there first, then in `ru` and `en` (the `translator` subagent).
Placeholders use `str.format` syntax (`{ms}`) and must be the same in every language.

The languages' own names are not catalogue texts: each is written in its own language, the same whatever
language is shown, so a player can find theirs. They live here, the one package module allowed Armenian.
"""

# The window's language switcher (WL-32): its buttons, and the full name screen readers say for each.
LANGUAGE_LABELS = {"hy": "ՀԱՅ", "ru": "РУС", "en": "ENG"}
LANGUAGE_NAMES = {"hy": "Հայերեն", "ru": "Русский", "en": "English"}
