"""Author the exercise bank. Run with Python 3 to regenerate problems.json."""

import json
from pathlib import Path
from textwrap import dedent


problems = []


def clean(source):
    return dedent(source).strip()


def T(name, expr, expected, setup="", stdout=""):
    return dict(name=name, setup=clean(setup), expression=expr,
                expected=repr(expected), stdout=stdout)


def add(level, track, signature, title, focus, rules, hint, explanation, solution, *tests):
    name = signature.split("(")[0]
    problems.append(dict(
        id=len(problems) + 1, level=level, track=track, name=name, title=title,
        focus=focus, rules=clean(rules).splitlines(), hint=hint,
        explanation=explanation, solution=clean(solution) + "\n",
        starter=f"def {signature}:\n    # Write your code here.\n    pass\n",
        tests=tests,
    ))


from bank_matched import write_bank as matched
from bank_stretch import write_bank as stretch
from bank_advanced import write_bank as advanced


for write_bank in (matched, stretch, advanced):
    write_bank(add, T)

assert len(problems) == 40
assert sum(p["track"] == "data" for p in problems) == 15
assert sum(p["track"] == "combined" for p in problems) >= 10
assert {level: sum(p["level"] == level for p in problems)
        for level in ("matched", "stretch", "advanced", "final")} == {
            "matched": 20, "stretch": 12, "advanced": 6, "final": 2
        }
assert all(any(p["level"] == level and p["track"] == "combined" for p in problems)
           for level in ("matched", "stretch", "advanced", "final"))
assert [p["level"] for p in problems[-2:]] == ["final", "final"]
Path(__file__).with_name("problems.json").write_text(
    json.dumps(problems, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
