"""Synthetic archive fixtures only; no real slices, photos or customer data."""

import pathlib
import sys
import tempfile
import unittest
import warnings
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import native_3mf_compare as c

MODEL = (
    '<model xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/'
    '02" unit="millimeter"><resources><object id="1" type="model"><mesh>'
    '<vertices><vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/>'
    '<vertex x="0" y="1" z="0"/></vertices><triangles><triangle v1="0" '
    'v2="1" v3="2"/></triangles></mesh></object></resources><build><item '
    'objectid="1" transform="1 0 0 0 1 0 0 0 1 0 0 0"/></build></model>'
)
CONFIG = (
    '<config><object id="1"><metadata key="enable_support" value="0"/></'
    'object><plate><metadata key="plater_id" value="1"/><model_instance>'
    '<metadata key="object_id" value="1"/><metadata key="instance_id" '
    'value="0"/></model_instance></plate></config>'
)


def fixture():
    return {
        "[Content_Types].xml": "<Types/>",
        "_rels/.rels": "<Relationships/>",
        "3D/3dmodel.model": MODEL,
        "Metadata/project_settings.config": (
            '{"enable_support":"0","curr_bed_type":"Textured","layer_height":0.2}'
        ),
        "Metadata/model_settings.config": CONFIG,
        "Metadata/plate_1.json": "{}",
        "Metadata/plate_1.png": b"synthetic-not-a-real-thumbnail",
    }


def create(path, data):
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as z:
        for k, v in data.items():
            z.writestr(k, v)


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.a = pathlib.Path(self.t.name) / "a.3mf"
        self.b = pathlib.Path(self.t.name) / "b.3mf"
        self.d = fixture()
        create(self.a, self.d)

    def check(self, updates=None, remove=(), expected="PASS_COMPARED_MEMBERS_ONLY"):
        d = self.d.copy()
        d.update(updates or {})
        for k in remove:
            del d[k]
        create(self.b, d)
        result = c.compare(self.a, self.b)
        self.assertEqual(result["status"], expected, result)
        return result

    def test_identical(self):
        self.assertTrue(self.check()["byte_identical"])

    def test_json_order_and_xml_attributes(self):
        r = self.check(
            {
                "Metadata/project_settings.config": (
                    '{ "layer_height":0.2,"curr_bed_type":"Textured",'
                    '"enable_support":"0"}'
                ),
                "3D/3dmodel.model": MODEL.replace(
                    'x="1" y="0" z="0"', 'z="0" y="0" x="1"'
                ),
            }
        )
        self.assertFalse(r["byte_identical"])
        self.assertEqual(len(r["changes"]), 2)

    def test_geometry_change(self):
        self.check(
            {"3D/3dmodel.model": MODEL.replace('x="1"', 'x="2"')}, expected="FAIL"
        )

    def test_translation_change(self):
        self.check(
            {
                "3D/3dmodel.model": MODEL.replace(
                    "1 0 0 0 1 0 0 0 1 0 0 0", "1 0 0 0 1 0 0 0 1 2 0 0"
                )
            },
            expected="FAIL",
        )

    def test_support_delta(self):
        self.check(
            {
                "Metadata/model_settings.config": CONFIG.replace(
                    'value="0"', 'value="1"'
                )
            },
            expected="FAIL",
        )

    def test_default_delta(self):
        self.check(
            {
                "Metadata/project_settings.config": self.d[
                    "Metadata/project_settings.config"
                ].replace("Textured", "Smooth")
            },
            expected="FAIL",
        )

    def test_numeric_precision(self):
        self.check(
            {
                "Metadata/project_settings.config": self.d[
                    "Metadata/project_settings.config"
                ].replace("0.2", "0.2000000000000000001")
            },
            expected="FAIL",
        )

    def test_plate_map_delta(self):
        self.check({"Metadata/plate_1.json": '{"instance_id":2}'}, expected="FAIL")

    def test_thumbnail_delta_review(self):
        self.check({"Metadata/plate_1.png": b"different"}, expected="REVIEW")

    def test_missing_thumbnail(self):
        self.check(remove=("Metadata/plate_1.png",), expected="REVIEW")

    def test_unknown_member(self):
        self.check({"Metadata/new_vendor.bin": b"x"}, expected="REVIEW")

    def test_cached_gcode(self):
        self.check({"Metadata/plate_1.gcode": b"synthetic"}, expected="REVIEW")

    def test_required_member(self):
        with self.assertRaises(ValueError):
            self.check(remove=("3D/3dmodel.model",))

    def test_duplicate_json(self):
        with self.assertRaises(ValueError):
            self.check({"Metadata/project_settings.config": '{"a":1,"a":2}'})

    def test_unsafe_path(self):
        with self.assertRaises(ValueError):
            self.check({"../bad": b"x"})

    def test_duplicate_case(self):
        with self.assertRaises(ValueError):
            self.check({"metadata/plate_1.png": b"x"})

    def test_duplicate_zip(self):
        create(self.b, self.d)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with zipfile.ZipFile(self.b, "a") as z:
                z.writestr("Metadata/plate_1.png", b"x")
        with self.assertRaises(ValueError):
            c.compare(self.a, self.b)

    def test_dtd(self):
        with self.assertRaises(ValueError):
            self.check({"3D/3dmodel.model": "<!DOCTYPE model>" + MODEL})

    def test_crc(self):
        create(self.b, self.d)
        b = self.b.read_bytes().replace(
            b"synthetic-not-a-real-thumbnail", b"Xynthetic-not-a-real-thumbnail", 1
        )
        self.b.write_bytes(b)
        with self.assertRaises(zipfile.BadZipFile):
            c.compare(self.a, self.b)

    def test_private_metadata_delta_not_ignored(self):
        r = self.check(
            {
                "Metadata/project_settings.config": (
                    '{"account_id":"synthetic","enable_support":"0",'
                    '"curr_bed_type":"Textured","layer_height":0.2}'
                )
            },
            expected="FAIL",
        )
        self.assertEqual(
            r["changes"][0]["project_delta_counts"]["known_provenance_keys"], 1
        )
