"""Shared Python grader for the browser and command line."""

import ast
import contextlib
import io
import traceback


class LimitedOutput(io.StringIO):
    def write(self, value):
        if self.tell() + len(value) > 8000:
            raise ValueError("Printed output exceeded 8000 characters.")
        return super().write(value)


def short(value, limit=2000):
    return value if len(value) <= limit else value[:limit] + "\n…"


def grade_case(source, case):
    output = LimitedOutput()
    env = {"__name__": "__answer__"}
    actual = ""
    status = "error"
    error = ""
    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            exec(compile(source, "answer.py", "exec"), env)
            exec(compile(case["setup"], "test_setup.py", "exec"), env)
            result = eval(compile(case["expression"], "test_expression.py", "eval"), env)
            expected = ast.literal_eval(case["expected"])
            actual = short(repr(result))
            same_value = type(result) is type(expected) and result == expected
            status = "pass" if same_value and output.getvalue() == case["stdout"] else "fail"
    except BaseException as exc:
        if isinstance(exc, SyntaxError):
            status = "syntax"
            stack = traceback.format_exception_only(type(exc), exc)
        elif isinstance(exc, RecursionError):
            status = "recursion"
            stack = traceback.format_exception(type(exc), exc, exc.__traceback__, limit=-12)
        else:
            stack = traceback.format_exception(type(exc), exc, exc.__traceback__)
        error = short("".join(stack).strip(), 3500)
    return dict(status=status, actual=actual, stdout=short(output.getvalue()), error=error)
