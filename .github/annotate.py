"""Run a command and, if it fails, put the end of its output in a GitHub annotation.

The logs of a run need a GitHub session; its annotations are public and show on the run's page.
Usage: annotate.py TITLE COMMAND [ARGUMENT...]
"""
import re
import subprocess
import sys

title, command = sys.argv[1], sys.argv[2:]
tail = []
with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace") as process:
    for line in process.stdout:
        print(line, end="", flush=True)
        tail = [*tail[-399:], line.rstrip()]
if process.returncode:
    # The libraries' own frames say little and there is room for about 4 KB: our lines and the error.
    text, skip = [], False
    for line in tail:
        if re.match(r'\s+File "', line):
            skip = "site-packages" in line or "/lib/python" in line
        elif not line.startswith("    "):
            skip = False
        if not skip and line.strip(" ^~"):
            text.append(line)
    if "=" * 70 in text:                     # unittest: the failures come after what the tests printed
        text = text[text.index("=" * 70):]
    message = "\n".join(text)[-3500:]
    for char, code in (("%", "%25"), ("\r", "%0D"), ("\n", "%0A")):
        message = message.replace(char, code)
    print(f"::error title={title}::{message}")
sys.exit(process.returncode)
