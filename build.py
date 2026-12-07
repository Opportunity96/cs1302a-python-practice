"""Generate the single-file browser app and the GitHub Pages source package."""

import argparse
from base64 import b64encode
import gzip
from html import escape
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parent
RUNTIME = Path("vendor/pyodide")
RUNTIME_FILES = (
    "pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm",
    "pyodide-lock.json", "python_stdlib.zip",
)
RUNTIME_LICENSES = ("LICENSE-pyodide.txt", "LICENSE-python.txt")


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def inline_script(text):
    return text.replace("</", r"<\/")


def embedded_runtime():
    assets = {}
    for filename in RUNTIME_FILES:
        data = (ROOT / RUNTIME / filename).read_bytes()
        if filename != "python_stdlib.zip":
            data = gzip.compress(data, compresslevel=9, mtime=0)
        assets[filename] = b64encode(data).decode("ascii")
    return json.dumps(assets, separators=(",", ":"))


def build():
    # Set-valued example results should have the same ordering on each build.
    subprocess.run([sys.executable, str(ROOT / "author.py")], check=True,
                   env={**os.environ, "PYTHONHASHSEED": "0"})
    html = read("template.html")
    grader = "import json\n\n" + read("judge_core.py")
    worker = read("worker.js").replace("/* EMBED_PYTHON */", json.dumps(grader))
    replacements = {
        "STYLE": read("style.css"),
        "BANK": inline_script(json.dumps(json.loads(read("problems.json")), ensure_ascii=False)),
        "RUNNER": inline_script(worker),
        "RUNTIME": embedded_runtime(),
        "LICENSES": escape("\n\n".join(read(RUNTIME / name) for name in RUNTIME_LICENSES)),
        "APP": inline_script(read("app.js")),
    }
    for key, value in replacements.items():
        marker = f"/* EMBED_{key} */"
        if html.count(marker) != 1:
            raise ValueError(f"Expected one {marker} marker.")
        html = html.replace(marker, value)
    (ROOT / "index.html").write_text(html, encoding="utf-8")
    return html


def package(directory, html):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "CS1302A-Practice.html").write_text(html, encoding="utf-8")
    files = [
        "index.html", "README.md", ".nojekyll", ".gitignore",
        "problems.json", "judge.py", "judge_core.py",
        "build.py", "author.py", "bank_matched.py", "bank_stretch.py", "bank_advanced.py",
        "template.html", "style.css", "app.js", "worker.js",
    ]
    with ZipFile(directory / "CS1302A-Practice-Repository.zip", "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for path in map(Path, files):
            archive.write(ROOT / path, arcname=path.as_posix())
        for name in (*RUNTIME_FILES, *RUNTIME_LICENSES):
            path = RUNTIME / name
            archive.write(ROOT / path, arcname=path.as_posix())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path)
    options = parser.parse_args()
    page = build()
    if options.package:
        package(options.package, page)
