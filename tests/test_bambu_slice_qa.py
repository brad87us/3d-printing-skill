"""Synthetic serialized scope and CLI checks; actual slicer is not invoked."""

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from test_native_3mf_compare import fixture, create

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import bambu_slice_qa as qa


def xml_config(value="1", bed="Textured"):
    return (
        '<config><object id="1"><metadata key="enable_support" '
        f'value="{value}"/></object><object id="2"><metadata '
        'key="enable_support" value="0"/></object><plate><metadata '
        'key="plater_id" value="1"/><metadata key="curr_bed_type" '
        f'value="{bed}"/><model_instance><metadata key="object_id" value="1"/'
        '><metadata key="instance_id" value="0"/></model_instance>'
        '<model_instance><metadata key="object_id" value="2"/><metadata '
        'key="instance_id" value="0"/></model_instance></plate><plate>'
        '<metadata key="plater_id" value="2"/><model_instance><metadata '
        'key="object_id" value="1"/><metadata key="instance_id" value="1"/>'
        "</model_instance></plate></config>"
    )


class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = pathlib.Path(self.tmp.name)
        self.a = self.p / "a.3mf"
        self.b = self.p / "b.3mf"
        self.data = fixture()
        self.settings = {k: "synthetic" for k in qa.KEYS}
        self.settings.update(enable_support="0", curr_bed_type="Textured")
        self.data["Metadata/project_settings.config"] = json.dumps(self.settings)
        self.data["Metadata/model_settings.config"] = xml_config()
        create(self.a, self.data)

    def test_three_instances_global_off_exact_scopes(self):
        rows = qa.instance_settings(*qa.read_native(self.a))
        self.assertEqual(len(rows), 3)
        self.assertEqual(
            [r["object_serialized"]["enable_support"] for r in rows], ["1", "0", "1"]
        )
        self.assertEqual(rows[0]["global_serialized"]["enable_support"], "0")
        self.assertEqual(rows[0]["global_serialized"]["curr_bed_type"], "Textured")
        self.assertEqual(rows[0]["plate_serialized"]["curr_bed_type"], "Textured")

    def test_unmapped(self):
        d = self.data.copy()
        d["Metadata/model_settings.config"] = xml_config().replace(
            'value="2"/><metadata key="instance_id"',
            'value="99"/><metadata key="instance_id"',
        )
        create(self.b, d)
        with self.assertRaises(ValueError):
            qa.instance_settings(*qa.read_native(self.b))

    def cli(
        self,
        config=None,
        warning="",
        wrong_expect=False,
        *,
        edit_result=None,
        plate_ids=(1, 2),
        input_hash=None,
        cli_code=0,
        same_file=False,
        include_expected=True,
        expected_override=None,
        sliced_settings=None,
        operational_log=False,
    ):
        d = self.data.copy()
        d["Metadata/model_settings.config"] = config or xml_config()
        d["Metadata/plate_1.json"] = '{"duration":42}'
        if sliced_settings is not None:
            d["Metadata/project_settings.config"] = json.dumps(sliced_settings)
        create(self.b, d)
        result_data = {
            "return_code": 0,
            "sliced_plates": [
                {
                    "id": i,
                    "warning_message": warning,
                    "total_predication": 1,
                    "filaments": [{"id": 1, "total_used_g": 1}],
                }
                for i in (1, 2)
            ],
        }
        if edit_result:
            edit_result(result_data)
        result = self.p / "result.json"
        result.write_text(json.dumps(result_data))
        e = self.p / "expected.json"
        e.write_text(
            json.dumps(
                self.settings if expected_override is None else expected_override
            )
        )
        x = self.p / "scopes.json"
        rows = qa.instance_settings(*qa.read_native(self.a))
        if wrong_expect:
            rows[0]["object_serialized"]["enable_support"] = "0"
        x.write_text(json.dumps(rows))
        args = [
            sys.executable,
            qa.__file__,
            str(self.a),
            str(self.a if same_file else self.b),
            str(result),
            "--input-sha256",
            input_hash or qa.sha(self.a),
            "--cli-exit-code",
            str(cli_code),
            "--expected-plates",
            *map(str, plate_ids),
            "--expected-instance-settings",
            str(x),
        ]
        if include_expected:
            args += ["--expected-settings", str(e)]
        if operational_log:
            log = self.p / "synthetic.log"
            log.write_text("synthetic warning text; not a plate warning")
            args += ["--log", str(log)]
        r = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(r.stderr, "")
        return r.returncode, json.loads(r.stdout)

    def test_cli_success_is_only_serialized(self):
        code, r = self.cli()
        self.assertEqual(code, 0, r)
        self.assertEqual(r["status"], "PASS_TESTED_CHECKS_ONLY")
        self.assertTrue(any("effective toolpaths" in x for x in r["not_checked"]))

    def test_cli_warning_review(self):
        self.assertEqual(self.cli(warning="synthetic island warning")[0], 3)

    def test_cli_changed_support(self):
        self.assertEqual(self.cli(config=xml_config("0"))[0], 2)

    def test_conflicting_bed_scope_review(self):
        self.data["Metadata/model_settings.config"] = xml_config(bed="Smooth")
        create(self.a, self.data)
        code, result = self.cli(config=xml_config(bed="Smooth"))
        self.assertEqual(code, 3, result)
        self.assertTrue(
            any("conflicting serialized bed" in x for x in result["review_items"])
        )

    def test_cli_wrong_expectation(self):
        self.assertEqual(self.cli(wrong_expect=True)[0], 2)

    def test_identity_and_hash(self):
        code, result = self.cli(same_file=True)
        self.assertEqual(code, 1)
        self.assertEqual(result["status"], "ERROR")
        code, result = self.cli(input_hash="0" * 64)
        self.assertEqual(code, 2)
        self.assertEqual(result["failures"], ["Input hash mismatch"])

    def test_cli_and_result_codes(self):
        code, result = self.cli(cli_code=1)
        self.assertEqual(code, 2)
        self.assertEqual(result["failures"], ["CLI or result return code not success"])
        for invalid in (1, True, None):
            with self.subTest(invalid=invalid):
                code, result = self.cli(
                    edit_result=lambda r: r.update(return_code=invalid)
                )
                self.assertEqual(code, 2)
                self.assertEqual(
                    result["failures"], ["CLI or result return code not success"]
                )

    def test_expected_plate_ids(self):
        for ids in ((1, 1), (0, 2), (-1, 2)):
            with self.subTest(ids=ids):
                code, result = self.cli(plate_ids=ids)
                self.assertEqual(code, 1)
                self.assertEqual(
                    result["error"],
                    "Expected plate IDs must be distinct positive integers",
                )
        code, result = self.cli(plate_ids=(1,))
        self.assertEqual(code, 2)
        self.assertIn(
            "Expected/input/sliced result plate IDs disagree", result["failures"]
        )

    def test_sliced_plate_and_filament_ids(self):
        for invalid in (None, True, 1):
            with self.subTest(plate=invalid):
                code, result = self.cli(
                    edit_result=lambda r: r["sliced_plates"][1].update(id=invalid)
                )
                self.assertEqual(code, 1)
                self.assertEqual(result["error"], "Invalid/duplicate sliced plate ID")
        for invalid in (None, True, 0, -1):
            with self.subTest(filament=invalid):
                code, result = self.cli(
                    edit_result=lambda r: r["sliced_plates"][0]["filaments"][0].update(
                        id=invalid
                    )
                )
                self.assertEqual(code, 1)
                self.assertEqual(result["error"], "Invalid/duplicate filament ID")

        def duplicate(r):
            fil = r["sliced_plates"][0]["filaments"]
            fil.append(dict(fil[0]))

        self.assertEqual(self.cli(edit_result=duplicate)[0], 1)

    def test_invalid_numeric_totals(self):
        for invalid in (-1, True, float("inf"), float("nan"), None):
            with self.subTest(time=invalid):
                code, result = self.cli(
                    edit_result=lambda r: r["sliced_plates"][0].update(
                        total_predication=invalid
                    )
                )
                self.assertEqual(code, 1)
                self.assertEqual(result["error"], "Missing/invalid total_predication")
            with self.subTest(grams=invalid):
                code, result = self.cli(
                    edit_result=lambda r: r["sliced_plates"][0]["filaments"][0].update(
                        total_used_g=invalid
                    )
                )
                self.assertEqual(code, 1)
                self.assertEqual(result["error"], "Missing/invalid total_used_g")

    def test_unknown_warning_and_missing_filaments_order(self):
        def edit(r):
            p = r["sliced_plates"][0]
            p.pop("warning_message")
            p.pop("filaments")

        code, result = self.cli(edit_result=edit)
        self.assertEqual(code, 3)
        self.assertEqual(
            result["review_items"],
            [
                "Plate 1: warning or warning field unknown",
                "Plate 1: filament totals missing",
            ],
        )
        self.assertEqual(result["total_filament_g_sum"], 1)
        self.assertEqual(result["total_print_seconds_sum"], 2)

    def test_expected_settings_and_delta(self):
        code, result = self.cli(include_expected=False)
        self.assertEqual(code, 3)
        self.assertIn(
            "No independent intended-settings mapping supplied", result["review_items"]
        )
        code, result = self.cli(expected_override=["invalid"])
        self.assertEqual(code, 1)
        self.assertEqual(result["error"], "Expected settings must be JSON object")
        settings = dict(self.settings, layer_height="changed")
        settings["extra_synthetic_setting"] = True
        code, result = self.cli(sliced_settings=settings)
        self.assertEqual(code, 2)
        self.assertEqual(result["core_changed_keys"], ["layer_height"])
        self.assertIn(
            "Other serialized settings changed; inspect significance",
            result["review_items"],
        )
        self.assertEqual(result["expected_setting_mismatches"], ["layer_height"])

    def test_operational_log_does_not_create_warning(self):
        code, result = self.cli(operational_log=True)
        self.assertEqual(code, 0)
        self.assertEqual(
            result["operational_log"],
            {
                "filename": "synthetic.log",
                "sha256": qa.sha(self.p / "synthetic.log"),
            },
        )
        self.assertEqual(result["review_items"], [])

    def test_missing_result_plate_and_core_setting(self):
        code, result = self.cli(edit_result=lambda r: r["sliced_plates"].pop())
        self.assertEqual(code, 2)
        self.assertIn(
            "Expected/input/sliced result plate IDs disagree", result["failures"]
        )
        settings = dict(self.settings)
        del settings["layer_height"]
        code, result = self.cli(sliced_settings=settings)
        self.assertEqual(code, 2)
        self.assertIn("layer_height", result["missing_core_keys"])
        self.assertIn("Some core serialized settings missing", result["review_items"])
