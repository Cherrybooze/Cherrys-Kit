"""Runs the tests with several files side by side, each file in a Python of its own.

    python tools/run_tests.py                     every tests/test_*.py
    python tools/run_tests.py "test_zbag*.py"     only these (names or patterns, as many as you like)
    python tools/run_tests.py -j 2                two files at a time instead of one per processor

One after another the files take over ten minutes, most of it spent waiting for PowerShell and Node to start. They
share nothing: every test makes its own folders. Shows one line per file, and everything a file said when it failed.
Ends with 0 when all of them passed.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import fnmatch
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def chosen(folder, patterns):
    names = sorted(path.name for path in folder.glob("test_*.py"))
    picked = [name for name in names if any(fnmatch.fnmatch(name, pattern) for pattern in patterns)]
    # The biggest first: they take longest, and a long one started last would run on alone.
    return sorted(picked, key=lambda name: -(folder / name).stat().st_size)


def run(folder, name):
    started = time.monotonic()
    done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", str(folder), "-p", name, "-v"],
                          cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    said = done.stdout.decode("utf-8", "replace")
    ran = re.search(r"^Ran (\d+) tests? in ", said, re.M)
    skipped = re.search(r"^(?:OK|FAILED) \(.*?skipped=(\d+)", said, re.M)
    tests = int(ran.group(1)) if ran else 0
    return {"name": name, "ok": done.returncode == 0 and tests > 0, "tests": tests, "said": said,
            "skipped": int(skipped.group(1)) if skipped else 0, "seconds": time.monotonic() - started}


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Run the kit's tests, several files side by side.")
    parser.add_argument("patterns", nargs="*", default=["test_*.py"], help="test files, by name or pattern")
    parser.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 2, help="files at a time")
    parser.add_argument("--folder", type=Path, default=ROOT / "tests", help="where the tests are")
    options = parser.parse_args(arguments)
    names = chosen(options.folder, options.patterns)
    if not names:
        print("No test file matches " + ", ".join(options.patterns))
        return 2
    started = time.monotonic()
    results = []
    with ThreadPoolExecutor(max(1, options.jobs)) as pool:
        for work in as_completed([pool.submit(run, options.folder, name) for name in names]):
            result = work.result()
            results.append(result)
            print("{} {:5.1f} s {:4d} tests  {}".format("ok    " if result["ok"] else "FAILED", result["seconds"], result["tests"], result["name"]), flush=True)
    failed = sorted((result for result in results if not result["ok"]), key=lambda result: result["name"])
    for result in failed:
        print("\n" + "=" * 100 + "\n" + result["name"] + "\n" + "=" * 100 + "\n" + result["said"])
    print("\n{} tests in {} files, {} skipped, in {:.0f} s: {}".format(
        sum(result["tests"] for result in results), len(results), sum(result["skipped"] for result in results), time.monotonic() - started,
        "failed in " + ", ".join(result["name"] for result in failed) if failed else "all passed"))
    return 1 if failed else 0


if __name__ == "__main__":
    # A letter the console can't show must not end the run.
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
