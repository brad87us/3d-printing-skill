"""Synthetic tetrahedra only; no CAD vendor files, printer or account access."""

import itertools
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

    def test_all_six_vertex_permutations(self):
        tri = VERTICES[FACES]
        for perm in itertools.permutations(range(3)):
            with self.subTest(perm=perm):
                result = mesh_regression.triangles(tri, tri[::-1, perm, :], 0.001)
                self.assertEqual(
                    result,
                    {
                        "match": True,
                        "matched_triangles": 4,
                        "triangles": 4,
                        "max_matched_vertex_distance_mm": 0.0,
                    },
                )

    def test_triangle_tolerance_boundary_and_numeric_distance(self):
        tri = np.array([[[0.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]])
        tol = 0.125
        for delta in (np.nextafter(tol, 0), tol, np.nextafter(tol, np.inf)):
            with self.subTest(delta=delta):
                result = mesh_regression.triangles(
                    tri, tri + np.array([delta, 0, 0]), tol
                )
                self.assertEqual(result["match"], delta <= tol)
                self.assertEqual(
                    result["max_matched_vertex_distance_mm"],
                    float(delta) if delta <= tol else None,
                )

    def test_matching_requires_distinct_candidate_triangles(self):
        tri = VERTICES[FACES[:1]]
        shift = np.array([0.125, 0.0, 0.0])
        a = np.concatenate([tri, tri + shift])
        b = np.concatenate([tri + shift, tri + 2 * shift])
        result = mesh_regression.triangles(a, b, 0.125)
        self.assertEqual(result["matched_triangles"], 2)
        self.assertEqual(result["max_matched_vertex_distance_mm"], 0.125)
        result = mesh_regression.triangles(
            np.repeat(tri, 2, axis=0), np.concatenate([tri, tri + 8 * shift]), 0.125
        )
        self.assertFalse(result["match"])
        self.assertEqual(result["matched_triangles"], 1)

    def test_same_centroid_does_not_prove_match(self):
        a = np.array([[[0.0, 0.0, 0.0], [0.0, 3.0, 0.0], [3.0, 0.0, 0.0]]])
        b = np.array([[[1.0, 0.0, 0.0], [1.0, 3.0, 0.0], [1.0, 0.0, 0.0]]])
        self.assertFalse(mesh_regression.triangles(a, b, 0.001)["match"])

    def test_triangle_empty_and_count_mismatch(self):
        empty = np.empty((0, 3, 3))
        self.assertEqual(
            mesh_regression.triangles(empty, empty, 0.001),
            {
                "match": True,
                "matched_triangles": 0,
                "triangles": 0,
                "max_matched_vertex_distance_mm": None,
            },
        )
        self.assertEqual(
            mesh_regression.triangles(empty, VERTICES[FACES], 0.001),
            {"match": False, "reason": "triangle count differs", "counts": [0, 4]},
        )

    def test_triangle_nonfinite_and_budget_guards(self):
        tri = VERTICES[FACES[:1]]
        bad = tri.copy()
        bad[0, 0, 0] = np.nan
        with self.assertRaises(ValueError):
            mesh_regression.triangles(tri, bad, 0.001)
        large = np.broadcast_to(tri, (250001, 3, 3))
        with self.assertRaisesRegex(ValueError, "Triangle limit"):
            mesh_regression.triangles(large, large, 0.001)
        dense = np.repeat(tri, 1733, axis=0)
        with self.assertRaisesRegex(ValueError, "Too many possible triangle pairs"):
            mesh_regression.triangles(dense, dense, 0.001)

    def test_triangle_pair_batch_boundaries(self):
        tri = VERTICES[FACES[:1]]
        for count in (4095, 4096, 4097, 8193):
            with self.subTest(count=count):
                offsets = np.arange(count, dtype=float) * 10
                a = (
                    tri
                    + np.stack([offsets, offsets * 0, offsets * 0], axis=1)[:, None, :]
                )
                b = a[::-1, ::-1]
                result = mesh_regression.triangles(a, b, 0.001)
                self.assertEqual(result["matched_triangles"], count)
                self.assertEqual(result["max_matched_vertex_distance_mm"], 0.0)

    def test_triangle_dense_and_seeded_perturbations(self):
        tri = VERTICES[FACES[:1]]
        repeated = np.repeat(tri, 65, axis=0)
        self.assertEqual(
            mesh_regression.triangles(repeated, repeated, 0.001)["matched_triangles"],
            65,
        )
        rng = np.random.default_rng(124)
        for dtype in (np.float64, np.float32):
            for seed in range(4):
                with self.subTest(dtype=dtype, seed=seed):
                    a = rng.uniform(-2, 2, (40, 3, 3)).astype(dtype)
                    a += np.arange(40, dtype=dtype)[:, None, None] * 10
                    b = a + rng.uniform(-0.0001, 0.0001, a.shape).astype(dtype)
                    expected = float(np.linalg.norm(a - b, axis=2).max())
                    result = mesh_regression.triangles(a, b[::-1, ::-1], 0.001)
                    self.assertEqual(result["matched_triangles"], 40)
                    self.assertEqual(result["max_matched_vertex_distance_mm"], expected)

    def test_regression_cli_statuses_and_3mf(self):
        candidate = self.root / "candidate.stl"
        write_stl(candidate)
        a3 = self.root / "a.3mf"
        b3 = self.root / "b.3mf"
        write_3mf(a3)
        write_3mf(b3)
        args = ["--tolerance-mm", "0.001"]

        def compare(a, b, extra, expected):
            command = [
                sys.executable,
                str(SCRIPTS / "mesh_regression.py"),
                str(a),
                str(b),
                *args,
                *extra,
            ]
            run = subprocess.run(command, capture_output=True, text=True, timeout=20)
            self.assertEqual(run.returncode, expected, run.stdout + run.stderr)
            self.assertEqual(
                json.loads(run.stdout)["status"],
                {0: "PASS_TESTED_CHECKS_ONLY", 1: "ERROR", 2: "FAIL", 3: "REVIEW"}[
                    expected
                ],
            )

        units = ["--baseline-units", "millimeter", "--candidate-units", "millimeter"]
        compare(self.stl, candidate, units, 0)
        compare(a3, b3, [], 0)
        compare(self.stl, candidate, [], 1)
        compare(
            self.stl,
            candidate,
            units
            + [
                "--region-mm",
                "100",
                "100",
                "100",
                "101",
                "101",
                "101",
                "--axis",
                "z",
                "--step-mm",
                "1",
            ],
            3,
        )
        write_stl(candidate, vertices=VERTICES + np.array([0.01, 0, 0]))
        compare(self.stl, candidate, units, 2)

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
