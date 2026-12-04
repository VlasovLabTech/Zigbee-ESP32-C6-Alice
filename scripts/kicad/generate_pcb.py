from __future__ import annotations

import argparse
import os
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import pcbnew


PROJECT_NAME = "Zigbee_LED_Controller"
PROJECT_DIR = Path(__file__).resolve().parents[2] / "hardware" / "zigbee_led_controller"
KICAD_FOOTPRINT_ROOT = Path(os.environ.get(
    "KICAD10_FOOTPRINT_DIR", r"C:\Program Files\KiCad\10.0\share\kicad\footprints"
))
BOARD_LEFT = 20.0
BOARD_TOP = 20.0
BOARD_RIGHT = 78.0
BOARD_BOTTOM = 68.0


@dataclass(frozen=True)
class Placement:
    x: float
    y: float
    rotation: float = 0.0
    side: str = "F"


# Preliminary functional placement on a compact 58 x 48 mm, two-layer board.
# Power components and connectors stay on the front; hand-soldered passives are
# distributed on the back.  There are deliberately no tracks, vias, copper
# pours, or mounting holes at this stage.  The ESP antenna is located at the top
# board edge and its footprint carries an all-copper-layer keepout.
PLACEMENTS: dict[str, Placement] = {
    # Power entry and Mini360 buck module.
    "J1": Placement(23.55, 39.0, 90),
    "U1": Placement(35.5, 35.5, 90),
    "C1": Placement(25.5, 48.0, 0, "B"),
    "C2": Placement(63.0, 50.5, 0, "B"),
    "C3": Placement(68.5, 57.0, 0, "B"),  # DNP reserve near ARGB
    "C4": Placement(33.5, 40.5, 0, "B"),
    "C5": Placement(38.0, 40.5, 0, "B"),

    # ESP32-C6 module at the board edge; antenna points upward.
    "U2": Placement(55.0, 36.0),
    "C8": Placement(44.0, 28.5, 90, "B"),
    "C6": Placement(44.0, 33.0, 90, "B"),
    "C7": Placement(44.0, 37.5, 90, "B"),
    "R1": Placement(46.0, 46.5, 90, "B"),
    "C9": Placement(46.0, 51.0, 90, "B"),
    "R2": Placement(59.0, 43.0, 0, "B"),
    "R3": Placement(63.0, 43.0, 0, "B"),
    "R16": Placement(72.5, 52.0, 90, "B"),
    "D1": Placement(72.5, 50.5, 90),
    "J2": Placement(27.5, 57.0),

    # Three separate external button connections at the right board edge.
    "R4": Placement(67.5, 28.5, 90, "B"),
    "R5": Placement(67.5, 36.0, 90, "B"),
    "R6": Placement(67.5, 43.5, 90, "B"),
    "J6": Placement(72.5, 28.5, 90),
    "J7": Placement(72.5, 36.0, 90),
    "J8": Placement(72.5, 43.5, 90),

    # PWM channel 1: driver close to MOSFET, MOSFET close to output terminal.
    "R7": Placement(36.0, 47.0, 0, "B"),
    "R8": Placement(35.0, 50.5, 90, "B"),
    "U3": Placement(43.0, 49.5),
    "C10": Placement(39.0, 47.0, 90, "B"),
    "C11": Placement(39.0, 51.0, 90, "B"),
    "R9": Placement(35.0, 54.5, 90, "B"),
    "R10": Placement(35.0, 59.0, 90, "B"),
    "Q1": Placement(43.0, 56.5),
    "J3": Placement(44.0, 64.4, 180),

    # PWM channel 2.
    "R11": Placement(53.5, 45.5, 0, "B"),
    "R12": Placement(50.0, 45.5, 90, "B"),
    "U4": Placement(54.5, 49.5),
    "C12": Placement(57.0, 48.0, 90, "B"),
    "C13": Placement(57.0, 52.0, 90, "B"),
    "R13": Placement(50.0, 53.0, 90, "B"),
    "R14": Placement(50.0, 58.5, 90, "B"),
    "Q2": Placement(54.5, 56.5),
    "J4": Placement(55.5, 64.4, 180),

    # Addressable strip data resistor and three-pole output.
    "R15": Placement(61.5, 58.0, 0, "B"),
    "J5": Placement(76.0, 64.4, 180),
}


REFERENCE_OFFSETS: dict[str, tuple[float, float]] = {
    "J1": (5.0, 0.0),
    "U1": (0.0, -10.8),
    "U2": (0.0, 7.0),
    "J2": (0.0, 2.5),
    "J3": (-1.7, -5.0),
    "J4": (-1.7, -5.0),
    "J5": (-3.5, -5.0),
    "J6": (0.0, -3.2),
    "J7": (0.0, -3.2),
    "J8": (0.0, -3.2),
    "Q1": (0.0, -3.8),
    "Q2": (0.0, -3.8),
    "U3": (0.0, -2.8),
    "U4": (0.0, -2.8),
    "C1": (0.0, 3.5),
    "C2": (0.0, 3.5),
    "C3": (0.0, -3.5),
    "C8": (-2.0, 0.0),
    "C6": (-2.0, 0.0),
    "C7": (-2.0, 0.0),
    "C9": (2.0, 0.0),
    "C10": (2.0, 0.0),
    "C11": (-1.5, 1.0),
    "C12": (-1.0, -2.7),
    "C13": (-2.0, 0.0),
    "D1": (-2.3, 0.0),
    "R16": (-2.0, 0.0),
    "R7": (0.0, -2.4),
    "R8": (-2.0, 0.0),
    "R9": (-2.0, 0.0),
    "R10": (-2.0, 0.0),
    "R11": (0.0, 2.2),
    "R12": (-2.0, 0.0),
    "R13": (2.0, -2.0),
    "R14": (-1.2, 3.0),
}

HIDDEN_REFERENCES = {"J2", "J3", "J4", "J5"}


def mm(value: float) -> int:
    return pcbnew.FromMM(value)


def point(x: float, y: float) -> pcbnew.VECTOR2I:
    return pcbnew.VECTOR2I(mm(x), mm(y))


def add_outline(board: pcbnew.BOARD) -> None:
    corners = (
        (BOARD_LEFT, BOARD_TOP),
        (BOARD_RIGHT, BOARD_TOP),
        (BOARD_RIGHT, BOARD_BOTTOM),
        (BOARD_LEFT, BOARD_BOTTOM),
    )
    for start, end in zip(corners, corners[1:] + corners[:1]):
        edge = pcbnew.PCB_SHAPE(board)
        edge.SetShape(pcbnew.SHAPE_T_SEGMENT)
        edge.SetStart(point(*start))
        edge.SetEnd(point(*end))
        edge.SetLayer(pcbnew.Edge_Cuts)
        edge.SetWidth(mm(0.05))
        board.Add(edge)


def add_text(
    board: pcbnew.BOARD,
    value: str,
    x: float,
    y: float,
    *,
    layer: int = pcbnew.F_SilkS,
    size: float = 0.9,
    rotation: float = 0.0,
) -> None:
    item = pcbnew.PCB_TEXT(board)
    item.SetText(value)
    item.SetPosition(point(x, y))
    item.SetLayer(layer)
    item.SetTextSize(point(size, size))
    item.SetTextThickness(mm(max(0.12, size * 0.15)))
    item.SetTextAngle(pcbnew.EDA_ANGLE(rotation, pcbnew.DEGREES_T))
    board.Add(item)


def parse_netlist(
    xml_path: Path,
) -> tuple[list[dict[str, object]], list[tuple[str, list[tuple[str, str]]]]]:
    root = ET.parse(xml_path).getroot()
    components: list[dict[str, object]] = []
    for component in root.findall("./components/comp"):
        footprint = component.findtext("footprint") or ""
        if not footprint:
            continue
        fields = {
            field.attrib["name"]: field.text or ""
            for field in component.findall("./fields/field")
        }
        components.append(
            {
                "ref": component.attrib["ref"],
                "value": component.findtext("value") or "",
                "footprint": footprint,
                "uuid": component.findtext("tstamps") or "",
                "description": component.findtext("description") or "",
                "fields": fields,
                "dnp": component.find("./property[@name='dnp']") is not None,
            }
        )

    nets: list[tuple[str, list[tuple[str, str]]]] = []
    for net in root.findall("./nets/net"):
        nodes = [(node.attrib["ref"], node.attrib["pin"]) for node in net.findall("node")]
        nets.append((net.attrib["name"], nodes))
    return components, nets


def load_footprint(project_dir: Path, footprint_id: str) -> pcbnew.FOOTPRINT:
    library, name = footprint_id.split(":", 1)
    if library == "Zigbee_LED_Controller":
        library_path = project_dir / "Zigbee_LED_Controller.pretty"
    else:
        library_path = KICAD_FOOTPRINT_ROOT / f"{library}.pretty"
    if not library_path.is_dir():
        raise FileNotFoundError(f"KiCad footprint library not found: {library_path}")
    footprint = pcbnew.FootprintLoad(os.fspath(library_path), name)
    if footprint is None:
        raise FileNotFoundError(f"KiCad footprint not found: {footprint_id}")
    footprint.SetFPIDAsString(footprint_id)
    return footprint


def configure_board(board: pcbnew.BOARD, output_path: Path) -> None:
    board.SetGenerator("pcbnew")
    board.SetCopperLayerCount(2)
    board.SetFileName(os.fspath(output_path))

    title = board.GetTitleBlock()
    title.SetTitle("ESP32-C6 Zigbee LED controller — component placement")
    title.SetCompany("VlasovLabTech")
    title.SetRevision("0.2-placement")
    title.SetDate("2026-08-27")
    title.SetComment(0, "58 x 48 mm, two layers, two-sided component placement only")
    title.SetComment(1, "No tracks, vias, copper pours, or mounting holes")
    board.SetTitleBlock(title)

    settings = board.GetDesignSettings()
    settings.SetBoardThickness(mm(1.6))


def add_board_labels(board: pcbnew.BOARD) -> None:
    add_text(board, "VL ZIGBEE LED", 30.5, 22.0, size=1.0)
    add_text(board, "12V IN", 22.0, 31.5, size=0.8, rotation=90)
    add_text(board, "UART", 27.5, 65.5, size=0.8)
    add_text(board, "EP1 PWM", 42.3, 66.5, size=0.8)
    add_text(board, "EP2 PWM", 53.8, 66.5, size=0.8)
    add_text(board, "EP3 ARGB", 71.4, 66.5, size=0.8)
    add_text(board, "STATUS", 72.5, 54.0, size=0.8)
    add_text(board, "PLACEMENT ONLY — NO ROUTING", 33.0, 66.3, layer=pcbnew.Cmts_User, size=0.8)


def build_board(project_dir: Path, xml_path: Path, output_path: Path) -> pcbnew.BOARD:
    components, nets = parse_netlist(xml_path)
    component_refs = {str(component["ref"]) for component in components}
    missing_placements = sorted(component_refs - PLACEMENTS.keys())
    extra_placements = sorted(PLACEMENTS.keys() - component_refs)
    if missing_placements or extra_placements:
        raise ValueError(
            f"Placement table mismatch; missing={missing_placements}, extra={extra_placements}"
        )

    board = pcbnew.BOARD()
    configure_board(board, output_path)

    net_objects: dict[str, pcbnew.NETINFO_ITEM] = {}
    node_to_net: dict[tuple[str, str], str] = {}
    for code, (net_name, nodes) in enumerate(nets, start=1):
        net_item = pcbnew.NETINFO_ITEM(board, net_name, code)
        board.Add(net_item)
        net_objects[net_name] = net_item
        for node in nodes:
            if node in node_to_net:
                raise ValueError(f"Duplicate net assignment for {node}")
            node_to_net[node] = net_name

    for component in components:
        ref = str(component["ref"])
        placement = PLACEMENTS[ref]
        footprint_id = str(component["footprint"])
        footprint = load_footprint(project_dir, footprint_id)
        footprint.SetReference(ref)
        footprint.SetValue(str(component["value"]))
        footprint.SetPosition(point(placement.x, placement.y))
        footprint.SetOrientationDegrees(placement.rotation)
        footprint.SetSheetname("/")
        footprint.SetSheetfile(f"{PROJECT_NAME}.kicad_sch")
        if component["uuid"]:
            footprint.SetPath(pcbnew.KIID_PATH(str(component["uuid"])))
        if bool(component["dnp"]) and hasattr(footprint, "SetDNP"):
            footprint.SetDNP(True)

        for field_name, field_value in dict(component["fields"]).items():
            footprint.SetField(field_name, field_value)
            footprint.GetField(field_name).SetVisible(False)
        footprint.SetField("Description", str(component["description"]))
        footprint.GetField("Description").SetVisible(False)

        board.Add(footprint)
        if placement.side == "B":
            footprint.Flip(footprint.GetPosition(), False)
        elif placement.side != "F":
            raise ValueError(f"Unsupported PCB side {placement.side!r} for {ref}")

        footprint.Reference().SetVisible(ref not in HIDDEN_REFERENCES)
        footprint.Reference().SetTextSize(point(0.8, 0.8))
        footprint.Reference().SetTextThickness(mm(0.12))
        offset_x, offset_y = REFERENCE_OFFSETS.get(ref, (0.0, -2.4))
        footprint.Reference().SetPosition(point(placement.x + offset_x, placement.y + offset_y))
        footprint.Value().SetVisible(False)
        footprint_pad_numbers = {pad.GetNumber() for pad in footprint.Pads() if pad.GetNumber()}
        schematic_pad_numbers = {
            pin for component_ref, pin in node_to_net if component_ref == ref
        }
        missing_pads = sorted(schematic_pad_numbers - footprint_pad_numbers)
        if missing_pads:
            raise ValueError(
                f"{ref} footprint {footprint_id} is missing schematic pads {missing_pads}"
            )

        for pad in footprint.Pads():
            net_name = node_to_net.get((ref, pad.GetNumber()))
            if net_name is not None:
                pad.SetNet(net_objects[net_name])

    add_outline(board)
    add_board_labels(board)

    if board.GetCopperLayerCount() != 2:
        raise AssertionError("Board must have exactly two copper layers")
    if list(board.GetTracks()):
        raise AssertionError("Placement-only board unexpectedly contains tracks or vias")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pcbnew.SaveBoard(os.fspath(output_path), board)
    return board


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate placement-only Zigbee LED controller PCB")
    parser.add_argument("--project-dir", type=Path, default=PROJECT_DIR)
    args = parser.parse_args()
    project_dir = args.project_dir.resolve()
    xml_path = project_dir / f"{PROJECT_NAME}.xml"
    if not xml_path.is_file():
        xml_path = project_dir / "exports" / xml_path.name
    output_path = project_dir / f"{PROJECT_NAME}.kicad_pcb"
    board = build_board(project_dir, xml_path, output_path)
    print(
        f"{output_path} | board={BOARD_RIGHT - BOARD_LEFT:g}x{BOARD_BOTTOM - BOARD_TOP:g} mm "
        f"footprints={len(list(board.GetFootprints()))} "
        f"nets={board.GetNetInfo().GetNetCount() - 1} "
        f"layers={board.GetCopperLayerCount()} tracks={len(list(board.GetTracks()))}"
    )


if __name__ == "__main__":
    main()
