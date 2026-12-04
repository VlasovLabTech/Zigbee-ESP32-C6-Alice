"""Build colored KiCad VRML models from the downloaded DEGSON STEP geometry.

The manufacturer STEP exports contain one fused B-rep and do not preserve useful
body/metal materials in KiCad.  This script keeps the source geometry intact,
classifies its existing faces by location, and exports two VRML material groups:
green housing and metallic screws/pins.

Requires cadquery-ocp (the ``OCP`` Python package).
"""

from __future__ import annotations

import argparse
import re
import tempfile
from pathlib import Path

from OCP.BRep import BRep_Builder
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.Bnd import Bnd_Box
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS_Compound
from OCP.VrmlAPI import VrmlAPI_ShadedRepresentation, VrmlAPI_Writer
from OCP.gp import gp_Pnt, gp_Trsf


MM_PER_VRML_UNIT = 2.54
GREEN = (0.035, 0.42, 0.12)
SILVER = (0.72, 0.74, 0.76)


def load_step(path: Path):
    reader = STEPControl_Reader()
    status = reader.ReadFile(str(path))
    if int(status) != 1:
        raise RuntimeError(f"Cannot read STEP model: {path} (status {status})")
    reader.TransferRoots()
    return reader.OneShape()


def bounds(shape) -> tuple[float, float, float, float, float, float]:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    return box.Get()


def make_compound(shapes):
    builder = BRep_Builder()
    compound = TopoDS_Compound()
    builder.MakeCompound(compound)
    for shape in shapes:
        builder.Add(compound, shape)
    return compound


def is_metal_face(face_bounds, terminal_centres):
    xmin, ymin, zmin, xmax, ymax, zmax = face_bounds
    cx = (xmin + xmax) / 2
    cy = (ymin + ymax) / 2
    cz = (zmin + zmax) / 2

    # Through-hole contacts and pins extend below the housing datum (Y=0).
    if cy < -0.04:
        return True

    # Screw-head geometry lies at the top of the housing, centred on each pole.
    # Restrict X/Z as well as Y so the surrounding green top wall stays green.
    near_pole = any(abs(cx - centre) < 1.35 for centre in terminal_centres)
    in_screw_aperture = -4.75 < cz < -2.05
    on_screw_head = ymin > 6.82 or (cy > 6.95 and ymax > 7.0)
    return near_pole and in_screw_aperture and on_screw_head


def split_faces(shape, terminal_centres, inspect=False):
    green_faces = []
    metal_faces = []
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    index = 0
    while explorer.More():
        face = explorer.Current()
        face_bounds = bounds(face)
        metal = is_metal_face(face_bounds, terminal_centres)
        (metal_faces if metal else green_faces).append(face)
        if inspect and (metal or face_bounds[1] < 0.05 or face_bounds[4] > 6.7):
            tag = "METAL" if metal else "GREEN"
            compact = " ".join(f"{value:7.3f}" for value in face_bounds)
            print(f"{index:4d} {tag:5s} {compact}")
        explorer.Next()
        index += 1
    return green_faces, metal_faces


def scale_for_kicad(shape):
    transform = gp_Trsf()
    transform.SetScale(gp_Pnt(0, 0, 0), 1.0 / MM_PER_VRML_UNIT)
    return BRepBuilderAPI_Transform(shape, transform, True).Shape()


def recolor_vrml(text: str, color: tuple[float, float, float]) -> str:
    rgb = " ".join(f"{channel:.4f}" for channel in color)
    text, count = re.subn(
        r"diffuseColor\s+[-+0-9.eE]+\s+[-+0-9.eE]+\s+[-+0-9.eE]+",
        f"diffuseColor {rgb}",
        text,
    )
    if count == 0:
        raise RuntimeError(
            "OCP VRML output did not contain a diffuseColor field:\n" + text[:2000]
        )
    metallic = color == SILVER
    replacements = {
        r"ambientIntensity\s+[-+0-9.eE]+": (
            "ambientIntensity 0.28" if metallic else "ambientIntensity 0.30"
        ),
        r"emissiveColor\s+[-+0-9.eE]+\s+[-+0-9.eE]+\s+[-+0-9.eE]+": (
            "emissiveColor 0 0 0"
        ),
        r"shininess\s+[-+0-9.eE]+": (
            "shininess 0.70" if metallic else "shininess 0.16"
        ),
        r"specularColor\s+[-+0-9.eE]+\s+[-+0-9.eE]+\s+[-+0-9.eE]+": (
            "specularColor 0.95 0.95 0.95"
            if metallic
            else "specularColor 0.10 0.16 0.10"
        ),
    }
    for pattern, replacement in replacements.items():
        text = re.sub(pattern, replacement, text)
    return text


def vrml_fragment(shape, color, temp_path: Path) -> str:
    scaled_shape = scale_for_kicad(shape)
    mesh = BRepMesh_IncrementalMesh(
        scaled_shape, 0.025 / MM_PER_VRML_UNIT, False, 0.35, True
    )
    mesh.Perform()
    writer = VrmlAPI_Writer()
    writer.SetRepresentation(VrmlAPI_ShadedRepresentation)
    writer.SetDeflection(0.025 / MM_PER_VRML_UNIT)
    if not writer.Write(scaled_shape, str(temp_path), 2):
        raise RuntimeError(f"Failed to write temporary VRML file: {temp_path}")
    text = recolor_vrml(temp_path.read_text(encoding="utf-8"), color)
    return re.sub(r"^#VRML[^\n]*\n", "", text, count=1)


def build(source: Path, destination: Path, terminal_centres, inspect=False):
    shape = load_step(source)
    green_faces, metal_faces = split_faces(shape, terminal_centres, inspect)
    if not green_faces or not metal_faces:
        raise RuntimeError(
            f"Invalid material split for {source.name}: "
            f"green={len(green_faces)}, metal={len(metal_faces)}"
        )

    with tempfile.TemporaryDirectory(prefix="degson-vrml-") as temp_dir:
        temp_dir_path = Path(temp_dir)
        green = vrml_fragment(
            make_compound(green_faces), GREEN, temp_dir_path / "green.wrl"
        )
        silver = vrml_fragment(
            make_compound(metal_faces), SILVER, temp_dir_path / "silver.wrl"
        )

    destination.write_text(
        "#VRML V2.0 utf8\n"
        "# Derived from the corresponding DEGSON manufacturer STEP geometry.\n"
        "# Geometry is unchanged; only KiCad display materials are assigned.\n"
        + green
        + "\n"
        + silver,
        encoding="utf-8",
        newline="\n",
    )
    print(
        f"{destination.name}: green faces={len(green_faces)}, "
        f"metal faces={len(metal_faces)}"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inspect", action="store_true")
    parser.add_argument(
        "--project-dir",
        type=Path,
        default=Path(__file__).resolve().parents[2] / "hardware" / "zigbee_led_controller",
    )
    args = parser.parse_args()

    models = args.project_dir / "Zigbee_LED_Controller.3dshapes"
    specs = [
        ("Degson_DG350-3.5-02P", [5.25, 8.75]),
        ("Degson_DG350-3.5-03P", [5.25, 8.75, 12.25]),
    ]
    for stem, centres in specs:
        build(models / f"{stem}.step", models / f"{stem}.wrl", centres, args.inspect)


if __name__ == "__main__":
    main()
