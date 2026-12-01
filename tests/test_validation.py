"""Validation tests: CLI behavior, path policy, exit codes, reports."""

import json
import os
import unittest

import medic
from util import (EXIT_CONSENT, EXIT_CRITICAL, EXIT_OK, EXIT_OP,
                   EXIT_REPAIRED, PatientCase, run)


class TestTriageCommand(PatientCase):

    def test_triage_healthy(self):
        path = self.patient('{"a": 1}')
        res = self.triage(path, "-J")
        self.assertEqual(res.code, EXIT_OK)
        self.assertEqual(res.json()["verdict"], "healthy")

    def test_triage_repairable_lists_plan(self):
        path = self.patient('{"a": [1,2,}')
        res = self.triage(path, "-J")
        self.assertEqual(res.code, EXIT_REPAIRED)
        report = res.json()
        self.assertEqual(report["verdict"], "repairable")
        self.assertTrue(report["treatments"])
        self.assertFalse(self.exists("patient.repaired.json"))

    def test_triage_consent_required(self):
        path = self.patient('{"a": 1} garbage $$')
        res = self.triage(path, "-J")
        self.assertEqual(res.code, EXIT_CONSENT)
        report = res.json()
        self.assertEqual(report["verdict"], "consent-required")
        self.assertEqual(report["pending_treatments"]
                         ["consent_required"], ["J13"])

    def test_triage_critical(self):
        path = self.patient("not json at all @@")
        res = self.triage(path, "-J")
        self.assertEqual(res.code, EXIT_CRITICAL)
        self.assertEqual(res.json()["verdict"], "critical")

    def test_triage_missing_file(self):
        res = self.triage(str(self.dir / "nope.json"))
        self.assertEqual(res.code, EXIT_OP)
        self.assertIn("cannot read", res.err)


class TestRepairCommand(PatientCase):

    def test_repair_writes_output_and_report(self):
        path = self.patient('{"a": [1,2,}')
        res = self.repair(path)
        self.assertEqual(res.code, EXIT_REPAIRED)
        self.assert_value(str(self.dir / "patient.repaired.json"),
                          {"a": [1, 2]})
        report = json.loads(self.read("patient.repaired.report.json"))
        self.assertEqual(report["schema"], "json-medic/report@v1")
        self.assertEqual(report["verdict"], "repaired")
        self.assertTrue(report["output"]["validates_strictly"])

    def test_repair_healthy_writes_nothing(self):
        path = self.patient('{"a": 1}')
        res = self.repair(path)
        self.assertEqual(res.code, EXIT_OK)
        self.assertFalse(self.exists("patient.repaired.json"))

    def test_repair_custom_output_and_report_paths(self):
        path = self.patient('{"a": [1,2,}')
        res = self.repair(path, "-o", str(self.dir / "fixed.json"),
                          "--report", str(self.dir / "rep.json"))
        self.assertEqual(res.code, EXIT_REPAIRED)
        self.assert_value(str(self.dir / "fixed.json"), {"a": [1, 2]})
        self.assertTrue(self.exists("rep.json"))

    def test_repair_consent_flow_then_success(self):
        path = self.patient('{"a": 1} garbage $$')
        res = self.repair(path, "-o", str(self.dir / "o.json"))
        self.assertEqual(res.code, EXIT_CONSENT)
        self.assertFalse(self.exists("o.json"))
        res = self.repair(path, "-o", str(self.dir / "o.json"),
                          "--consent", "J13")
        self.assertEqual(res.code, EXIT_REPAIRED)
        self.assert_value(str(self.dir / "o.json"), {"a": 1})

    def test_repair_j10_j13_multi_consent(self):
        path = self.patient('{"q": "say "what" ok"} trailing $')
        res = self.repair(path, "-o", str(self.dir / "o.json"), "-J")
        self.assertEqual(res.code, EXIT_CONSENT)
        pending = res.json()["pending_treatments"]["consent_required"]
        self.assertEqual(sorted(pending), ["J10", "J13"])
        res = self.repair(path, "-o", str(self.dir / "o.json"),
                          "--consent", "J10,J13")
        self.assertEqual(res.code, EXIT_REPAIRED)
        self.assert_value(str(self.dir / "o.json"),
                          {"q": 'say "what" ok'})

    def test_dry_run_writes_nothing(self):
        path = self.patient('{"a": [1,2,}')
        res = self.repair(path, "-o", str(self.dir / "o.json"),
                          "--report", str(self.dir / "r.json"),
                          "--dry-run", "-J")
        self.assertEqual(res.code, EXIT_REPAIRED)
        self.assertFalse(self.exists("o.json"))
        self.assertFalse(self.exists("r.json"))
        self.assertEqual(res.json()["verdict"], "dry-run")

    def test_unknown_consent_code_rejected(self):
        path = self.patient('{"a": [1,2,}')
        res = self.repair(path, "--consent", "Z99")
        self.assertEqual(res.code, EXIT_OP)
        self.assertIn("unknown consent code", res.err)

    def test_report_only_written_on_consent_when_explicit(self):
        path = self.patient('{"a": 1} garbage $$')
        res = self.repair(path, "-o", str(self.dir / "o.json"),
                          "--report", str(self.dir / "plan.json"))
        # exit 4 but the explicit plan report IS written
        self.assertEqual(res.code, EXIT_CONSENT)
        self.assertTrue(self.exists("plan.json"))
        self.assertFalse(self.exists("o.json"))

    def test_repair_critical_no_output(self):
        path = self.patient("")
        res = self.repair(path, "-o", str(self.dir / "o.json"))
        self.assertEqual(res.code, EXIT_CRITICAL)
        self.assertFalse(self.exists("o.json"))
        self.assertIn("[J17]", res.err)

    def test_repair_suggests_jsonl(self):
        path = self.patient('{"a": 1}\n{"b": 2}')
        res = self.repair(path, "-o", str(self.dir / "o.json"))
        self.assertEqual(res.code, EXIT_CRITICAL)
        self.assertIn("jsonl", res.out + res.err)


class TestAuditCommand(PatientCase):

    def repaired(self):
        path = self.patient('{"a": [1,2,}')
        res = self.repair(path, "-o", str(self.dir / "o.json"),
                          "--report", str(self.dir / "r.json"))
        self.assertEqual(res.code, EXIT_REPAIRED)
        return str(self.dir / "o.json"), str(self.dir / "r.json")

    def test_audit_passes_on_fresh_repair(self):
        out, rep = self.repaired()
        res = run("audit", out, rep)
        self.assertEqual(res.code, EXIT_OK)
        self.assertIn("AUDIT PASS", res.out)

    def test_audit_fails_on_tampered_output(self):
        out, rep = self.repaired()
        with open(out, "a", encoding="utf-8") as fh:
            fh.write('{"sneaky": true}')
        res = run("audit", out, rep)
        self.assertEqual(res.code, EXIT_CRITICAL)
        self.assertIn("sha256", res.out)

    def test_audit_fails_on_broken_output(self):
        out, rep = self.repaired()
        with open(out, "w", encoding="utf-8") as fh:
            fh.write('{"a": [1,2,')
        res = run("audit", out, rep)
        self.assertEqual(res.code, EXIT_CRITICAL)

    def test_audit_rejects_tampered_accounting(self):
        out, rep = self.repaired()
        with open(rep, encoding="utf-8") as fh:
            report = json.load(fh)
        report["accounting"]["kept"] += 5
        with open(rep, "w", encoding="utf-8") as fh:
            json.dump(report, fh)
        res = run("audit", out, rep)
        self.assertEqual(res.code, EXIT_CRITICAL)
        self.assertIn("accounting does not balance", res.out)

    def test_audit_rejects_wrong_schema(self):
        out, rep = self.repaired()
        with open(rep, encoding="utf-8") as fh:
            report = json.load(fh)
        report["schema"] = "evil/report@v9"
        with open(rep, "w", encoding="utf-8") as fh:
            json.dump(report, fh)
        res = run("audit", out, rep)
        self.assertEqual(res.code, EXIT_CRITICAL)
        self.assertIn("schema", res.out)

    def test_audit_jsonl_format(self):
        path = self.patient('{"a": 1}\n{"b":\n', "l.jsonl")
        res = run("salvage", path, "-o", str(self.dir / "l.out.jsonl"))
        self.assertEqual(res.code, EXIT_REPAIRED)
        res = run("audit", str(self.dir / "l.out.jsonl"),
                  str(self.dir / "l.out.report.json"))
        self.assertEqual(res.code, EXIT_OK)


class TestPathPolicy(PatientCase):

    def test_refuse_output_is_patient(self):
        path = self.patient('{"a": [1,2,}')
        res = self.repair(path, "-o", path)
        self.assertEqual(res.code, EXIT_OP)
        self.assertIn("IS the patient", res.err)
        # original bytes untouched
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), b'{"a": [1,2,}')

    def test_refuse_output_symlink_to_patient(self):
        path = self.patient('{"a": [1,2,}')
        link = self.dir / "link.json"
        os.symlink(path, link)
        res = self.repair(path, "-o", str(link))
        self.assertEqual(res.code, EXIT_OP)
        self.assertIn("IS the patient", res.err)

    def test_refuse_report_is_patient(self):
        path = self.patient('{"a": [1,2,}')
        res = self.repair(path, "--report", path)
        self.assertEqual(res.code, EXIT_OP)

    def test_refuse_existing_output_without_force(self):
        path = self.patient('{"a": [1,2,}')
        out = self.dir / "out.json"
        out.write_text("PRECIOUS")
        res = self.repair(path, "-o", str(out))
        self.assertEqual(res.code, EXIT_OP)
        self.assertEqual(out.read_text(), "PRECIOUS")

    def test_force_overwrites_existing_output(self):
        path = self.patient('{"a": [1,2,}')
        out = self.dir / "out.json"
        out.write_text("old")
        res = self.repair(path, "-o", str(out), "--force")
        self.assertEqual(res.code, EXIT_REPAIRED)
        self.assert_value(str(out), {"a": [1, 2]})

    def test_refuse_output_in_missing_directory(self):
        path = self.patient('{"a": [1,2,}')
        res = self.repair(path, "-o", str(self.dir / "no" / "such" / "o.json"))
        self.assertEqual(res.code, EXIT_OP)
        self.assertIn("parent directory", res.err)

    def test_refuse_output_is_directory(self):
        path = self.patient('{"a": [1,2,}')
        res = self.repair(path, "-o", str(self.dir))
        self.assertEqual(res.code, EXIT_OP)
        self.assertIn("is a directory", res.err)


class TestLimitsAndMalformed(PatientCase):

    def test_size_cap(self):
        path = self.patient("[" + ",".join(["1"] * 500) + "]")
        res = self.triage(path, "--max-bytes", "100")
        self.assertEqual(res.code, EXIT_OP)
        self.assertIn("cap", res.err)

    def test_max_bytes_hard_ceiling(self):
        path = self.patient("[1,2]")
        res = self.triage(path, "--max-bytes", str(medic.HARD_MAX_BYTES + 1))
        self.assertEqual(res.code, EXIT_OP)

    def test_max_bytes_zero_rejected(self):
        path = self.patient("[1,2]")
        res = self.triage(path, "--max-bytes", "0")
        self.assertEqual(res.code, EXIT_OP)

    def test_binary_signature_rejected(self):
        path = self.patient(b"\x89PNG\r\n\x1a\n####", "p.png")
        res = self.triage(path)
        self.assertEqual(res.code, EXIT_CRITICAL)

    def test_nul_bytes_rejected(self):
        path = self.patient(b'{"a": 1}\x00{"b": 2}')
        res = self.triage(path)
        self.assertEqual(res.code, EXIT_CRITICAL)

    def test_empty_file_critical(self):
        path = self.patient("", "empty.json")
        res = self.triage(path)
        self.assertEqual(res.code, EXIT_CRITICAL)
        self.assertIn("[J17]", res.err)

    def test_plain_prose_critical(self):
        path = self.patient("hello, I am not a JSON file at all")
        res = self.triage(path)
        self.assertEqual(res.code, EXIT_CRITICAL)

    def test_directory_as_patient(self):
        res = self.triage(str(self.dir))
        self.assertEqual(res.code, EXIT_OP)

    def test_very_long_string_bounded_but_complete(self):
        # long but under the byte cap: repaired, value preserved
        big = "x" * 100000
        path = self.patient('{"a": "' + big + '"')
        res = self.repair(path, "-o", str(self.dir / "o.json"))
        self.assertEqual(res.code, EXIT_REPAIRED)
        with open(self.dir / "o.json", encoding="utf-8") as fh:
            self.assertEqual(json.load(fh), {"a": big})


class TestExitCodes(unittest.TestCase):

    def test_documented_exit_codes(self):
        self.assertEqual((medic.EXIT_OK, medic.EXIT_OP, medic.EXIT_REPAIRED,
                          medic.EXIT_CRITICAL, medic.EXIT_CONSENT),
                         (0, 1, 2, 3, 4))

    def test_selfcheck_green(self):
        self.assertEqual(medic.selfcheck(), 0)


if __name__ == "__main__":
    unittest.main()
