"""Engine tests: every defect family repaired, honest refusals verified."""

import json
import unittest

import medic
from util import (EXIT_CONSENT, EXIT_CRITICAL, EXIT_OK, EXIT_REPAIRED,
                  PatientCase, run)


def repair_bytes(content, consent=None):
    """In-process pipeline on raw bytes; returns plan_and_repair dict."""
    if isinstance(content, str):
        content = content.encode("utf-8")
    return medic.plan_and_repair(content, consent or set())


class TestHealthy(PatientCase):

    def test_healthy_passthrough(self):
        r = repair_bytes('{"a": [1, 2.5, true, false, null, "\\u00e9"]}')
        self.assertEqual(r["verdict"], "healthy")
        self.assertEqual(r["value"]["a"][5], "\u00e9")
        self.assertEqual(r["treatments"], [])

    def test_healthy_empty_containers(self):
        r = repair_bytes('{"a": {}, "b": []}')
        self.assertEqual(r["verdict"], "healthy")
        self.assertEqual(r["value"], {"a": {}, "b": []})

    def test_healthy_idempotent_output(self):
        # a repaired file must be judged healthy - repair is idempotent
        path = self.patient('{"a": [1,2,')
        res = self.repair(path, "-o", str(self.dir / "out.json"))
        self.assertEqual(res.code, EXIT_REPAIRED)
        res2 = self.repair(str(self.dir / "out.json"),
                           "-o", str(self.dir / "out2.json"))
        self.assertEqual(res2.code, EXIT_OK)
        self.assertFalse(self.exists("out2.json"))


class TestStringDefects(PatientCase):

    def test_j01_unquoted_key(self):
        r = repair_bytes('{name: "medic", "ok": 1}')
        self.assertEqual(r["value"], {"name": "medic", "ok": 1})
        self.assertTrue(any(t.code == "J01" for t in r["treatments"]))

    def test_j01_numeric_key(self):
        r = repair_bytes('{1: "a", 2: "b"}')
        self.assertEqual(r["value"], {"1": "a", "2": "b"})

    def test_j03_single_quotes(self):
        r = repair_bytes("{'a': 'b', 'c': 3}")
        self.assertEqual(r["value"], {"a": "b", "c": 3})
        self.assertEqual(medic.Diagnosis().found, {})  # sanity
        self.assertTrue(sum(1 for t in r["treatments"]
                            if t.code == "J03") >= 3)

    def test_j03_smart_quotes(self):
        r = repair_bytes('{"note": "victory", "tag": "ok"}'
                         .replace('"victory"', "\u201cvictory\u201d")
                         .replace('"ok"', "\u2018ok\u2019"))
        self.assertEqual(r["value"], {"note": "victory", "tag": "ok"})

    def test_j04_line_and_block_comments(self):
        r = repair_bytes(
            "// header\n{\n  /* block\n     comment */\n  \"a\": 1 # trailing\n}")
        self.assertEqual(r["value"], {"a": 1})
        self.assertEqual(
            sum(1 for t in r["treatments"] if t.code == "J04"), 3)

    def test_j09_raw_control_chars_in_string(self):
        r = repair_bytes('{"log": "line1\nline2\tend"}')
        self.assertEqual(r["value"]["log"], "line1\nline2\tend")
        self.assertTrue(any(t.code == "J09" for t in r["treatments"]))

    def test_j10_inner_quotes_need_consent(self):
        src = b'{"q": "He said "hi" and left", "n": 2}'
        with self.assertRaises(medic.ConsentRequired) as ctx:
            repair_bytes(src)
        self.assertEqual({d.code for d in ctx.exception.blockers}, {"J10"})

    def test_j10_consented_repair_preserves_value(self):
        src = b'{"q": "He said "hi" and left", "n": 2}'
        r = repair_bytes(src, {"J10"})
        self.assertEqual(r["value"],
                         {"q": 'He said "hi" and left', "n": 2})

    def test_j11_unterminated_string(self):
        r = repair_bytes('{"a": "unterminated')
        self.assertEqual(r["value"], {"a": "unterminated"})
        self.assertTrue(any(t.code == "J11" for t in r["treatments"]))

    def test_valid_escapes_pass_through_untouched(self):
        r = repair_bytes(r'{"a": "tab\tquote\"slash\\uni\u00e9nl\n"}')
        self.assertEqual(r["value"]["a"],
                         'tab\tquote"slash\\uni\u00e9nl\n')
        self.assertTrue(
            all(t.code not in ("J03", "J09", "J10", "J11")
                for t in r["treatments"]))

    def test_invalid_escape_keeps_backslash_as_data(self):
        r = repair_bytes(r'{"a": "C:\xtemp\qnew"}')
        self.assertEqual(r["value"]["a"], "C:\\xtemp\\qnew"
                         .replace("\\\\", chr(92)))
        self.assertEqual(r["value"]["a"], "C:" + chr(92) + "xtemp"
                         + chr(92) + "qnew")


class TestNumberDefects(PatientCase):

    def test_j05_nan_to_null(self):
        r = repair_bytes('{"a": NaN, "b": Infinity, "c": -Infinity}')
        self.assertEqual(r["value"], {"a": None, "b": None, "c": None})
        self.assertTrue(all(t.value_affecting for t in r["treatments"]))
        s = r["accounting"].summary()
        self.assertEqual(s["normalized"], 3)

    def test_j05_python_would_silently_accept_nan(self):
        # strict_loads must REJECT what json.loads would accept silently
        with self.assertRaises((json.JSONDecodeError, ValueError)):
            medic.strict_loads('{"a": NaN}')

    def test_j15_hex_and_leading_zeros(self):
        r = repair_bytes('{"flags": 0x1F, "zip": 007, "plus": +5}')
        self.assertEqual(r["value"], {"flags": 31, "zip": 7, "plus": 5})
        self.assertEqual(
            sum(1 for t in r["treatments"] if t.code == "J15"), 3)

    def test_j15_valid_numbers_untouched(self):
        r = repair_bytes('{"a": 1e5, "b": -0.5, "c": 0, "d": 123}')
        self.assertEqual(r["value"], {"a": 100000.0, "b": -0.5,
                                     "c": 0, "d": 123})
        self.assertFalse([t for t in r["treatments"] if t.code == "J15"])

    def test_j14_bareword_and_number_like_values(self):
        r = repair_bytes('{"status": ok, "date": 2026-12-01, "weird": 1.2.3}')
        self.assertEqual(r["value"], {"status": "ok", "date": "2026-12-01",
                                      "weird": "1.2.3"})

    def test_j12_truncated_number_at_eof_dropped(self):
        r = repair_bytes('{"a": 1, "b": 12.')
        self.assertEqual(r["value"], {"a": 1})
        s = r["accounting"].summary()
        self.assertEqual(s["dropped"], 1)
        self.assertEqual(s["drops"][0]["code"], "J12")


class TestStructuralDefects(PatientCase):

    def test_j02_trailing_commas(self):
        r = repair_bytes('{"a": 1, "b": [1, 2,],}')
        self.assertEqual(r["value"], {"a": 1, "b": [1, 2]})
        self.assertEqual(
            sum(1 for t in r["treatments"] if t.code == "J02"), 2)

    def test_j07_missing_colon(self):
        r = repair_bytes('{"a" 1, "b" [2]}')
        self.assertEqual(r["value"], {"a": 1, "b": [2]})
        self.assertEqual(
            sum(1 for t in r["treatments"] if t.code == "J07"), 2)

    def test_j08_missing_comma_array_and_object(self):
        r = repair_bytes('{"a": [1 2] "b": 3}')
        self.assertEqual(r["value"], {"a": [1, 2], "b": 3})
        self.assertEqual(
            sum(1 for t in r["treatments"] if t.code == "J08"), 2)

    def test_j06_duplicate_key_keep_last_with_accounting(self):
        r = repair_bytes('{"a": 1, "b": 2, "a": 3}')
        self.assertEqual(r["value"], {"a": 3, "b": 2})
        s = r["accounting"].summary()
        self.assertEqual(s["scalars_discovered"], 3)
        self.assertEqual(s["dropped"], 1)   # the earlier scalar 1
        self.assertEqual(s["kept"], 2)      # 2 and 3
        self.assertTrue(s["balanced"])

    def test_j06_duplicate_container_value_drops_all_its_scalars(self):
        r = repair_bytes('{"a": {"x": 1, "y": 2}, "a": {"x": 9}}')
        self.assertEqual(r["value"], {"a": {"x": 9}})
        s = r["accounting"].summary()
        self.assertEqual(s["dropped"], 2)  # x:1 and y:2 from the loser

    def test_j12_truncated_mid_value(self):
        r = repair_bytes('{"results": [{"id": 1}, {"id":')
        self.assertEqual(r["value"], {"results": [{"id": 1}]})

    def test_j12_truncated_dangling_key(self):
        r = repair_bytes('{"a": 1, "b"')
        self.assertEqual(r["value"], {"a": 1})

    def test_j12_no_fabricated_empty_containers(self):
        # the second element never completed: it must not survive as {}
        r = repair_bytes('{"results": [{"a": 1}, {"b":')
        self.assertEqual(r["value"], {"results": [{"a": 1}]})

    def test_j13_trailing_garbage_needs_consent(self):
        with self.assertRaises(medic.ConsentRequired) as ctx:
            repair_bytes('{"a": 1} trailing garbage !!')
        self.assertEqual({d.code for d in ctx.exception.blockers}, {"J13"})

    def test_j13_consented_cut_accounts_dropped_scalars(self):
        r = repair_bytes('{"a": 1} trailing 42 !!', {"J13"})
        self.assertEqual(r["value"], {"a": 1})
        s = r["accounting"].summary()
        self.assertEqual(s["dropped"], 1)   # the number 42 in the tail
        self.assertTrue(any(t.code == "J13" and t.value_affecting
                            for t in r["treatments"]))

    def test_j10_candidates_in_garbage_tail_merge_into_gate(self):
        # when even the value-lookahead policy cannot bound the tail's
        # string cleanly, J10 and J13 must surface together in one gate
        with self.assertRaises(medic.ConsentRequired) as ctx:
            repair_bytes('{"a": 1} junk "say "hi" 42"')
        self.assertEqual({d.code for d in ctx.exception.blockers},
                         {"J10", "J13"})
        r = repair_bytes('{"a": 1} junk "say "hi" 42"', {"J10", "J13"})
        self.assertEqual(r["value"], {"a": 1})

    def test_j10_resolved_by_value_lookahead_leaves_gate_clean(self):
        # a tail string the value-lookahead policy CAN bound cleanly
        # ("lost" ends before the number 42) needs no J10 consent at all
        with self.assertRaises(medic.ConsentRequired) as ctx:
            repair_bytes('{"a": 1} junk "lost" 42')
        self.assertEqual({d.code for d in ctx.exception.blockers},
                         {"J13"})
        r = repair_bytes('{"a": 1} junk "lost" 42', {"J13"})
        self.assertEqual(r["value"], {"a": 1})
        # both tail scalars accounted as dropped under the clean reading
        self.assertEqual(r["accounting"].summary()["dropped"], 2)

    def test_j16_missing_value_needs_consent(self):
        with self.assertRaises(medic.ConsentRequired) as ctx:
            repair_bytes('{"a": , "b": 1}')
        self.assertEqual({d.code for d in ctx.exception.blockers}, {"J16"})

    def test_j16_consented_pair_drop(self):
        r = repair_bytes('{"a": , "b": 1}', {"J16"})
        self.assertEqual(r["value"], {"b": 1})

    def test_j17_empty_document_refused(self):
        for content in (b"", b"   \n\t  "):
            with self.assertRaises(medic.CriticalDamage) as ctx:
                repair_bytes(content)
            self.assertEqual(ctx.exception.code, "J17")

    def test_j18_garbage_byte_refused(self):
        # NB: '#' is treated as a comment; use bytes that are not bareword,
        # not comment, not structural - pure garbage
        with self.assertRaises(medic.CriticalDamage) as ctx:
            repair_bytes('{"a": 1 \u00a7\u00a7\u00a7 2}')
        self.assertEqual(ctx.exception.code, "J18")

    def test_j19_concatenated_documents_refused(self):
        with self.assertRaises(medic.CriticalDamage) as ctx:
            repair_bytes('{"a": 1} {"b": 2}')
        self.assertEqual(ctx.exception.code, "J19")

    def test_j21_mismatched_closers(self):
        r = repair_bytes('{"a": [1,2,}')
        self.assertEqual(r["value"], {"a": [1, 2]})
        self.assertTrue(any(t.code == "J21" for t in r["treatments"]))

    def test_j22_code_fence_wrapper(self):
        r = repair_bytes('```json\n{"a": 1, "b": [2}\n```')
        self.assertEqual(r["value"], {"a": 1, "b": [2]})
        self.assertTrue(any(t.code == "J22" for t in r["treatments"]))

    def test_j22_fence_without_closer_refused(self):
        # opening fence but no closing fence: nothing is guessed
        with self.assertRaises(medic.CriticalDamage):
            repair_bytes('```json\n{"a": 1}')


class TestEncoding(PatientCase):

    def test_utf8_bom(self):
        r = repair_bytes(b'\xef\xbb\xbf{"a": 1}')
        self.assertEqual(r["verdict"], "repaired")
        self.assertEqual(r["value"], {"a": 1})
        self.assertTrue(any(t.code == "J00" for t in r["treatments"]))

    def test_utf16_le_bom(self):
        r = repair_bytes('{"a": "caf\u00e9", "b": [1,2]}'.encode("utf-16"))
        self.assertEqual(r["value"], {"a": "caf\u00e9", "b": [1, 2]})

    def test_utf16_with_bom(self):
        r = repair_bytes('{"a": "caf\u00e9"}'.encode("utf-16"))
        self.assertEqual(r["value"], {"a": "caf\u00e9"})
        self.assertIn(r["encoding"], ("utf-16-le", "utf-16"))

    def test_latin1_needs_consent(self):
        raw = "caf\u00e9".encode("latin-1")  # invalid as UTF-8
        with self.assertRaises(medic.ConsentRequired) as ctx:
            repair_bytes(raw)
        self.assertEqual({d.code for d in ctx.exception.blockers}, {"J00"})

    def test_latin1_consented(self):
        r = repair_bytes("caf\u00e9".encode("latin-1"), {"J00"})
        self.assertEqual(r["value"], "caf\u00e9")


class TestCompoundRealWorld(PatientCase):

    def test_truncated_llm_output(self):
        src = ('{"model": "gpt-x", "choices": [{"text": "hi", '
               '"p": 0.5}, {"text": "cut off mid str')
        r = repair_bytes(src)
        self.assertEqual(r["value"]["model"], "gpt-x")
        self.assertEqual(r["value"]["choices"][0],
                         {"text": "hi", "p": 0.5})
        s = r["accounting"].summary()
        self.assertTrue(s["balanced"])

    def test_python_dict_pasted_as_json(self):
        src = "# config\n{'name': 'medic', 'level': 5, 'tags': ['a', 'b'],}"
        r = repair_bytes(src)
        self.assertEqual(r["value"], {"name": "medic", "level": 5,
                                      "tags": ["a", "b"]})

    def test_pandas_export(self):
        # json.dumps(df, allow_nan default) emits NaN + trailing commas in
        # some writers; classic pandas round-trip damage
        src = ('{"rows": [{"a": 1, "b": NaN}, {"a": 2, "b": Infinity}]}')
        r = repair_bytes(src)
        self.assertEqual(r["value"], {"rows": [
            {"a": 1, "b": None}, {"a": 2, "b": None}]})

    def test_accounting_balances_on_mixed_damage(self):
        src = ('{"keep": 1, "nan": NaN, "list": [1, 2, '
               '{"deep": [true, null')
        r = repair_bytes(src)
        s = r["accounting"].summary()
        self.assertTrue(s["balanced"])
        self.assertEqual(
            s["scalars_discovered"],
            s["kept"] + s["normalized"] + s["dropped"])

    def test_deep_nesting_bounded(self):
        with self.assertRaises(medic.CriticalDamage) as ctx:
            repair_bytes("[" * (medic.MAX_DEPTH + 10))
        self.assertEqual(ctx.exception.code, "J18")


class TestJSONLSalvage(PatientCase):

    def test_salvage_keeps_repairs_quarantines(self):
        path = self.patient(
            '{"ok": 1}\n{"bad": }\n\n[1, 2,]\n{"x": NaN}\n', "log.jsonl")
        res = run("salvage", path, "-o", str(self.dir / "out.jsonl"))
        self.assertEqual(res.code, EXIT_REPAIRED)
        lines = [json.loads(ln) for ln in
                 self.read("out.jsonl").splitlines()]
        self.assertEqual(lines, [{"ok": 1}, [1, 2], {"x": None}])
        self.assertEqual(self.read("out.quarantine.jsonl").strip(),
                         '{"bad": }')

    def test_salvage_blank_lines_counted(self):
        path = self.patient("\n\n{\"a\": 1}\n\n", "b.jsonl")
        res = run("salvage", path, "-J")
        report = res.json()
        self.assertEqual(report["lines"]["blank_dropped"], 3)
        self.assertEqual(report["lines"]["kept"], 1)

    def test_salvage_risky_lines_quarantined_not_guessed(self):
        # J13 tail-of-line needs risk consent; salvage only auto-applies SAFE
        path = self.patient('{"a": 1} GARBAGE$$\n{"b": 2}\n', "r.jsonl")
        res = run("salvage", path)
        self.assertEqual(res.code, EXIT_REPAIRED)
        lines = [json.loads(ln)
                 for ln in self.read("r.repaired.jsonl").splitlines()]
        self.assertEqual(lines, [{"b": 2}])
        self.assertIn("GARBAGE",
                      self.read("r.repaired.quarantine.jsonl"))

    def test_repair_format_jsonl_flag(self):
        path = self.patient('{"a": 1}\n{"b"\n', "m.jsonl")
        res = self.repair(path, "--format", "jsonl", "-o",
                          str(self.dir / "m.jsonl.out"))
        self.assertEqual(res.code, EXIT_REPAIRED)


class TestPipelineInternals(PatientCase):

    def test_strict_loads_flags_duplicates(self):
        value, dups = medic.strict_loads('{"a": 1, "a": 2}')
        self.assertEqual(dups, ["a"])
        self.assertEqual(value, {"a": 2})

    def test_strict_loads_rejects_nan(self):
        with self.assertRaises((json.JSONDecodeError, ValueError)):
            medic.strict_loads('{"a": NaN}')

    def test_preview_is_escaped_and_capped(self):
        raw = 'line\nbreak "quote" ' + "A" * 500
        p = medic.preview(raw)
        self.assertIn("\\n", p)
        self.assertIn('\\"', p)
        self.assertLessEqual(len(p), medic.MAX_PREVIEW * 6)
        self.assertIn("...", p)

    def test_suggest_jsonl_note(self):
        note = medic.suggest_jsonl_note(b'{"a": 1}\n{"b": 2}')
        self.assertIsNotNone(note)
        self.assertIsNone(medic.suggest_jsonl_note(b'{"a": 1} broken'))


if __name__ == "__main__":
    unittest.main()
