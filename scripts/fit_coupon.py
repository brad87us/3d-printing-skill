"""Development-only adjustable vertical pin-and-hole fit coupon. All units mm."""

from pathlib import Path
import json
import math
import argparse
import cadquery as cq

arg = argparse.ArgumentParser(description=__doc__)
arg.add_argument("output", type=Path)
args = arg.parse_args()
P = args.output.resolve()
P.mkdir(exist_ok=True)
nominal = 6.0
clearances = [0.10, 0.20, 0.30, 0.40, 0.50]  # DIAMETRAL, not per-side
thickness = 4.0
pitch = 10.0
diameters = [nominal + c for c in clearances]
centers = [-20, -10, 0, 10, 20]
# Marker cut at negative-X end. Read hole sizes from marked end.
plate = cq.Workplane("XY").box(54, 12, thickness, centered=(True, True, False))
mark = (
    cq.Workplane("XY")
    .center(-27, 0)
    .box(3, 3, thickness + 2, centered=(True, True, False))
    .translate((0, 0, -1))
)
plate = plate.cut(mark)
for x, d in zip(centers, diameters):
    plate = plate.cut(cq.Workplane("XY").center(x, 0).circle(d / 2).extrude(thickness))
pin = (
    cq.Workplane("XY")
    .circle(6)
    .extrude(3)
    .union(cq.Workplane("XY").circle(nominal / 2).extrude(9).translate((0, 0, 3)))
)
pin = pin.faces(">Z").edges().chamfer(0.5)
for name, shape in [("fit_hole_strip", plate), ("fit_pin", pin)]:
    assert shape.val().isValid() and len(shape.solids().vals()) == 1
    shape.export(str(P / (name + ".step")))
    shape.val().exportStl(
        str(P / (name + ".stl")), tolerance=0.005, angularTolerance=0.05, relative=False
    )
# Independent BRep cylinder inspection; verify five hole diameters and centers.
cyls = []
for face in plate.faces().vals():
    if face.geomType() == "CYLINDER":
        geom = face._geomAdaptor()
        cyl = geom.Cylinder()
        loc = cyl.Location()
        cyls.append((loc.X(), loc.Y(), 2 * cyl.Radius()))
assert len(cyls) == 5
for (x, y, d), xe, de in zip(sorted(cyls), centers, diameters):
    assert abs(x - xe) < 1e-8 and abs(y) < 1e-8 and abs(d - de) < 1e-8
pin_diameters = sorted(
    2 * f._geomAdaptor().Cylinder().Radius()
    for f in pin.faces().vals()
    if f.geomType() == "CYLINDER"
)
assert pin_diameters == [nominal, 12.0]
expected = (
    54 * 12 * thickness
    - 1.5 * 3 * thickness
    - sum(math.pi * (d / 2) ** 2 * thickness for d in diameters)
)
assert abs(plate.val().Volume() - expected) < 1e-6
manifest = {
    "purpose": (
        "synthetic fit experiment; no universal tolerance or printer calibration claim"
    ),
    "nominal_pin_diameter_mm": nominal,
    "hole_diameters_mm": diameters,
    "diametral_clearance_mm": clearances,
    "per_side_clearance_mm": [c / 2 for c in clearances],
    "hole_centers_x_mm": centers,
    "read_from": "notched end (negative X)",
    "plate_thickness_mm": thickness,
    "plate_exact_volume_mm3": plate.val().Volume(),
    "expected_volume_mm3": expected,
    "pin_diameters_mm": pin_diameters,
    "verified_cylinders": sorted(cyls),
    "units": "mm",
}
(P / "fit_coupon_manifest.json").write_text(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
