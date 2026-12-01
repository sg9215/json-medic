"""Shared test harness: run the medic CLI in-process with temp patients."""

import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1] / "medic.py"

sys.path.insert(0, str(ENGINE.parent))

import medic  # noqa: E402

EXIT_OK = medic.EXIT_OK
EXIT_OP = medic.EXIT_OP
EXIT_REPAIRED = medic.EXIT_REPAIRED
EXIT_CRITICAL = medic.EXIT_CRITICAL
EXIT_CONSENT = medic.EXIT_CONSENT


class Result:
    def __init__(self, code, out, err):
        self.code = code
        self.out = out
        self.err = err

    def json(self):
        return json.loads(self.out)


def run(*args):
    """Run medic.main(argv) in-process and capture everything."""
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            code = medic.main(list(args))
    except SystemExit as exc:  # argparse failures
        code = exc.code if isinstance(exc.code, int) else 1
    return Result(code, out.getvalue(), err.getvalue())


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


class PatientCase(unittest.TestCase):
    """A test case with its own scratch directory and patient factory."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="json-medic-test-")
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def patient(self, content, name="patient.json"):
        """Write a patient file. *content*: str or bytes."""
        path = self.dir / name
        if isinstance(content, str):
            content = content.encode("utf-8")
        path.write_bytes(content)
        return str(path)

    def read(self, name):
        return (self.dir / name).read_text(encoding="utf-8")

    def exists(self, name):
        return (self.dir / name).exists()

    def repair(self, path, *args, **kw):
        args = ("repair", path) + tuple(args)
        return run(*args, **kw)

    def triage(self, path, *args, **kw):
        args = ("triage", path) + tuple(args)
        return run(*args, **kw)

    def assert_codes(self, result, *codes):
        """Every listed defect code appears in the machine report."""
        report = result.json()
        found = {d["code"] for d in report["diagnosis"]["defects"]}
        for code in codes:
            self.assertIn(code, found,
                          f"expected {code} in {sorted(found)}")

    def assert_value(self, path, expected):
        with open(path, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh), expected)
