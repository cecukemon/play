#!/usr/bin/env python3
"""
Standalone statistics on the timing info logged by the project.

Parses the log file written by wrapper/logger.py (default "run.log", override
with the LOG_FILE environment variable or the --file flag) and prints, for
every timing step:

    fastest, median, p95, p99, slowest

first grouped per worker (the [worker-N] thread tag) and then overall across
all workers.

Timing lines look like:

    2026-12-07 13:04:12.345 SUCCESS [worker-0] Session primed in 1234ms (cookies, ...)
    2026-12-07 13:04:12.345 SUCCESS [worker-0] Response completed after 4567ms

Usage:
    python timing_stats.py [logfile]
    python timing_stats.py --file run.log
"""

import argparse
import os
import re
import statistics
import sys
from collections import defaultdict
from typing import Dict, List, Optional, Tuple


# Matches the trailing timing part of a log message: "<step> in/after <N>ms".
TIMING_PATTERN = re.compile(r"^(?P<step>.+?)\s+(?:in|after)\s+(?P<ms>\d+)\s*ms\b")

# Matches an optional [thread] tag and the message that follows it.
THREAD_PATTERN = re.compile(r"^(?P<thread>\[[^\]]+\])?\s*(?P<message>.*)$")

# Matches a worker thread tag (e.g. "[worker-0]" or "[ThreadPoolExecutor-0_1]").
WORKER_PATTERN = re.compile(r"^worker-(\d+)$")


def percentile(values: List[float], pct: float) -> float:
    """
    Linear-interpolation percentile (same method as numpy's default).

    @param values: Non-empty list of numbers.
    @param pct:    Percentile in [0, 100].
    @return:       The interpolated percentile value.
    """
    if not values:
        return 0.0

    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])

    rank = (pct / 100.0) * (len(ordered) - 1)
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    weight = rank - low

    return float(ordered[low] * (1 - weight) + ordered[high] * weight)


def normalize_step(step: str) -> str:
    """
    Cleans a captured step name so identical steps group together.

    Strips trailing parenthetical notes ("(time to first byte)", etc.) and
    collapses whitespace.

    @param step: Raw captured step text.
    @return:     Normalized step name.
    """
    step = re.sub(r"\s*\([^)]*\)\s*$", "", step)
    step = re.sub(r"\s+", " ", step).strip()
    return step


def parse_log(path: str) -> Tuple[Dict[int, Dict[str, List[int]]], Dict[str, List[int]], Dict[str, int]]:
    """
    Parses a log file into per-worker and overall timing buckets, plus a few
    high-level run counters.

    @param path: Path of the log file.
    @return:     (per_worker, overall, summary) where
                 per_worker = {worker_id: {step: [ms, ...]}},
                 overall    = {step: [ms, ...]}, and
                 summary    = {
                     "workers":          number of distinct workers that ran,
                     "prompts_sent":     prompts that got sent to the API,
                     "responses":        responses that completed,
                     "flagged_sessions": sessions terminated by a flag,
                 }.
    """
    per_worker: Dict[int, Dict[str, List[int]]] = defaultdict(lambda: defaultdict(list))
    overall: Dict[str, List[int]] = defaultdict(list)

    worker_ids: set = set()
    flagged_workers: set = set()

    with open(path, "r", encoding="utf-8", errors="replace") as file:
        for line in file:
            # Drop the leading timestamp + level so only "[thread] message" remains.
            parts = line.rstrip("\n").split(" ", 3)
            if len(parts) < 4:
                continue

            remainder = parts[3]
            match = THREAD_PATTERN.match(remainder)
            if not match:
                continue

            thread = match.group("thread") or ""
            message = match.group("message") or ""

            # Any worker that logged anything counts as a worker that ran.
            worker_match = WORKER_PATTERN.match(thread.strip("[]"))
            worker_id: Optional[int] = int(worker_match.group(1)) if worker_match else None
            if worker_id is not None:
                worker_ids.add(worker_id)

            # A session-flagged message is not a timing line, so catch it here.
            # Worker id also appears in the message body as "Worker N: session flagged".
            if "session flagged" in message:
                body_match = re.search(r"Worker\s+(\d+):\s+session flagged", message)
                if body_match:
                    flagged_workers.add(int(body_match.group(1)))
                elif worker_id is not None:
                    flagged_workers.add(worker_id)

            timing = TIMING_PATTERN.match(message)
            if not timing:
                continue

            try:
                milliseconds = int(timing.group("ms"))
            except ValueError:
                continue

            step = normalize_step(timing.group("step"))
            overall[step].append(milliseconds)

            if worker_id is not None:
                per_worker[worker_id][step].append(milliseconds)

    # "Response completed" is emitted once per prompt whose request produced a
    # full response stream (the flagged prompt also completes before raising),
    # so it counts the prompts that were actually sent to the API.
    # "ask_question finished" is only reached on a clean, non-flagged answer,
    # so it counts the responses that fully completed.
    summary: Dict[str, int] = {
        "workers": len(worker_ids),
        "prompts_sent": len(overall.get("Response completed", [])),
        "responses": len(overall.get("ask_question finished", [])),
        "flagged_sessions": len(flagged_workers),
    }

    return per_worker, overall, summary


def format_ms(value: float) -> str:
    """Formats a millisecond value for table output."""
    return f"{value:.1f}" if value % 1 else f"{value:.0f}"


def print_table(title: str, buckets: Dict[str, List[int]]) -> None:
    """
    Prints a statistics table for one grouping (a worker, or overall).

    @param title:   Heading printed above the table.
    @param buckets: Mapping of step name -> list of millisecond samples.
    """
    print(f"\n{title}")
    print("-" * len(title))

    if not buckets:
        print("  (no timing data)")
        return

    header = f"{'step':<42}{'n':>6}{'fastest':>10}{'median':>10}{'p95':>10}{'p99':>10}{'slowest':>10}"
    print(header)
    print("-" * len(header))

    # Keep steps in their first-seen order for stable, readable output.
    for step in sorted(buckets, key=lambda s: (s != "ask_question finished", s)):
        values = buckets[step]
        if not values:
            continue

        print(
            f"{step[:42]:<42}"
            f"{len(values):>6}"
            f"{format_ms(min(values)):>10}"
            f"{format_ms(statistics.median(values)):>10}"
            f"{format_ms(percentile(values, 95)):>10}"
            f"{format_ms(percentile(values, 99)):>10}"
            f"{format_ms(max(values)):>10}"
        )


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Timing statistics from the project log file.")
    parser.add_argument(
        "logfile",
        nargs="?",
        help="Path of the log file (defaults to the LOG_FILE env var or run.log).",
    )
    parser.add_argument(
        "--file",
        dest="file_option",
        help="Path of the log file (alternative to the positional argument).",
    )
    args = parser.parse_args(argv)

    path = args.file_option or args.logfile or os.getenv("LOG_FILE", "run.log")

    if not os.path.exists(path):
        print(f"Log file not found: {path}", file=sys.stderr)
        return 1

    per_worker, overall, summary = parse_log(path)

    if not overall:
        print(f"No timing lines found in {path}", file=sys.stderr)
        return 1

    print(f"Timing statistics from {path}")
    print(f"All values in milliseconds (ms)")

    print("\nRun summary")
    print("-----------")
    print(f"  Workers that ran:                  {summary['workers']}")
    print(f"  Prompts sent before flag/timeout:  {summary['prompts_sent']}")
    print(f"  Responses completed:               {summary['responses']}")
    print(f"  Sessions flagged:                  {summary['flagged_sessions']}")

    for worker_id in sorted(per_worker):
        print_table(f"Worker {worker_id}", per_worker[worker_id])

    print_table("Overall (all workers)", overall)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
