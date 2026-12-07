"""Local runner for the CS1302A practice bank. Requires only Python 3.9+."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

from judge_core import grade_case


HERE = Path(__file__).resolve().parent


def load_bank():
    return json.loads((HERE / "problems.json").read_text(encoding="utf-8"))


def run_answer(problem, answer):
    passed = 0
    for index, case in enumerate(problem["tests"]):
        payload = json.dumps({"source": answer, "case": case})
        try:
            process = subprocess.run(
                [sys.executable, str(HERE / "judge.py"), "_case"],
                input=payload, text=True, encoding="utf-8", capture_output=True, timeout=7,
            )
            if process.returncode:
                result = {"status": "error", "error": process.stderr.strip() or "The answer terminated the process."}
            else:
                result = json.loads(process.stdout)
        except subprocess.TimeoutExpired:
            result = {"status": "timeout", "error": "Execution exceeded 7 seconds."}
        status = result["status"]
        print(f"{index + 1}. {status.upper()}  {case['name']}")
        if status == "pass":
            passed += 1
            continue
        print(f"   Expected value: {case['expected']}")
        print(f"   Actual value:   {result.get('actual', '')}")
        if case["stdout"] or result.get("stdout"):
            print(f"   Expected output: {case['stdout']!r}")
            print(f"   Actual output:   {result.get('stdout', '')!r}")
        if result.get("error"):
            print(result["error"])
        if status == "syntax":
            break
    print(f"{passed}/{len(problem['tests'])} passed")
    return passed == len(problem["tests"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("list", help="List the exercises by number and difficulty")
    modes.add_parser("verify", help="Check every reference solution against every test")
    modes.add_parser("_case")
    check = modes.add_parser("test", help="Run one solution file")
    check.add_argument("problem", type=int, help="Exercise number")
    check.add_argument("answer", type=Path, help="Path to your .py file")
    args = parser.parse_args()
    if args.mode == "_case":
        data = json.loads(sys.stdin.read())
        print(json.dumps(grade_case(data["source"], data["case"])))
        return 0
    bank = load_bank()
    if args.mode == "list":
        for problem in bank:
            print(f"{problem['id']:02} {problem['level']:9} {problem['name']}")
        return 0
    if args.mode == "verify":
        failures = 0
        total = 0
        for problem in bank:
            for case in problem["tests"]:
                total += 1
                result = grade_case(problem["solution"], case)
                if result["status"] != "pass":
                    failures += 1
                    print(problem["name"], case["name"], case["expected"], result)
        print(f"{total - failures}/{total} tests passed across {len(bank)} exercises")
        return bool(failures)
    problem = next((item for item in bank if item["id"] == args.problem), None)
    if problem is None:
        parser.error(f"No exercise {args.problem}.")
    try:
        answer = args.answer.read_text(encoding="utf-8-sig")
    except OSError as exc:
        parser.error(str(exc))
    return not run_answer(problem, answer)


if __name__ == "__main__":
    sys.exit(main())
