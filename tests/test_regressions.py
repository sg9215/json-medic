"""Regression tests: pins for every bug found during development.

Each test here corresponds to a real defect discovered while building or
adversarially probing the engine. Never remove one to make a build pass.
"""

import json
import unittest

import medic
from util import (EXIT_CONSENT, EXIT_CRITICAL, EXIT_OK, EXIT_OP,
                   EXIT_REPAIRED, PatientCase, run)


def repair_bytes(content, consent=None):
    if isinstance(content, str):
        content = content.encode("utf-8")
    return medic.plan_and_repair(content, consent or set())


class TestRegressions(PatientCase):

    def test_reg_j10_string_bodies_must_decode_escapes(self):
        # BUG: the first parser returned raw bodies, so value kept literal
        # backslash sequences: 'He said \\"hi\\"' instead of 'He said "hi"'.
        r = repair_bytes(b'{"q": "He said "hi" and left", "n": 2}', {"J10"})
        self.assertEqual(r["value"]["q"], 'He said "hi" and left')

    def test_reg_j10_emit_no_placeholder_corruption(self):
        # BUG: the placeholder dance could corrupt bodies containing
        # control chars; _emit_string is now a single safe pass.
        body = "a\x00E b 'c' \"d\""
        emitted = medic._emit_string(body)
        self.assertEqual(json.loads(emitted), body)

    def test_reg_j06_flip_only_earlier_value_span(self):
        # BUG: duplicate keys flipped ALL scalars including the winner.
        r = repair_bytes(b'{"a": 1, "a": 2}')
        s = r["accounting"].summary()
        self.assertEqual(s["dropped"], 1, s)
        self.assertEqual(r["value"], {"a": 2})

    def test_reg_j06_nested_earlier_value_flips_only_its_scalars(self):
        r = repair_bytes(b'{"a": {"x": 1, "y": 2}, "z": 0, "a": {"x": 9}}')
        s = r["accounting"].summary()
        self.assertEqual(r["value"], {"a": {"x": 9}, "z": 0})
        self.assertEqual(s["dropped"], 2, s)  # only x:1 and y:2

    def test_reg_mismatched_closer_must_not_crash(self):
        # BUG: '{"a": [1,2,}' raised "unexpected rbrace where a value was
        # required" - now classified and treated as J21.
        r = repair_bytes(b'{"a": [1,2,}')
        self.assertEqual(r["value"], {"a": [1, 2]})

    def test_reg_utf16_bom_kept_bom_character(self):
        # BUG: python's utf-16-le decode keeps the BOM char, which then
        # reached the tokenizer as garbage.
        r = repair_bytes('{"a": "caf\u00e9", "b": [1,2]}'.encode("utf-16"))
        self.assertEqual(r["value"], {"a": "caf\u00e9", "b": [1, 2]})

    def test_reg_bom_only_document_is_repaired_not_healthy(self):
        # BUG: a UTF-8-BOM file with valid JSON was judged "healthy" with
        # no output, although the BOM is exactly what breaks consumers.
        path = self.patient(b'\xef\xbb\xbf{"a": 1}')
        res = self.repair(path, "-J")
        self.assertEqual(res.code, EXIT_REPAIRED)
        self.assert_value(str(self.dir / "patient.repaired.json"),
                          {"a": 1})
        self.assert_codes(res, "J00")

    def test_reg_number_like_barewords_not_critical(self):
        # BUG: {"a": 2026-12-01} crashed as malformed number; now quoted
        # verbatim as a J14 bareword.
        r = repair_bytes(b'{"date": 2026-12-01}')
        self.assertEqual(r["value"], {"date": "2026-12-01"})

    def test_reg_truncated_number_at_eof_dropped_not_guessed(self):
        # BUG: "12." used to parse as 12.0, inventing digits that may
        # never have existed (could be a truncated "12.5").
        r = repair_bytes(b'{"a": 1, "b": 12.')
        self.assertEqual(r["value"], {"a": 1})
        s = r["accounting"].summary()
        self.assertEqual(s["drops"][0]["code"], "J12")

    def test_reg_incomplete_number_midfile_normalized(self):
        # "12." NOT at EOF is a plain malformed literal: normalized,
        # not dropped (no truncation evidence).
        r = repair_bytes(b'{"a": 12., "b": 1}')
        self.assertEqual(r["value"]["a"], 12.0)
        self.assertEqual(r["value"]["b"], 1)

    def test_reg_truncated_empty_container_not_fabricated(self):
        # BUG: '{"results": [{"a": 1}, {"b":' kept a fabricated {}.
        r = repair_bytes(b'{"results": [{"a": 1}, {"b":')
        self.assertEqual(r["value"], {"results": [{"a": 1}]})

    def test_reg_strict_loads_rejects_nan_like_python_does_not(self):
        # Python's json.loads silently accepts NaN; the healthy gate must
        # not, otherwise damaged exports sail through unrepaired.
        value, dups = None, []
        try:
            medic.strict_loads('{"a": NaN}')
        except (json.JSONDecodeError, ValueError):
            pass
        else:
            self.fail("strict_loads accepted NaN")

    def test_reg_healthy_gate_detects_duplicate_keys(self):
        # loads() keeps the last value silently; json-medic must route
        # duplicate-key documents through the repair pipeline.
        r = repair_bytes(b'{"a": 1, "a": 2}')
        self.assertEqual(r["verdict"], "repaired")
        self.assertTrue(any(t.code == "J06" for t in r["treatments"]))

    def test_reg_consent_codes_uppercased(self):
        path = self.patient('{"a": 1} garbage $')
        res = self.repair(path, "-o", str(self.dir / "o.json"),
                          "--consent", "j13")
        self.assertEqual(res.code, EXIT_REPAIRED)

    def test_reg_jsonl_quarantine_line_numbers_accurate(self):
        path = self.patient('{"ok": 1}\n{\n[3]\n', "q.jsonl")
        res = run("salvage", path, "-J")
        report = res.json()
        quarantined = [entry["line"]
                       for entry in report["quarantine"]["lines"]]
        self.assertEqual(quarantined, [2])

    def test_reg_report_positions_are_numbers(self):
        path = self.patient('{a: [1,2,}')
        res = self.repair(path, "-J")
        for t in res.json()["treatments"]:
            self.assertIsInstance(t["line"], int)
            self.assertIsInstance(t["col"], int)

    def test_reg_fence_without_language_tag(self):
        r = repair_bytes('```\n{"a": 1, "b": [2}\n```')
        self.assertEqual(r["value"], {"a": 1, "b": [2]})

    def test_reg_salvage_kept_count_excludes_repaired(self):
        # kept = lines that passed strict parsing untouched
        path = self.patient('{"ok": 1}\n[1,2,]\n', "c.jsonl")
        res = run("salvage", path, "-J")
        report = res.json()
        self.assertEqual(report["lines"]["kept"], 1)
        self.assertEqual(report["lines"]["repaired"], 1)

    def test_reg_single_top_level_number_with_tail(self):
        # top-level scalars plus trailing garbage must not misparse
        r = repair_bytes(b'42 trailing', {"J13"})
        self.assertEqual(r["value"], 42)

    def test_reg_object_closed_by_bracket(self):
        r = repair_bytes(b'{"a": 1]')
        self.assertEqual(r["value"], {"a": 1})

    def test_reg_double_comma_treated_as_trailing(self):
        r = repair_bytes(b'{"a": 1,, "b": 2}')
        self.assertEqual(r["value"], {"a": 1, "b": 2})

    def test_reg_whitespace_around_document(self):
        r = repair_bytes('\n\n   {"a": 1}   \n')
        self.assertEqual(r["verdict"], "healthy")


if __name__ == "__main__":
    unittest.main()
