#!/usr/bin/env python3
"""The FDW client is polite: generic User-Agent, backoff, no retry on a 4xx.

    python3 tests/test_fetch.py
"""
from __future__ import annotations

import io
import sys
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import fdw  # noqa: E402
import fews  # noqa: E402

failures = []


def check(cond: bool, msg: str) -> None:
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        failures.append(msg)


check("@" not in fdw.USER_AGENT and "@" not in fews.USER_AGENT,
      "the User-Agent carries no email address")
check(fdw.USER_AGENT == fews.USER_AGENT, "one User-Agent for the API and the archive")
check(fdw.MAX_WORKERS <= 4, "at most four requests in flight")


class Resp(io.BytesIO):
    headers: dict = {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("u", code, "x", {}, None)


calls = []


def flaky(req, timeout):
    calls.append(req.get_header("User-agent"))
    if len(calls) < 3:
        raise http_error(500)
    return Resp(b'[{"id": 1}]')


with mock.patch("urllib.request.urlopen", flaky), mock.patch("time.sleep") as sleep:
    rows = fdw.get_json("https://fdw.fews.net/api/ipcphase/?format=json")
check(rows == [{"id": 1}] and len(calls) == 3, "a 500 is retried until it succeeds")
check(sleep.call_count == 2 and sleep.call_args_list[0].args[0] >= 5, "retries back off")
check(all(c == fdw.USER_AGENT for c in calls), "every request sends the User-Agent")

n404 = []


def missing(req, timeout):
    n404.append(1)
    raise http_error(404)


with mock.patch("urllib.request.urlopen", missing), mock.patch("time.sleep"):
    try:
        fdw.get_json("https://fdw.fews.net/api/feature/1.geojson")
        check(False, "a 404 raises")
    except fdw.HTTPFailure as exc:
        check(exc.status == 404 and len(n404) == 1, "a 404 raises at once, with no retry")

import fetch_fdw  # noqa: E402

bare = {"type": "Feature", "properties": {"id": 5}, "geometry": None}
check(fetch_fdw.feature_list(bare, 5) == [bare], "a bare Feature answer is kept")
check(fetch_fdw.feature_list({"type": "FeatureCollection", "features": [bare]}, 5) == [bare],
      "a FeatureCollection answer is unpacked")
try:
    fetch_fdw.feature_list({"detail": "x"}, 5)
    check(False, "any other answer stops the run")
except SystemExit:
    check(True, "any other answer stops the run")

sys.exit(1 if failures else 0)
