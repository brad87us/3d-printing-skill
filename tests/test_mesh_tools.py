"""Synthetic tetrahedra only; no CAD vendor files, printer or account access."""

import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import numpy as np
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import mesh_audit  # noqa: E402 - test imports require the local scripts path.
import mesh_regression  # noqa: E402 - test imports require the local scripts path.

VERTICES = np.array(
    [[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [0.0, 3.0, 0.0], [0.0, 0.0, 4.0]]
)
FACES = np.array([[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]])


def write_stl(path, vertices=VERTICES, faces=FACES):
    with path.open("wb") as stream:
        stream.write(bytes(80))
        stream.write(struct.pack("<I", len(faces)))
        for face in faces:
            stream.write(struct.pack("<12fH", 0, 0, 0, *vertices[face].ravel(), 0))


def write_3mf(path, model=None, relationships=None):
    vertices = "".join(f'<vertex x="{x}" y="{y}" z="{z}"/>' for x, y, z in VERTICES)
    triangles = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in FACES)
    if model is None:
        model = (
            '<model unit="millimeter"><resources><object id="1"><mesh>'
            f"<vertices>{vertices}</vertices><triangles>{triangles}</triangles>"
            "</mesh></object></resources><build>"
            '<item objectid="1" transform="1 0 0 0 1 0 0 0 1 10 20 30"/>'
            "</build></model>"
        )
    if relationships is None:
        relationships = (
            '<Relationships><Relationship Type="urn:test/3dmodel" Target="/'
            '3D/3dmodel.model"/></Relationships>'
        )
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("_rels/.rels", relationships)
        archive.writestr("3D/3dmodel.model", model)


class MeshToolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.stl = self.root / "tetra.stl"
        write_stl(self.stl)

    def test_closed_tetrahedron(self):
        result = mesh_audit.run(self.stl, "millimeter")["meshes"][0]
        self.assertTrue(result["topology_pass"])
        self.assertEqual(result["extents_mm"], [2.0, 3.0, 4.0])
        self.assertEqual(result["shell_count"], 1)
        self.assertEqual(result["shells"][0]["signed_volume_mm3"], 4.0)

    def test_missing_stl_units_rejected(self):
        with self.assertRaises(ValueError):
            mesh_audit.run(self.stl)

    def test_open_shell_fails(self):
        write_stl(self.stl, faces=FACES[:-1])
        result = mesh_audit.run(self.stl, "millimeter")["meshes"][0]
        self.assertFalse(result["topology_pass"])
        self.assertGreater(result["defects"]["boundary_edges"], 0)

    def test_duplicate_face_fails(self):
        write_stl(self.stl, faces=np.vstack([FACES, FACES[0]]))
        result = mesh_audit.run(self.stl, "millimeter")["meshes"][0]
        self.assertFalse(result["topology_pass"])
        self.assertEqual(result["defects"]["duplicate_faces"], 1)

    def test_3mf_transform(self):
        path = self.root / "translated.3mf"
        write_3mf(path)
        result = mesh_audit.run(path)["meshes"][0]
        self.assertEqual(result["bounds_mm"], [[10.0, 20.0, 30.0], [12.0, 23.0, 34.0]])

    def test_triangle_order_and_permutation(self):
        triangles = VERTICES[FACES]
        self.assertTrue(
            mesh_regression.triangles(triangles, triangles[::-1, ::-1], 0.001)["match"]
        )

    def test_geometry_change_detected(self):
        triangles = VERTICES[FACES]
        changed = triangles.copy()
        changed[0, 0, 0] += 0.5
        self.assertFalse(mesh_regression.triangles(triangles, changed, 0.001)["match"])

    def test_protected_region_detects_change(self):
        triangles = VERTICES[FACES]
        changed = triangles.copy()
        changed[:, :, 2] *= 2
        region = [0.0, 0.0, 0.0, 2.0, 3.0, 8.0]
        self.assertGreater(
            mesh_regression.region(triangles, changed, 2, region, 0.37, 0.001)[
                "mismatch_count"
            ],
            0,
        )

    def test_relationship_xml_declaration_rejected(self):
        path = self.root / "declaration.3mf"
        write_3mf(
            path,
            relationships=(
                '<!DOCTYPE Relationships [<!ENTITY fixture "unused">]>'
                '<Relationships><Relationship Type="urn:test/3dmodel" '
                'Target="/3D/3dmodel.model"/></Relationships>'
            ),
        )
        with self.assertRaises(ValueError):
            mesh_audit.run(path)

    def test_utf16_relationships_refused(self):
        path = self.root / "utf16.3mf"
        relationship = (
            '<Relationships><Relationship Type="urn:test/3dmodel" '
            'Target="/3D/3dmodel.model"/></Relationships>'
        ).encode("utf-16")
        write_3mf(path, relationships=relationship)
        with self.assertRaisesRegex(ValueError, "encoding"):
            mesh_audit.run(path)

    def test_duplicate_object_ids_rejected(self):
        path = self.root / "duplicate.3mf"
        write_3mf(path)
        with zipfile.ZipFile(path) as z:
            model = z.read("3D/3dmodel.model").decode()
        model = model.replace(
            "</resources>",
            model.split("<resources>")[1].split("</resources>")[0] + "</resources>",
        )
        write_3mf(path, model=model)
        with self.assertRaises(ValueError):
            mesh_audit.run(path)

    def test_negative_triangle_index_rejected_before_preview(self):
        path = self.root / "negative.3mf"
        write_3mf(path)
        with zipfile.ZipFile(path) as z:
            model = z.read("3D/3dmodel.model").decode()
        write_3mf(path, model=model.replace('v1="0"', 'v1="-1"', 1))
        with self.assertRaises(ValueError):
            mesh_audit.three_mf(path)

    def test_expanded_geometry_budget(self):
        path = self.root / "budget.3mf"
        write_3mf(path)
        with patch.object(mesh_audit, "MAX_EXPANDED_VERTICES", 3):
            with self.assertRaisesRegex(ValueError, "budget"):
                mesh_audit.three_mf(path)

    def test_instance_budget(self):
        path = self.root / "instance-budget.3mf"
        write_3mf(path)
        with patch.object(mesh_audit, "MAX_INSTANCES", 0):
            with self.assertRaisesRegex(ValueError, "budget"):
                mesh_audit.three_mf(path)

    def test_nonfinite_expectation_rejected(self):
        cmd = [
            sys.executable,
            str(SCRIPTS / "mesh_audit.py"),
            str(self.stl),
            "--stl-units",
            "millimeter",
            "--expected-extents-mm",
            "2",
            "3",
            "4",
            "--dimension-tol-mm",
            "inf",
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        self.assertEqual(json.loads(result.stdout)["status"], "ERROR")

    def test_preview_creates_geometry_image(self):
        output = self.root / "preview.png"
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS / "preview_mesh.py"),
                str(output),
                str(self.stl),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        with Image.open(output) as image:
            image.verify()
        self.assertGreater(output.stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()
