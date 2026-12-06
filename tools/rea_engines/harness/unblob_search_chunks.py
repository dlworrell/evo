#!/usr/bin/env python3
"""Run unblob's chunk search over every file in a directory, one at a time.

Hostile-input harness for the REA engine checks (docs/engineering/REA-ENGINES-CI.md).
It calls the same entry point as unblob's own atheris fuzzer
(fuzzing/search_chunks_fuzzer.py): ``unblob.finder.search_chunks`` with every
built-in handler, on the bytes of each input. Running all inputs in one process
avoids paying Python's start-up for each one.

Run it with unblob's own interpreter (``uv run --no-sync python -I ...``).
For each input it prints one JSON line before (``start``) and one after
(``done``). ``done`` carries ``finding`` when unblob did not handle the input:

- ``unhandled exception``: search_chunks raised;
- ``handler exception``: a handler's calculate_chunk raised and unblob recorded a
  CalculateChunkExceptionReport (unblob carries on, but the handler has a bug);
- ``scan error``: unblob logged "Error scanning for patterns";
- ``hang``: one input took longer than --timeout seconds (only where Python
  regains control; a hang in native code is caught by the caller's timeout,
  which reports the last ``start``).

Peak memory growth per input is reported as ``rss_growth_kib``.
"""

from __future__ import annotations

import argparse
import json
import logging
import resource
import signal
import sys
import traceback
from pathlib import Path

import structlog

ERRORS: list[dict] = []


def _capture(_logger, method, event_dict):
    if method in ("error", "critical", "exception"):
        ERRORS.append({"event": str(event_dict.get("event")), "error": repr(event_dict.get("error", ""))[:300]})
    raise structlog.DropEvent


structlog.configure(processors=[_capture], logger_factory=structlog.PrintLoggerFactory(), cache_logger_on_first_use=False)
logging.getLogger("unblob").setLevel(logging.CRITICAL)

from unblob.file_utils import File  # noqa: E402
from unblob.finder import search_chunks  # noqa: E402
from unblob.handlers import BUILTIN_HANDLERS  # noqa: E402
from unblob.models import Task, TaskResult  # noqa: E402
from unblob.report import CalculateChunkExceptionReport  # noqa: E402


class InputTimeout(Exception):
    pass


def _alarm(_signum, _frame):
    raise InputTimeout


def emit(**event) -> None:
    sys.stdout.write(json.dumps(event) + "\n")
    sys.stdout.flush()


def last_line(text: str) -> str:
    lines = [line for line in str(text).strip().splitlines() if line.strip()]
    return lines[-1][:240] if lines else ""


def one(path: Path, timeout: int) -> dict:
    data = path.read_bytes()
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    ERRORS.clear()
    outcome: dict = {}
    signal.setitimer(signal.ITIMER_REAL, timeout)
    try:
        if data:
            with File.from_bytes(data) as file:
                result = TaskResult(task=Task(path=path, depth=0, blob_id=""))
                search_chunks(file, len(data), BUILTIN_HANDLERS, result)
            caught = result.filter_reports(CalculateChunkExceptionReport)
            if caught:
                report = caught[0]
                outcome = {"finding": "handler exception",
                           "detail": f"{report.handler}: {last_line(report.exception)}\n{report.exception}"[-3000:]}
        if not outcome and ERRORS:
            outcome = {"finding": "scan error", "detail": json.dumps(ERRORS[:3])}
    except InputTimeout:
        outcome = {"finding": "hang", "detail": f"search_chunks ran longer than {timeout} s"}
    except Exception as exc:  # noqa: BLE001 - every escaping exception is the finding
        outcome = {"finding": "unhandled exception",
                   "detail": f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"[-3000:]}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    outcome["rss_growth_kib"] = max(0, after - before)
    return outcome


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("inputs", type=Path)
    parser.add_argument("--timeout", type=int, default=20)
    args = parser.parse_args()
    signal.signal(signal.SIGALRM, _alarm)
    for path in sorted(p for p in args.inputs.iterdir() if p.is_file()):
        emit(event="start", input=path.name)
        emit(event="done", input=path.name, **one(path, args.timeout))
    return 0


if __name__ == "__main__":
    sys.exit(main())
