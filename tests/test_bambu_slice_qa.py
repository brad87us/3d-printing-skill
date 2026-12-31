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

    def cli(self, config=None, warning="", wrong_expect=False):
        d = self.data.copy()
        d["Metadata/model_settings.config"] = config or xml_config()
        d["Metadata/plate_1.json"] = '{"duration":42}'
        create(self.b, d)
        result = self.p / "result.json"
        result.write_text(
            json.dumps(
                {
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
            )
        )
        e = self.p / "expected.json"
        e.write_text(json.dumps(self.settings))
        x = self.p / "scopes.json"
        rows = qa.instance_settings(*qa.read_native(self.a))
        if wrong_expect:
            rows[0]["object_serialized"]["enable_support"] = "0"
        x.write_text(json.dumps(rows))
        r = subprocess.run(
            [
                sys.executable,
                qa.__file__,
                str(self.a),
                str(self.b),
                str(result),
                "--input-sha256",
                qa.sha(self.a),
                "--cli-exit-code",
                "0",
                "--expected-plates",
                "1",
                "2",
                "--expected-settings",
                str(e),
                "--expected-instance-settings",
                str(x),
            ],
            capture_output=True,
            text=True,
        )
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
