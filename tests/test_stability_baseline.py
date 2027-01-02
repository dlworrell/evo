#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Donovan Worrell and Just a Geek LLC
# SPDX-License-Identifier: Apache-2.0
"""Tests for the compatibility classes and the release-archive inventory (EVO-005)."""

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import stability_baseline as stability  # noqa: E402

RECORDED = stability.load(stability.ROOT / stability.BASELINE)


class Compare(unittest.TestCase):
    def setUp(self):
        self.old, self.new = copy.deepcopy(RECORDED), copy.deepcopy(RECORDED)

    def level(self, surface="core"):
        report, _ = stability.compare(self.old, self.new)
        return next(line.rsplit(": ", 1)[1] for line in report if line.startswith(surface + " "))

    def failures(self):
        return stability.compare(self.old, self.new)[1]

    def versions(self, surface, old, new):
        self.old[surface]["version"], self.new[surface]["version"] = old, new

    def test_no_change_needs_no_version_step(self):
        self.assertEqual(self.level(), "none")
        self.assertEqual(self.failures(), [])

    def test_a_version_may_not_go_back(self):
        self.versions("product", "1.2.0", "1.1.9")
        self.assertEqual(len(self.failures()), 1)

    def test_appended_field_is_additive(self):
        fields = self.new["core"]["structs"]["evo_config"]["fields"]
        fields.append({"name": "extra", "type": "size_t", "offset": 9999})
        self.assertEqual(self.level(), "additive")
        self.versions("core", "1.0.0", "1.0.1")
        self.assertEqual(len(self.failures()), 1)
        self.versions("core", "1.0.0", "1.1.0")
        self.assertEqual(self.failures(), [])

    def test_inserted_reordered_and_retyped_fields_break(self):
        original = self.new["core"]["structs"]["evo_config"]["fields"]
        changed = {"name": original[0]["name"], "type": "float", "offset": 0}
        for fields in ([dict(changed, name="extra"), *original], [*reversed(original)],
                       original[:-1], [changed, *original[1:]]):
            self.new["core"]["structs"]["evo_config"]["fields"] = fields
            self.assertEqual(self.level(), "breaking")

    def test_layout_only_change_breaks(self):
        for key in ("size", "alignment", "offset"):
            self.new = copy.deepcopy(RECORDED)
            struct = self.new["core"]["structs"]["evo_config"]
            (struct["fields"][-1] if key == "offset" else struct)[key] += 8
            self.assertEqual(self.level(), "breaking", key)

    def test_function_callback_macro_and_enum_changes_break(self):
        for table in ("functions", "callbacks", "macros"):
            new = copy.deepcopy(RECORDED)
            new["core"][table][next(iter(new["core"][table]))] = "changed"
            self.new = new
            self.assertEqual(self.level(), "breaking", table)
        self.new = copy.deepcopy(RECORDED)
        self.new["core"]["enums"]["evo_status"]["EVO_SUCCESS"] = 7
        self.assertEqual(self.level(), "breaking")
        self.new = copy.deepcopy(RECORDED)
        self.new["core"]["enums"]["evo_status"]["EVO_ERROR_NEW"] = 99
        self.assertEqual(self.level(), "additive")

    def test_breaking_needs_a_major_step_from_1_0(self):
        del self.new["core"]["functions"]["evo_run"]
        for old, new, allowed in (("0.37.0", "0.37.1", False), ("0.37.0", "0.38.0", True),
                                  ("0.37.0", "1.0.0", True), ("1.0.0", "1.1.0", False),
                                  ("1.4.0", "2.0.0", True)):
            self.versions("core", old, new)
            self.assertEqual(not self.failures(), allowed, (old, new))

    def test_command_options(self):
        evolve = self.new["product"]["commands"]["evolve"]
        evolve["optional"].append("--jobs")
        self.assertEqual(self.level("product"), "additive")
        evolve["optional"].remove("--jobs")
        evolve["required"].append("--jobs")
        self.assertEqual(self.level("product"), "breaking")
        evolve["required"] = [item for item in evolve["required"] if item not in ("--jobs", "--input")]
        self.assertEqual(self.level("product"), "breaking")
        evolve["optional"].append("--input")
        self.assertEqual(self.level("product"), "additive")

    def test_schema_status_and_provider_changes_break(self):
        for table in ("schemas", "exit_statuses", "providers"):
            new = copy.deepcopy(RECORDED)
            new["product"][table].popitem()
            self.new = new
            self.assertEqual(self.level("product"), "breaking", table)


class Surface(unittest.TestCase):
    def test_usage_options(self):
        self.assertEqual(stability.options("evo x --a <f> [--b <f> [--c]] --d <f>"),
                         {"required": ["--a", "--d"], "optional": ["--b", "--c"]})

    def test_schema_wording_is_not_a_constraint(self):
        schema = {"title": "one", "properties": {"title": {"type": "string", "description": "a"}}}
        reworded = {"title": "two", "properties": {"title": {"type": "string", "description": "b"}}}
        self.assertEqual(stability.constraints(schema), stability.constraints(reworded))
        self.assertIn("title", stability.constraints(schema)["properties"])
        reworded["properties"]["title"]["type"] = "integer"
        self.assertNotEqual(stability.constraints(schema), stability.constraints(reworded))

    def test_recorded_schemas_and_generated_test_are_current(self):
        self.assertEqual(stability.schema_surface(stability.ROOT), RECORDED["product"]["schemas"])
        self.assertEqual(stability.abi_test(RECORDED["core"]),
                         (stability.ROOT / stability.ABI_TEST).read_text(encoding="utf-8"))

    def test_archive_inventory(self):
        self.assertEqual(stability.missing_from_archive(stability.ROOT), [])
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in stability.ARCHIVED:
                (root / name).mkdir(parents=True)
            (root / "docs/adr/ADR-9999-new.md").touch()
            (root / "Makefile.am").write_text(
                " ".join(stability.ARCHIVED_FILES), encoding="utf-8")
            self.assertEqual(stability.missing_from_archive(root), ["docs/adr/ADR-9999-new.md"])

    def test_foreign_baseline_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "baseline.json"
            path.write_text(json.dumps({"schema": "other"}), encoding="utf-8")
            with self.assertRaises(stability.BaselineError):
                stability.load(path)


if __name__ == "__main__":
    unittest.main()
