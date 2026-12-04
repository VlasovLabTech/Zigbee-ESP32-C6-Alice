from __future__ import annotations

import argparse
import json
import math
import os
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path


PROJECT_NAME = "Zigbee_LED_Controller"
PROJECT_DIR = Path(__file__).resolve().parents[2] / "hardware" / "zigbee_led_controller"
KICAD_SYMBOL_ROOT = Path(os.environ.get(
    "KICAD10_SYMBOL_DIR", r"C:\Program Files\KiCad\10.0\share\kicad\symbols"
))
NAMESPACE = uuid.UUID("bb541eb8-9348-4850-926a-9d2358dceaf4")


def uid(key: str) -> str:
    return str(uuid.uuid5(NAMESPACE, key))


def num(value: float | int) -> str:
    rounded = round(float(value), 6)
    if rounded == 0:
        return "0"
    return f"{rounded:g}"


def snap(value: float, grid: float = 1.27) -> float:
    return round(round(value / grid) * grid, 6)


def quote(value: object) -> str:
    text = str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\r", " ").replace("\n", " ")
    return f'"{text}"'


def effects(size: float = 1.27, *, hidden: bool = False, justify: str = "", italic: bool = False) -> str:
    font_extra = " (italic yes)" if italic else ""
    justify_text = f" (justify {justify})" if justify else ""
    hidden_text = " (hide yes)" if hidden else ""
    return f"(effects (font (size {num(size)} {num(size)}){font_extra}){justify_text}{hidden_text})"


def balanced_block(text: str, start: int) -> str:
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    raise ValueError(f"Unbalanced S-expression at offset {start}")


def extract_symbol(text: str, name: str) -> str:
    pattern = re.compile(rf"(?m)^[ \t]*\(symbol\s+{re.escape(quote(name))}(?=\s)")
    match = pattern.search(text)
    if not match:
        raise KeyError(f"Symbol {name!r} not found")
    start = text.find("(", match.start())
    return balanced_block(text, start)


@dataclass(frozen=True)
class Pin:
    number: str
    name: str
    x: float
    y: float
    rotation: int
    electrical_type: str


@dataclass(frozen=True)
class SymbolSpec:
    library: str
    name: str
    base_name: str
    raw: str
    pins: dict[str, Pin]

    @property
    def lib_id(self) -> str:
        return f"{self.library}:{self.name}"


def parse_pin_blocks(raw: str) -> dict[str, Pin]:
    pins: dict[str, Pin] = {}
    cursor = 0
    while True:
        match = re.search(r"\(pin\s+([^\s()]+)\s+([^\s()]+)", raw[cursor:])
        if not match:
            break
        start = cursor + match.start()
        block = balanced_block(raw, start)
        at_match = re.search(r"\(at\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?\d+)\)", block)
        number_match = re.search(r'\(number\s+"([^"]+)"', block)
        name_match = re.search(r'\(name\s+"([^"]*)"', block)
        if at_match and number_match:
            number = number_match.group(1)
            pins[number] = Pin(
                number=number,
                name=name_match.group(1) if name_match else "",
                x=float(at_match.group(1)),
                y=float(at_match.group(2)),
                rotation=int(at_match.group(3)),
                electrical_type=match.group(1),
            )
        cursor = start + len(block)
    if not pins:
        raise ValueError("No pins found in symbol definition")
    return pins


def property_blocks(raw: str) -> list[tuple[str, str]]:
    result: list[tuple[str, str]] = []
    cursor = 0
    while True:
        match = re.search(r'\(property\s+"([^"]+)"', raw[cursor:])
        if not match:
            break
        start = cursor + match.start()
        block = balanced_block(raw, start)
        result.append((match.group(1), block))
        cursor = start + len(block)
    return result


def apply_property_overrides(base_raw: str, override_raw: str) -> str:
    result = base_raw
    for name, replacement in property_blocks(override_raw):
        pattern = re.compile(rf'\(property\s+{re.escape(quote(name))}(?=\s)')
        match = pattern.search(result)
        if match:
            start = match.start()
            previous = balanced_block(result, start)
            result = result[:start] + replacement + result[start + len(previous) :]
        else:
            result = result[:-1] + "\n\t\t" + replacement + "\n\t)"
    return result


def load_symbol(library: str, name: str) -> SymbolSpec:
    path = KICAD_SYMBOL_ROOT / f"{library}.kicad_sym"
    text = path.read_text(encoding="utf-8")
    current = name
    seen: set[str] = set()
    chain: list[str] = []
    while True:
        if current in seen:
            raise ValueError(f"Circular symbol inheritance: {library}:{name}")
        seen.add(current)
        raw = extract_symbol(text, current)
        chain.append(raw)
        parent = re.search(r'\(extends\s+"([^"]+)"\)', raw)
        if not parent:
            break
        current = parent.group(1)
    flattened = chain[-1]
    for override in reversed(chain[:-1]):
        flattened = apply_property_overrides(flattened, override)
    return SymbolSpec(library, name, current, flattened, parse_pin_blocks(flattened))


def pin_block(number: str, name: str, electrical_type: str, x: float, y: float, rotation: int) -> str:
    return f'''\t\t(pin {electrical_type} line
\t\t\t(at {num(x)} {num(y)} {rotation})
\t\t\t(length 2.54)
\t\t\t(name {quote(name)} {effects()})
\t\t\t(number {quote(number)} {effects()})
\t\t)'''


def make_custom_symbol(
    name: str,
    reference: str,
    width: float,
    height: float,
    pins: list[tuple[str, str, str, float, float, int]],
    description: str,
) -> SymbolSpec:
    pin_text = "\n".join(pin_block(*pin) for pin in pins)
    raw = f'''(symbol {quote(name)}
\t(pin_names (offset 1.016))
\t(exclude_from_sim no)
\t(in_bom yes)
\t(on_board yes)
\t(property "Reference" {quote(reference)} (at 0 {num(height / 2 + 3.81)} 0) {effects()})
\t(property "Value" {quote(name)} (at 0 {num(-height / 2 - 3.81)} 0) {effects()})
\t(property "Footprint" "" (at 0 0 0) {effects(hidden=True)})
\t(property "Datasheet" "" (at 0 0 0) {effects(hidden=True)})
\t(property "Description" {quote(description)} (at 0 0 0) {effects(hidden=True)})
\t(symbol {quote(name + "_0_1")}
\t\t(rectangle
\t\t\t(start {num(-width / 2)} {num(height / 2)})
\t\t\t(end {num(width / 2)} {num(-height / 2)})
\t\t\t(stroke (width 0.254) (type default))
\t\t\t(fill (type background))
\t\t)
\t)
\t(symbol {quote(name + "_1_1")}
{pin_text}
\t)
)'''
    return SymbolSpec("Zigbee_LED_Controller", name, name, raw, parse_pin_blocks(raw))


def load_specs() -> dict[str, SymbolSpec]:
    standard = {
        "R": load_symbol("Device", "R"),
        "C": load_symbol("Device", "C"),
        "CPOL": load_symbol("Device", "C_Polarized"),
        "LED": load_symbol("Device", "LED"),
        "CONN2": load_symbol("Connector_Generic", "Conn_01x02"),
        "CONN3": load_symbol("Connector_Generic", "Conn_01x03"),
        "CONN2X3": load_symbol("Connector_Generic", "Conn_02x03_Odd_Even"),
        "GND": load_symbol("power", "GND"),
        "3V3": load_symbol("power", "+3V3"),
        "12V": load_symbol("power", "+12V"),
        "PWR_FLAG": load_symbol("power", "PWR_FLAG"),
    }

    left_esp = [
        ("2", "3V3", "power_in"), ("3", "EN", "input"),
        ("4", "IO4", "bidirectional"), ("5", "IO5", "bidirectional"),
        ("6", "IO6", "bidirectional"), ("7", "IO7", "bidirectional"),
        ("8", "IO0", "bidirectional"), ("9", "IO1", "bidirectional"),
        ("10", "IO8", "bidirectional"), ("11", "IO10", "bidirectional"),
        ("12", "IO11", "bidirectional"), ("13", "IO12", "bidirectional"),
        ("14", "IO13", "bidirectional"), ("1", "GND", "power_in"),
    ]
    right_esp = [
        ("28", "GND", "power_in"), ("27", "IO2", "bidirectional"),
        ("26", "IO3", "bidirectional"), ("25", "TXD0", "output"),
        ("24", "RXD0", "input"), ("23", "IO15", "bidirectional"),
        ("22", "NC", "no_connect"), ("21", "IO23", "bidirectional"),
        ("20", "IO22", "bidirectional"), ("19", "IO21", "bidirectional"),
        ("18", "IO20", "bidirectional"), ("17", "IO19", "bidirectional"),
        ("16", "IO18", "bidirectional"), ("15", "IO9", "bidirectional"),
        ("29", "EPAD", "power_in"),
    ]
    esp_pins: list[tuple[str, str, str, float, float, int]] = []
    for index, (number, name, kind) in enumerate(left_esp):
        esp_pins.append((number, name, kind, -25.4, 17.78 - index * 2.54, 0))
    for index, (number, name, kind) in enumerate(right_esp):
        esp_pins.append((number, name, kind, 25.4, 17.78 - index * 2.54, 180))

    standard["ESP"] = make_custom_symbol(
        "ESPC6-32-N4", "U", 45.72, 40.64, esp_pins,
        "DOIT ESPC6-32-N4, pin-compatible with ESP32-C6-WROOM-1; 4 MB flash",
    )
    standard["MINI360"] = make_custom_symbol(
        "Mini360_MP2307DN", "U", 15.24, 10.16,
        [
            ("1", "IN+", "power_in", -10.16, 2.54, 0),
            ("2", "IN-", "passive", -10.16, -2.54, 0),
            ("3", "OUT+", "power_out", 10.16, 2.54, 180),
            ("4", "OUT-", "passive", 10.16, -2.54, 180),
        ],
        "Mini360 adjustable buck-converter module based on MP2307DN",
    )
    standard["UCC"] = make_custom_symbol(
        "UCC27517DBVR", "U", 12.7, 10.16,
        [
            ("1", "IN-", "input", -8.89, 2.54, 0),
            ("3", "IN+", "input", -8.89, -2.54, 0),
            ("4", "OUT", "output", 8.89, 0, 180),
            ("5", "VDD", "power_in", 0, 7.62, 270),
            ("2", "GND", "power_in", 0, -7.62, 90),
        ],
        "Texas Instruments 4 A low-side gate driver, SOT-23-5 DBV",
    )
    standard["MOSFET"] = make_custom_symbol(
        "BSC014N04LS", "Q", 10.16, 10.16,
        [
            ("1", "S", "passive", 0, -7.62, 90),
            ("2", "S", "passive", 0, -7.62, 90),
            ("3", "S", "passive", 0, -7.62, 90),
            ("4", "G", "input", -7.62, 0, 0),
            ("5", "D", "passive", 7.62, 0, 180),
            ("6", "D", "passive", 7.62, 0, 180),
            ("7", "D", "passive", 7.62, 0, 180),
            ("8", "D", "passive", 7.62, 0, 180),
        ],
        "Infineon OptiMOS 40 V N-channel MOSFET, PG-TDSON-8",
    )
    standard["PMOS_HIGH_SIDE"] = make_custom_symbol(
        "IPD068P03L3G", "Q", 10.16, 10.16,
        [
            ("3", "S", "passive", 0, -7.62, 90),
            ("1", "G", "input", -7.62, 0, 0),
            ("2", "D", "passive", 7.62, 0, 180),
        ],
        "HXY -30 V P-channel MOSFET, 8.8 mOhm, TO-252/DPAK",
    )
    standard["NMOS_SMALL"] = make_custom_symbol(
        "2N7002", "Q", 7.62, 7.62,
        [
            ("1", "G", "input", -6.35, 0, 0),
            ("2", "S", "passive", 0, -6.35, 90),
            ("3", "D", "passive", 0, 6.35, 270),
        ],
        "60 V small-signal N-channel MOSFET, SOT-23",
    )
    return standard


def embedded_definition(spec: SymbolSpec) -> str:
    raw = spec.raw
    raw = raw.replace(f'(symbol "{spec.base_name}"', f'(symbol "{spec.lib_id}"', 1)
    raw = raw.replace(f'(symbol "{spec.base_name}_', f'(symbol "{spec.name}_')
    return "\n".join("\t\t" + line.lstrip() for line in raw.splitlines())


@dataclass
class Component:
    key: str
    reference: str
    value: str
    x: float
    y: float
    rotation: int = 0
    footprint: str = ""
    datasheet: str = ""
    description: str = ""
    properties: dict[str, str] = field(default_factory=dict)
    in_bom: bool = True
    on_board: bool = True
    dnp: bool = False
    ref_at: tuple[float, float, int] | None = None
    value_at: tuple[float, float, int] | None = None


@dataclass
class Schematic:
    specs: dict[str, SymbolSpec]
    root_uuid: str = field(default_factory=lambda: uid("schematic-root"))
    components: list[Component] = field(default_factory=list)
    items: list[str] = field(default_factory=list)
    _power_index: int = 1

    def add(self, component: Component) -> Component:
        component.x = snap(component.x)
        component.y = snap(component.y)
        self.components.append(component)
        return component

    def component_pin(self, component: Component, number: str) -> tuple[float, float]:
        pin = self.specs[component.key].pins[number]
        local_x = pin.x
        local_y = -pin.y
        angle = math.radians(component.rotation)
        dx = local_x * math.cos(angle) + local_y * math.sin(angle)
        dy = -local_x * math.sin(angle) + local_y * math.cos(angle)
        return round(component.x + dx, 6), round(component.y + dy, 6)

    def wire(self, key: str, *points: tuple[float, float]) -> None:
        snapped = [(snap(point[0]), snap(point[1])) for point in points]
        for index, (start, end) in enumerate(zip(snapped, snapped[1:]), start=1):
            self.items.append(f'''\t(wire
\t\t(pts (xy {num(start[0])} {num(start[1])}) (xy {num(end[0])} {num(end[1])}))
\t\t(stroke (width 0) (type default))
\t\t(uuid "{uid(f"wire:{key}:{index}")}")
\t)''')

    def label(self, key: str, name: str, at: tuple[float, float], rotation: int = 0) -> None:
        at = (snap(at[0]), snap(at[1]))
        justify = "left bottom" if rotation in {0, 90} else "right bottom"
        self.items.append(f'''\t(label {quote(name)}
\t\t(at {num(at[0])} {num(at[1])} {rotation})
\t\t(fields_autoplaced yes)
\t\t{effects(justify=justify)}
\t\t(uuid "{uid("label:" + key)}")
\t)''')

    def no_connect(self, key: str, at: tuple[float, float]) -> None:
        at = (snap(at[0]), snap(at[1]))
        self.items.append(f'''\t(no_connect
\t\t(at {num(at[0])} {num(at[1])})
\t\t(uuid "{uid("no-connect:" + key)}")
\t)''')

    def note(self, key: str, value: str, x: float, y: float, size: float = 1.27, italic: bool = False) -> None:
        self.items.append(f'''\t(text {quote(value)}
\t\t(exclude_from_sim no)
\t\t(at {num(x)} {num(y)} 0)
\t\t{effects(size, justify="left bottom", italic=italic)}
\t\t(uuid "{uid("text:" + key)}")
\t)''')

    def power(self, key: str, rail_key: str, at: tuple[float, float], rotation: int = 0) -> Component:
        reference = f"#PWR{self._power_index:03d}"
        self._power_index += 1
        return self.add(Component(rail_key, reference, self.specs[rail_key].name, at[0], at[1], rotation=rotation,
                                  in_bom=False, on_board=False, description=f"Power symbol {self.specs[rail_key].name}"))

    def pwr_flag(self, key: str, at: tuple[float, float]) -> Component:
        reference = f"#FLG{self._power_index:03d}"
        self._power_index += 1
        return self.add(Component("PWR_FLAG", reference, "PWR_FLAG", at[0], at[1], in_bom=False, on_board=False))

    def instance(self, component: Component) -> str:
        spec = self.specs[component.key]
        is_power = component.reference.startswith("#")
        ref_at = component.ref_at or (component.x, component.y - 6.35, 0)
        value_at = component.value_at or (component.x, component.y + 6.35, 0)
        pin_lines = "\n".join(
            f'\t\t(pin {quote(number)} (uuid "{uid(f"pin:{component.reference}:{number}")}"))'
            for number in sorted(spec.pins, key=lambda item: (not item.isdigit(), int(item) if item.isdigit() else item))
        )
        custom_properties = "\n".join(
            f'\t\t(property {quote(name)} {quote(value)} (at {num(component.x)} {num(component.y)} 0) {effects(hidden=True)})'
            for name, value in component.properties.items()
        )
        return f'''\t(symbol
\t\t(lib_id {quote(spec.lib_id)})
\t\t(at {num(component.x)} {num(component.y)} {component.rotation})
\t\t(unit 1)
\t\t(exclude_from_sim no)
\t\t(in_bom {"yes" if component.in_bom else "no"})
\t\t(on_board {"yes" if component.on_board else "no"})
\t\t(dnp {"yes" if component.dnp else "no"})
\t\t(fields_autoplaced yes)
\t\t(uuid "{uid(f"component:{component.reference}")}")
\t\t(property "Reference" {quote(component.reference)} (at {num(ref_at[0])} {num(ref_at[1])} {ref_at[2]}) {effects(hidden=is_power)})
\t\t(property "Value" {quote(component.value)} (at {num(value_at[0])} {num(value_at[1])} {value_at[2]}) {effects(hidden=is_power and component.key not in {"GND", "3V3", "12V"})})
\t\t(property "Footprint" {quote(component.footprint)} (at {num(component.x)} {num(component.y)} 0) {effects(hidden=True)})
\t\t(property "Datasheet" {quote(component.datasheet)} (at {num(component.x)} {num(component.y)} 0) {effects(hidden=True)})
\t\t(property "Description" {quote(component.description)} (at {num(component.x)} {num(component.y)} 0) {effects(hidden=True)})
{custom_properties}
{pin_lines}
\t\t(instances
\t\t\t(project ""
\t\t\t\t(path "/{self.root_uuid}" (reference {quote(component.reference)}) (unit 1))
\t\t\t)
\t\t)
\t)'''

    def render(self) -> str:
        used_keys = list(dict.fromkeys(component.key for component in self.components))
        embedded = "\n".join(embedded_definition(self.specs[key]) for key in used_keys)
        instances = "\n".join(self.instance(component) for component in self.components)
        return f'''(kicad_sch
\t(version 20250114)
\t(generator "eeschema")
\t(generator_version "10.0")
\t(uuid "{self.root_uuid}")
\t(paper "A3")
\t(title_block
\t\t(title "ESP32-C6 Zigbee LED controller: 2 Dimmable + 1 ARGB")
\t\t(date "2026-08-27")
\t\t(rev "0.1")
\t\t(company "VlasovLabTech")
\t\t(comment 1 "12 V input; EP1/EP2 3 A dimmable outputs; EP3 switched 12 V + experimental 3.3 V ARGB DATA")
\t\t(comment 2 "No fuse, reverse-polarity protection, TVS or test points in revision 0.1")
\t)
\t(lib_symbols
{embedded}
\t)
{chr(10).join(self.items)}
{instances}
\t(sheet_instances
\t\t(path "/" (page "1"))
\t)
\t(embedded_fonts no)
)
'''


def horizontal_passive(sch: Schematic, key: str, reference: str, value: str, center: tuple[float, float],
                       footprint: str, description: str = "", dnp: bool = False) -> Component:
    return sch.add(Component(key, reference, value, center[0], center[1], rotation=90, footprint=footprint,
                             description=description, dnp=dnp,
                             ref_at=(center[0], center[1] - 3.81, 0), value_at=(center[0], center[1] + 3.81, 0)))


def vertical_passive(sch: Schematic, key: str, reference: str, value: str, center: tuple[float, float],
                     footprint: str, description: str = "", dnp: bool = False) -> Component:
    return sch.add(Component(key, reference, value, center[0], center[1], footprint=footprint,
                             description=description, dnp=dnp,
                             ref_at=(center[0] + 3.81, center[1] - 1.27, 0), value_at=(center[0] + 3.81, center[1] + 1.27, 0)))


R0805_HAND = "Resistor_SMD:R_0805_2012Metric_Pad1.20x1.40mm_HandSolder"
C0805_HAND = "Capacitor_SMD:C_0805_2012Metric_Pad1.18x1.45mm_HandSolder"
C1206_HAND = "Capacitor_SMD:C_1206_3216Metric_Pad1.33x1.80mm_HandSolder"
CPOL_220 = "Capacitor_Tantalum_SMD:CP_EIA-7343-31_Kemet-D_HandSolder"
LED0805_HAND = "LED_SMD:LED_0805_2012Metric_Pad1.15x1.40mm_HandSolder"
HEADER_1X2 = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
HEADER_2X3 = "Connector_PinHeader_2.54mm:PinHeader_2x03_P2.54mm_Vertical"
TB2 = "Zigbee_LED_Controller:TerminalBlock_WJ350_1x02_P3.5mm"
TB3 = "Zigbee_LED_Controller:TerminalBlock_WJ350_1x03_P3.5mm"


def add_power_cap(sch: Schematic, cap: Component, rail: str, key: str) -> None:
    sch.power(f"{key}_rail", rail, sch.component_pin(cap, "1"))
    sch.power(f"{key}_gnd", "GND", sch.component_pin(cap, "2"))


def build_schematic(specs: dict[str, SymbolSpec]) -> Schematic:
    sch = Schematic(specs)
    sch.note("title", "ZIGBEE LED CONTROLLER — ESP32-C6 / 2×DIMMABLE / 1×ARGB", 15, 15, 2.0)
    sch.note("power_head", "1. ПИТАНИЕ 12 В И MINI360 → 3,3 В", 15, 30, 1.4)
    sch.note("esp_head", "2. ESPC6-32-N4 / UART / BOOT", 130, 30, 1.4)
    sch.note("pwm1_head", "3. EP1 / DIMMABLE 1 / GPIO20 — ДО 3 А", 275, 30, 1.4)
    sch.note("pwm2_head", "4. EP2 / DIMMABLE 2 / GPIO21 — ДО 3 А", 275, 115, 1.4)
    sch.note("buttons_head", "5. ТРИ ВНЕШНИЕ КНОПКИ", 15, 155, 1.4)
    sch.note("argb_head", "6. ARGB: ВЕРХНИЙ КЛЮЧ +12 В / GPIO18", 145, 215, 1.4)
    sch.note("argb_pmos_alternatives", "ВАРИАНТЫ Q3: NCE40P40K / NCE30P30K / AOD409 / HXY20P03D", 235, 195, 0.9)

    # 12 V input and 3.3 V conversion.
    j1 = sch.add(Component("CONN2", "J1", "12V INPUT", 25, 55, footprint=TB2,
                           properties={"MPN": "WJ350-3.5-02P-14-00A", "Manufacturer": "Cixi Wanjie",
                                       "BOM Comments": "Catalog rating 10 A; design board input is <= 7 A"},
                           description="12 V board power input, 3.5 mm pitch terminal block"))
    sch.power("j1_12v", "12V", sch.component_pin(j1, "1"))
    sch.power("j1_gnd", "GND", sch.component_pin(j1, "2"))
    flag_12_at = (45.72, 48.26)
    sch.pwr_flag("input_12v_flag", flag_12_at)
    sch.power("input_12v_symbol", "12V", flag_12_at)
    flag_gnd_at = (45.72, 68.58)
    sch.pwr_flag("input_gnd_flag", flag_gnd_at)
    sch.power("input_gnd_symbol", "GND", flag_gnd_at)

    u1 = sch.add(Component("MINI360", "U1", "Mini360 / MP2307DN / 3.3V", 78, 58,
                           footprint="Zigbee_LED_Controller:Mini360_17.9x12_PRELIMINARY",
                           datasheet="https://www.monolithicpower.com/en/mp2307.html",
                           properties={"MPN": "Mini360_MP2307DN", "Manufacturer": "Generic",
                                       "BOM Comments": "Set and verify 3.3 V before installing ESP module"},
                           description="Adjustable Mini360 buck module; set output to 3.3 V"))
    sch.power("u1_vin", "12V", sch.component_pin(u1, "1"))
    sch.power("u1_gnd_in", "GND", sch.component_pin(u1, "2"))
    sch.power("u1_vout", "3V3", sch.component_pin(u1, "3"))
    sch.power("u1_gnd_out", "GND", sch.component_pin(u1, "4"))

    for index, x in enumerate((25, 45, 65), start=1):
        cap = vertical_passive(sch, "CPOL", f"C{index}", "220u/25V" if index < 3 else "220u/25V DNP",
                               (x, 95), CPOL_220,
                               "KYOCERA AVX 227E, 220 uF 25 V tantalum bulk capacitor; stripe is anode (+)",
                               dnp=index == 3)
        add_power_cap(sch, cap, "12V", f"bulk_{index}")
    c4 = vertical_passive(sch, "C", "C4", "10u/25V", (88, 95), C1206_HAND, "12 V ceramic bulk bypass")
    c5 = vertical_passive(sch, "C", "C5", "100n/50V", (105, 95), C0805_HAND, "12 V high-frequency bypass")
    add_power_cap(sch, c4, "12V", "c4")
    add_power_cap(sch, c5, "12V", "c5")
    sch.note("bulk_note", "C1,C2 установлены; C3 — DNP. Защит и test point'ов нет.", 15, 125, 0.95, italic=True)

    # ESP32-C6 module and local 3.3 V support.
    esp = sch.add(Component("ESP", "U2", "DOIT ESPC6-32-N4", 205, 95,
                            footprint="Zigbee_LED_Controller:ESP32-C6-WROOM-1_DOIT_ESPC6-32",
                            datasheet="https://documentation.espressif.com/esp32-c6-wroom-1_wroom-1u_datasheet_en.html",
                            properties={"MPN": "ESPC6-32-N4", "Manufacturer": "DOIT",
                                        "Flash": "4 MB", "Footprint Basis": "ESP32-C6-WROOM-1 compatible"},
                            description="DOIT ESP32-C6 module, 4 MB flash",
                            ref_at=(205, 69, 0), value_at=(205, 121, 0)))
    for number, key in (("2", "esp_3v3"),):
        sch.power(key, "3V3", sch.component_pin(esp, number))
    for number, key in (("1", "esp_gnd1"), ("28", "esp_gnd28"), ("29", "esp_epad")):
        sch.power(key, "GND", sch.component_pin(esp, number))

    # Keep the production board aligned with the nanoESP32-C6 bench profile:
    # GPIO18 controls the high-side 12 V switch for the addressable strip.
    # GPIO19 remains reserved; Dimmable 1/2 use GPIO20/21 and ARGB DATA uses
    # GPIO22. This also keeps the load outputs away from strapping/JTAG pins.
    esp_signals = {
        "3": "ESP_EN", "8": "BTN1_GPIO0", "9": "BTN2_GPIO1",
        "10": "BOOT_CFG_GPIO8", "15": "BOOT_GPIO9", "16": "ARGB_PWR_EN_GPIO18",
        "18": "EP1_DIMMABLE_GPIO20",
        "19": "EP2_DIMMABLE_GPIO21", "20": "EP3_ARGB_GPIO22", "24": "UART_RXD0",
        "25": "UART_TXD0", "27": "BTN3_GPIO2",
    }
    for number, name in esp_signals.items():
        # Net names face away from the module body, keeping the dense 28-pin
        # symbol readable in both KiCad and plotted PDF output.
        rotation = 0 if specs["ESP"].pins[number].x > 0 else 180
        sch.label(f"esp_{number}", name, sch.component_pin(esp, number), rotation=rotation)
    used_esp = {"1", "2", "3", "8", "9", "10", "15", "16", "18", "19", "20",
                "24", "25", "27", "28", "29"}
    for number in specs["ESP"].pins:
        if number not in used_esp:
            sch.no_connect(f"esp_unused_{number}", sch.component_pin(esp, number))

    for ref, x in (("C6", 135), ("C7", 150)):
        cap = vertical_passive(sch, "C", ref, "10u", (x, 70), C0805_HAND, "ESP32-C6 local bulk capacitor")
        add_power_cap(sch, cap, "3V3", ref.lower())
    c8 = vertical_passive(sch, "C", "C8", "100n", (165, 70), C0805_HAND, "ESP32-C6 high-frequency bypass")
    add_power_cap(sch, c8, "3V3", "c8")

    r1 = vertical_passive(sch, "R", "R1", "10k", (260, 55), R0805_HAND, "EN pull-up")
    sch.power("r1_top", "3V3", sch.component_pin(r1, "1"))
    r1_bottom = sch.component_pin(r1, "2")
    r1_label = (r1_bottom[0], r1_bottom[1] + 5.08)
    sch.wire("r1_en_drop", r1_bottom, r1_label)
    sch.label("r1_en", "ESP_EN", r1_label)
    c9 = vertical_passive(sch, "C", "C9", "1u", (275, 65), C0805_HAND, "EN power-on reset delay capacitor")
    sch.label("c9_en", "ESP_EN", sch.component_pin(c9, "1"))
    sch.power("c9_gnd", "GND", sch.component_pin(c9, "2"))

    r2 = vertical_passive(sch, "R", "R2", "10k", (260, 92), R0805_HAND, "GPIO8 boot-configuration pull-up")
    sch.power("r2_top", "3V3", sch.component_pin(r2, "1"))
    r2_bottom = sch.component_pin(r2, "2")
    r2_label = (r2_bottom[0], r2_bottom[1] + 5.08)
    sch.wire("r2_gpio8_drop", r2_bottom, r2_label)
    sch.label("r2_gpio8", "BOOT_CFG_GPIO8", r2_label)

    # Match the ESP32-C6-DevKitC-1 status-LED GPIO while preserving the GPIO8
    # boot strap. The ordinary LED is active-low: during reset this branch can
    # only bias GPIO8 toward 3.3 V, never toward the invalid low/low boot state.
    d1 = horizontal_passive(sch, "LED", "D1", "STATUS", (240, 112), LED0805_HAND,
                            "Ordinary 0805 status LED on GPIO8, active-low")
    sch.power("d1_anode_3v3", "3V3", sch.component_pin(d1, "2"))
    r16 = vertical_passive(sch, "R", "R16", "1k", (240, 128), R0805_HAND,
                           "GPIO8 status LED current-limiting resistor")
    sch.wire("status_led_series", sch.component_pin(d1, "1"), sch.component_pin(r16, "1"))
    sch.label("r16_gpio8", "BOOT_CFG_GPIO8", sch.component_pin(r16, "2"))
    sch.note("status_led_note", "D1: обычный LED на GPIO8, активный 0; R16 = 1 кОм.", 225, 145, 0.85,
             italic=True)

    r3 = vertical_passive(sch, "R", "R3", "10k", (275, 112), R0805_HAND, "GPIO9 normal-boot pull-up")
    sch.power("r3_top", "3V3", sch.component_pin(r3, "1"))
    r3_bottom = sch.component_pin(r3, "2")
    r3_label = (r3_bottom[0], r3_bottom[1] + 5.08)
    sch.wire("r3_gpio9_drop", r3_bottom, r3_label)
    sch.label("r3_gpio9", "BOOT_GPIO9", r3_label)

    j2 = sch.add(Component("CONN2X3", "J2", "UART PROGRAMMER 2x3", 185, 137, footprint=HEADER_2X3,
                           properties={"BOM Comments": "Normally unpopulated; plated 2.54 mm through-holes for pogo pins"},
                           description="UART programming header, 2x3, 2.54 mm pitch",
                           ref_at=(185, 127, 0), value_at=(185, 147, 0)))
    sch.power("j2_gnd", "GND", sch.component_pin(j2, "1"))
    sch.power("j2_3v3", "3V3", sch.component_pin(j2, "2"))
    sch.label("j2_tx", "UART_TXD0", sch.component_pin(j2, "3"), rotation=180)
    sch.label("j2_rx", "UART_RXD0", sch.component_pin(j2, "4"), rotation=0)
    sch.label("j2_boot", "BOOT_GPIO9", sch.component_pin(j2, "5"), rotation=180)
    sch.label("j2_en", "ESP_EN", sch.component_pin(j2, "6"), rotation=0)
    sch.note("uart_pinout", "J2: 1 GND | 2 3V3 | 3 ESP_TX | 4 ESP_RX | 5 BOOT(GPIO9) | 6 EN", 130, 155, 0.9)
    sch.note("uart_power", "Питать через J2 только внешними 3,3 В ≥ 500 мА и при отключённых 12 В.", 130, 161, 0.85, italic=True)

    # Three independent external dry-contact button headers.
    button_data = [
        ("J6", "BTN1", "BTN1_GPIO0", "R4", 175),
        ("J7", "BTN2", "BTN2_GPIO1", "R5", 200),
        ("J8", "BTN3", "BTN3_GPIO2", "R6", 225),
    ]
    for jref, value, net, rref, y in button_data:
        conn = sch.add(Component("CONN2", jref, value, 30, y, footprint=HEADER_1X2,
                                 description="External normally-open dry-contact button header"))
        sch.label(f"{jref}_signal", net, sch.component_pin(conn, "1"), rotation=180)
        sch.power(f"{jref}_gnd", "GND", sch.component_pin(conn, "2"))
        pull = vertical_passive(sch, "R", rref, "10k", (70, y), R0805_HAND, f"{value} pull-up")
        sch.power(f"{rref}_top", "3V3", sch.component_pin(pull, "1"))
        pull_bottom = sch.component_pin(pull, "2")
        pull_label = (pull_bottom[0], pull_bottom[1] + 5.08)
        sch.wire(f"{rref}_signal_drop", pull_bottom, pull_label)
        sch.label(f"{rref}_signal", net, pull_label)
    sch.note("button_note", "BTN1/GPIO0→EP1; BTN2/GPIO1→EP2; BTN3/GPIO2→EP3. Кнопки замыкают GPIO на GND.", 15, 250, 0.95, italic=True)

    def add_pwm_channel(channel: int, y: float, input_ref: str, pulldown_ref: str, driver_ref: str,
                        c100_ref: str, c1u_ref: str, gate_ref: str, gate_pd_ref: str,
                        mosfet_ref: str, connector_ref: str) -> None:
        gpio_number = {1: 20, 2: 21}[channel]
        gpio_net = f"EP{channel}_DIMMABLE_GPIO{gpio_number}"
        drv_in = f"DRV{channel}_IN"
        gate_net = f"GATE{channel}"
        switched = f"PWM{channel}_SW"

        r_in = horizontal_passive(sch, "R", input_ref, "100R", (292, y), R0805_HAND, "GPIO-to-driver series resistor")
        sch.label(f"{input_ref}_gpio", gpio_net, sch.component_pin(r_in, "1"), rotation=180)
        sch.label(f"{input_ref}_drv", drv_in, sch.component_pin(r_in, "2"))
        r_pd = vertical_passive(sch, "R", pulldown_ref, "10k", (305, y + 20), R0805_HAND, "Driver input pull-down")
        sch.label(f"{pulldown_ref}_top", drv_in, sch.component_pin(r_pd, "1"))
        sch.power(f"{pulldown_ref}_gnd", "GND", sch.component_pin(r_pd, "2"))

        drv = sch.add(Component("UCC", driver_ref, "UCC27517DBVR", 325, y,
                                footprint="Package_TO_SOT_SMD:SOT-23-5_HandSoldering",
                                datasheet="https://www.ti.com/lit/ds/symlink/ucc27517.pdf",
                                properties={"MPN": "UCC27517DBVR", "Manufacturer": "Texas Instruments"},
                                description="4 A low-side gate driver, SOT-23-5"))
        sch.power(f"{driver_ref}_inminus", "GND", sch.component_pin(drv, "1"))
        sch.label(f"{driver_ref}_inplus", drv_in, sch.component_pin(drv, "3"), rotation=180)
        sch.power(f"{driver_ref}_vdd", "12V", sch.component_pin(drv, "5"))
        sch.power(f"{driver_ref}_gnd", "GND", sch.component_pin(drv, "2"))

        c100 = vertical_passive(sch, "C", c100_ref, "100n", (316, y + 27), C0805_HAND, "UCC27517 local ceramic bypass")
        c1u = vertical_passive(sch, "C", c1u_ref, "1u", (336, y + 27), C0805_HAND, "UCC27517 local bulk bypass")
        add_power_cap(sch, c100, "12V", c100_ref.lower())
        add_power_cap(sch, c1u, "12V", c1u_ref.lower())

        r_gate = horizontal_passive(sch, "R", gate_ref, "10R", (352, y), R0805_HAND, "MOSFET gate resistor")
        sch.wire(f"{gate_ref}_from_driver", sch.component_pin(drv, "4"), sch.component_pin(r_gate, "1"))
        sch.label(f"{gate_ref}_gate", gate_net, sch.component_pin(r_gate, "2"))
        r_gate_pd = vertical_passive(sch, "R", gate_pd_ref, "47k", (362, y + 24), R0805_HAND, "MOSFET gate-source pull-down")
        sch.label(f"{gate_pd_ref}_top", gate_net, sch.component_pin(r_gate_pd, "1"))
        sch.power(f"{gate_pd_ref}_gnd", "GND", sch.component_pin(r_gate_pd, "2"))

        mosfet = sch.add(Component("MOSFET", mosfet_ref, "BSC014N04LS", 378, y,
                                   footprint="Zigbee_LED_Controller:Infineon_PG-TDSON-8_6.15x5.15mm_HandSolder_Pins1-8",
                                   datasheet="https://www.infineon.com/assets/row/public/documents/24/49/infineon-bsc014n04ls-datasheet-en.pdf",
                                   properties={"MPN": "BSC014N04LSATMA1", "Manufacturer": "Infineon",
                                               "BOM Comments": "Pending confirmation against marking on received package"},
                                   description="40 V N-channel MOSFET, MPN pending physical package confirmation"))
        sch.label(f"{mosfet_ref}_gate", gate_net, sch.component_pin(mosfet, "4"), rotation=180)
        sch.power(f"{mosfet_ref}_source", "GND", sch.component_pin(mosfet, "1"))
        sch.label(f"{mosfet_ref}_drain", switched, sch.component_pin(mosfet, "5"))

        conn = sch.add(Component("CONN2", connector_ref, f"EP{channel} DIMMABLE OUT", 405, y,
                                 footprint=TB2,
                                 properties={"MPN": "WJ350-3.5-02P-14-00A", "Manufacturer": "Cixi Wanjie",
                                             "BOM Comments": "Catalog rating 10 A"},
                                 description=f"Endpoint {channel} dimmable PWM output terminal"))
        sch.power(f"{connector_ref}_12v", "12V", sch.component_pin(conn, "1"))
        sch.label(f"{connector_ref}_sw", switched, sch.component_pin(conn, "2"), rotation=180)

    add_pwm_channel(1, 55, "R7", "R8", "U3", "C10", "C11", "R9", "R10", "Q1", "J3")
    add_pwm_channel(2, 140, "R11", "R12", "U4", "C12", "C13", "R13", "R14", "Q2", "J4")

    # High-side +12 V ON/OFF switch for the addressable strip. GPIO18 only
    # drives the gate of Q4 through R19; it never sees the 12 V gate domain.
    q3 = sch.add(Component("PMOS_HIGH_SIDE", "Q3", "IPD068P03L3G", 260, 210, rotation=180,
                           footprint="Package_TO_SOT_SMD:TO-252-2",
                           datasheet="https://static.chipdip.ru/lib/741/DOC046741309.pdf",
                           properties={"MPN": "IPD068P03L3G", "Manufacturer": "HXY",
                                       "BOM Comments": "Primary Q3; ChipDip item 8032677582; order multiple 20"},
                           description="-30 V P-channel high-side MOSFET, RDS(on) <= 8.8 mOhm at VGS=-10 V, DPAK"))
    sch.power("q3_source_12v", "12V", sch.component_pin(q3, "3"))
    sch.label("q3_drain", "ARGB_12V_SW", sch.component_pin(q3, "2"), rotation=180)
    sch.label("q3_gate", "ARGB_PWR_GATE", sch.component_pin(q3, "1"))

    r17 = vertical_passive(sch, "R", "R17", "100k", (220, 210), R0805_HAND,
                           "P-MOSFET gate-to-source pull-up; default OFF")
    sch.power("r17_top", "12V", sch.component_pin(r17, "1"))
    sch.label("r17_gate", "ARGB_PWR_GATE", sch.component_pin(r17, "2"))

    r18 = vertical_passive(sch, "R", "R18", "10k", (240, 225), R0805_HAND,
                           "P-MOSFET gate current-limiting resistor")
    sch.label("r18_gate", "ARGB_PWR_GATE", sch.component_pin(r18, "1"))
    sch.label("r18_sink", "ARGB_PWR_SINK", sch.component_pin(r18, "2"))

    q4 = sch.add(Component("NMOS_SMALL", "Q4", "2N7002", 270, 235,
                           footprint="Package_TO_SOT_SMD:SOT-23_Handsoldering",
                           datasheet="https://assets.nexperia.com/documents/data-sheet/2N7002.pdf",
                           properties={"MPN": "2N7002", "Manufacturer": "Nexperia"},
                           description="60 V N-channel level-shift MOSFET for high-side switch"))
    sch.label("q4_drain", "ARGB_PWR_SINK", sch.component_pin(q4, "3"))
    sch.power("q4_source_gnd", "GND", sch.component_pin(q4, "2"))
    sch.label("q4_gate", "ARGB_PWR_DRV", sch.component_pin(q4, "1"), rotation=180)

    r19 = horizontal_passive(sch, "R", "R19", "4.7k", (210, 235), R0805_HAND,
                             "GPIO18 isolation/current-limiting resistor")
    sch.label("r19_gpio18", "ARGB_PWR_EN_GPIO18", sch.component_pin(r19, "1"), rotation=180)
    sch.label("r19_drv", "ARGB_PWR_DRV", sch.component_pin(r19, "2"))
    r20 = vertical_passive(sch, "R", "R20", "100k", (240, 245), R0805_HAND,
                           "2N7002 gate pull-down; default OFF")
    sch.label("r20_drv", "ARGB_PWR_DRV", sch.component_pin(r20, "1"))
    sch.power("r20_gnd", "GND", sch.component_pin(r20, "2"))

    # Experimental direct 3.3 V data output for a three-wire 12 V addressable strip.
    r15 = horizontal_passive(sch, "R", "R15", "100R", (225, 240), R0805_HAND,
                             "Experimental 3.3 V ARGB data series resistor")
    sch.label("r15_gpio", "EP3_ARGB_GPIO22", sch.component_pin(r15, "1"), rotation=180)
    j5 = sch.add(Component("CONN3", "J5", "EP3 ARGB 12V / DATA / GND", 270, 240, footprint=TB3,
                           properties={"MPN": "WJ350-3.5-03P-14-00A", "Manufacturer": "Cixi Wanjie",
                                       "BOM Comments": "DATA level is experimental until tested with the actual 12 V strip"},
                           description="Three-wire 12 V addressable LED strip output"))
    sch.label("j5_12v_sw", "ARGB_12V_SW", sch.component_pin(j5, "1"), rotation=180)
    sch.wire("argb_data", sch.component_pin(r15, "2"), sch.component_pin(j5, "2"))
    sch.label("argb_data_name", "ARGB_DATA", sch.component_pin(j5, "2"), rotation=180)
    sch.power("j5_gnd", "GND", sch.component_pin(j5, "3"))
    r21 = vertical_passive(sch, "R", "R21", "10k", (275, 115), R0805_HAND,
                           "ARGB DATA pull-down for unpowered-strip default LOW")
    sch.label("r21_data", "ARGB_DATA", sch.component_pin(r21, "1"))
    sch.power("r21_gnd", "GND", sch.component_pin(r21, "2"))
    sch.note("argb_warning", "ЭКСПЕРИМЕНТАЛЬНО: DATA = 3,3 В через 100 Ом; подтвердить на фактической ленте.", 145, 265, 1.0, italic=True)

    sch.note("design_note1", "EP1=GPIO20, EP2=GPIO21: PWM 25 кГц / 11 бит. EP3 ARGB=GPIO22. Плата: 2×3 А, всего до 7 А.", 300, 215, 0.95)
    sch.note("design_note2", "UCC27517 питаются от 12 В; ESP и вся логика — от 3,3 В.", 300, 225, 0.95)
    sch.note("design_note3", "Q1/Q2: BSC014N04LS — окончательно сверить маркировку перед заказом PCB.", 300, 235, 0.95)
    return sch


def write_project_file(path: Path) -> None:
    project = {
        "board": {}, "boards": [], "cvpcb": {}, "erc": {}, "libraries": {},
        "meta": {"filename": path.name, "version": 1},
        "net_settings": {
            "classes": [{
                "bus_width": 12, "clearance": 0.2, "diff_pair_gap": 0.25,
                "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2, "line_style": 0,
                "microvia_diameter": 0.3, "microvia_drill": 0.1, "name": "Default",
                "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)",
                "track_width": 0.25, "via_diameter": 0.8, "via_drill": 0.4, "wire_width": 6,
            }],
            "meta": {"version": 3}, "net_colors": None, "netclass_assignments": None, "netclass_patterns": [],
        },
        "pcbnew": {}, "schematic": {}, "sheets": [], "text_variables": {},
    }
    path.write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")


def write_custom_symbol_library(path: Path, specs: dict[str, SymbolSpec]) -> None:
    custom = [spec.raw for spec in specs.values() if spec.library == "Zigbee_LED_Controller"]
    body = "\n".join("\t" + line for raw in custom for line in raw.splitlines())
    path.write_text(f"(kicad_symbol_lib (version 20231120) (generator kicad_symbol_editor)\n{body}\n)\n",
                    encoding="utf-8", newline="\n")


def terminal_footprint(name: str, pins: int) -> str:
    width = (pins - 1) * 3.5 + 3.5
    pads = []
    for index in range(pins):
        shape = "rect" if index == 0 else "circle"
        pads.append(f'  (pad "{index + 1}" thru_hole {shape} (at {num(index * 3.5)} 0) (size 2.4 2.4) (drill 1.2) (layers "*.Cu" "*.Mask"))')
    return f'''(footprint "{name}" (version 20240108) (generator pcbnew)
  (layer "F.Cu")
  (descr "Preliminary WJ350-compatible terminal block, 3.5 mm pitch; verify body before PCB fabrication")
  (attr through_hole)
  (fp_text reference "REF**" (at {num((pins - 1) * 1.75)} -4.5 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
  (fp_text value "{name}" (at {num((pins - 1) * 1.75)} 4.5 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (fp_rect (start -1.75 -3.3) (end {num(width - 1.75)} 3.3) (stroke (width 0.15) (type default)) (fill none) (layer "F.SilkS"))
  (fp_rect (start -1.75 -3.3) (end {num(width - 1.75)} 3.3) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
  (fp_rect (start -2 -3.55) (end {num(width - 1.5)} 3.55) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
  (fp_line (start -1.75 -3.3) (end -0.55 -3.3) (stroke (width 0.35) (type default)) (layer "F.SilkS"))
{chr(10).join(pads)}
)
'''


def mini360_footprint() -> str:
    return '''(footprint "Mini360_17.9x12_PRELIMINARY" (version 20240108) (generator pcbnew)
  (layer "F.Cu")
  (descr "PRELIMINARY Mini360 17.9 x 12 mm module footprint; verify pad centres and orientation on actual module")
  (attr through_hole)
  (fp_text reference "REF**" (at 0 -7.5 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
  (fp_text value "Mini360_17.9x12_PRELIMINARY" (at 0 7.5 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (fp_rect (start -8.95 -6) (end 8.95 6) (stroke (width 0.15) (type default)) (fill none) (layer "F.SilkS"))
  (fp_rect (start -8.95 -6) (end 8.95 6) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
  (fp_rect (start -9.25 -6.3) (end 9.25 6.3) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
  (fp_text user "IN" (at 0 -5) (layer "F.SilkS") (effects (font (size 0.9 0.9) (thickness 0.14))))
  (fp_text user "OUT" (at 0 5) (layer "F.SilkS") (effects (font (size 0.9 0.9) (thickness 0.14))))
  (fp_text user "+" (at 6.2 0 90) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.16))))
  (pad "1" thru_hole rect (at 7.65 -4.75) (size 2.2 2.2) (drill 1.1) (layers "*.Cu" "*.Mask"))
  (pad "2" thru_hole circle (at -7.65 -4.75) (size 2.2 2.2) (drill 1.1) (layers "*.Cu" "*.Mask"))
  (pad "3" thru_hole circle (at 7.65 4.75) (size 2.2 2.2) (drill 1.1) (layers "*.Cu" "*.Mask"))
  (pad "4" thru_hole circle (at -7.65 4.75) (size 2.2 2.2) (drill 1.1) (layers "*.Cu" "*.Mask"))
)
'''


def tdson_footprint() -> str:
    """Hand-solder-friendly BSC014N04LS footprint with physical pins 1..8.

    KiCad's stock Infineon PG-TDSON footprint merges every drain lead into pad
    number 5.  The schematic intentionally exposes physical drain pins 5..8,
    so this project footprint keeps those lead numbers while retaining a large
    central drain pad numbered 5.
    """
    return '''(footprint "Infineon_PG-TDSON-8_6.15x5.15mm_HandSolder_Pins1-8" (version 20240108) (generator pcbnew)
  (layer "F.Cu")
  (descr "BSC014N04LS PG-TDSON-8 hand-solder-friendly; physical pins 1-8 retained")
  (tags "Infineon OptiMOS PG-TDSON-8 hand solder")
  (attr smd)
  (fp_text reference "REF**" (at 0 -3.8) (layer "F.SilkS") (effects (font (size 0.9 0.9) (thickness 0.14))))
  (fp_text value "BSC014N04LS" (at 0 3.8) (layer "F.Fab") (effects (font (size 0.9 0.9) (thickness 0.14))))
  (fp_line (start -3 -2.68) (end 3 -2.68) (stroke (width 0.12) (type default)) (layer "F.SilkS"))
  (fp_line (start -3 2.68) (end 3 2.68) (stroke (width 0.12) (type default)) (layer "F.SilkS"))
  (fp_circle (center -4.15 -1.905) (end -3.8 -1.905) (stroke (width 0.22) (type default)) (fill none) (layer "F.Fab"))
  (fp_rect (start -3.075 -2.575) (end 3.075 2.575) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
  (fp_rect (start -4.35 -2.95) (end 4.15 2.95) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
  (pad "1" smd roundrect (at -3.2 -1.905) (size 1.9 0.8) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.2))
  (pad "2" smd roundrect (at -3.2 -0.635) (size 1.9 0.8) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.2))
  (pad "3" smd roundrect (at -3.2 0.635) (size 1.9 0.8) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.2))
  (pad "4" smd roundrect (at -3.2 1.905) (size 1.9 0.8) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.2))
  (pad "5" smd rect (at 0.675 0) (size 4.5 4.7) (layers "F.Cu" "F.Mask"))
  (pad "5" smd roundrect (at 3.2 1.905) (size 1.5 0.8) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.2))
  (pad "6" smd roundrect (at 3.2 0.635) (size 1.5 0.8) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.2))
  (pad "7" smd roundrect (at 3.2 -0.635) (size 1.5 0.8) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.2))
  (pad "8" smd roundrect (at 3.2 -1.905) (size 1.5 0.8) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.2))
  (pad "" smd rect (at -0.8 -1.725) (size 0.9 0.9) (layers "F.Paste"))
  (pad "" smd rect (at -0.8 -0.575) (size 0.9 0.9) (layers "F.Paste"))
  (pad "" smd rect (at -0.8 0.575) (size 0.9 0.9) (layers "F.Paste"))
  (pad "" smd rect (at -0.8 1.725) (size 0.9 0.9) (layers "F.Paste"))
  (pad "" smd rect (at 0.425 -1.725) (size 0.9 0.9) (layers "F.Paste"))
  (pad "" smd rect (at 0.425 -0.575) (size 0.9 0.9) (layers "F.Paste"))
  (pad "" smd rect (at 0.425 0.575) (size 0.9 0.9) (layers "F.Paste"))
  (pad "" smd rect (at 0.425 1.725) (size 0.9 0.9) (layers "F.Paste"))
  (pad "" smd rect (at 1.625 -1.725) (size 0.9 0.9) (layers "F.Paste"))
  (pad "" smd rect (at 1.625 -0.575) (size 0.9 0.9) (layers "F.Paste"))
  (pad "" smd rect (at 1.625 0.575) (size 0.9 0.9) (layers "F.Paste"))
  (pad "" smd rect (at 1.625 1.725) (size 0.9 0.9) (layers "F.Paste"))
  (model "${KICAD10_3DMODEL_DIR}/Package_SON.3dshapes/Infineon_PG-TDSON-8_6.15x5.15mm.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))
)
'''


def esp_footprint() -> str:
    lines = ['(footprint "ESP32-C6-WROOM-1_DOIT_ESPC6-32" (version 20240108) (generator pcbnew)',
             '  (layer "F.Cu")',
             '  (descr "Espressif official ESP32-C6-WROOM-1 land-pattern basis; used for DOIT ESPC6-32-N4 pending physical verification")',
             '  (attr smd)',
             '  (fp_text reference "REF**" (at 0 -17.05) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
             '  (fp_text value "ESPC6-32-N4" (at 0 12) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
             '  (fp_text user "ANTENNA KEEPOUT" (at 0 -12.75) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
             '  (fp_line (start -9 -15.75) (end 9 -15.75) (stroke (width 0.12) (type default)) (layer "F.SilkS"))',
             '  (fp_line (start -9 -15.75) (end -9 -9.75) (stroke (width 0.12) (type default)) (layer "F.SilkS"))',
             '  (fp_line (start 9 -15.75) (end 9 -9.75) (stroke (width 0.12) (type default)) (layer "F.SilkS"))',
             '  (fp_line (start -9 -9.75) (end 9 -9.75) (stroke (width 0.12) (type default)) (layer "F.SilkS"))',
             '  (fp_line (start -9 9.75) (end 9 9.75) (stroke (width 0.12) (type default)) (layer "F.SilkS"))',
             '  (fp_rect (start -9 -15.75) (end 9 9.75) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))',
             '  (fp_rect (start -9.25 -16) (end 9.25 10) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))',
             '  (fp_circle (center -7.6 -7.1) (end -7.25 -7.1) (stroke (width 0.25) (type default)) (fill none) (layer "F.SilkS"))']
    for index in range(14):
        y = -8.26 + index * 1.27
        lines.append(f'  (pad "{index + 1}" smd rect (at -8.75 {num(y)}) (size 1.5 0.9) (layers "F.Cu" "F.Paste" "F.Mask"))')
    for index in range(14):
        y = 8.25 - index * 1.27
        lines.append(f'  (pad "{index + 15}" smd rect (at 8.75 {num(y)} 180) (size 1.5 0.9) (layers "F.Cu" "F.Paste" "F.Mask"))')
    for x in (-2.755, -1.505, -0.255):
        for y in (-3.79, -2.54, -1.29):
            lines.append(f'  (pad "29" smd rect (at {num(x)} {num(y)}) (size 0.8 0.8) (layers "F.Cu" "F.Paste" "F.Mask"))')
    lines.extend([
        '  (zone (net 0) (net_name "") (layers "*.Cu") (name "antenna keepout") (hatch edge 0.508)',
        '    (connect_pads (clearance 0)) (min_thickness 0.254) (filled_areas_thickness no)',
        '    (keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed) (copperpour not_allowed) (footprints not_allowed))',
        '    (fill (thermal_gap 0.508) (thermal_bridge_width 0.508))',
        '    (polygon (pts (xy 9 -9.75) (xy -9 -9.75) (xy -9 -15.75) (xy 9 -15.75)))',
        '  )', ')', ''
    ])
    return "\n".join(lines)


def so8_hand_solder_footprint() -> str:
    pads = []
    for number, y in ((1, -1.905), (2, -0.635), (3, 0.635), (4, 1.905)):
        pads.append(
            f'  (pad "{number}" smd roundrect (at -3 {num(y)}) (size 2.5 0.8) '
            '(layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))'
        )
    for number, y in ((8, -1.905), (7, -0.635), (6, 0.635), (5, 1.905)):
        pads.append(
            f'  (pad "{number}" smd roundrect (at 3 {num(y)}) (size 2.5 0.8) '
            '(layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))'
        )
    return f'''(footprint "SO-8_3.9x4.9mm_P1.27mm_HandSolder" (version 20240108) (generator pcbnew)
  (layer "F.Cu")
  (descr "SO-8 3.9 x 4.9 mm, 1.27 mm pitch, enlarged pads for hand soldering")
  (tags "SO-8 hand solder")
  (attr smd)
  (fp_rect (start -2.1 -2.55) (end 2.1 2.55) (stroke (width 0.15) (type default)) (fill none) (layer "F.SilkS"))
  (fp_line (start -2.1 -2.55) (end -1.1 -2.55) (stroke (width 0.5) (type default)) (layer "F.SilkS"))
  (fp_rect (start -4.35 -2.75) (end 4.35 2.75) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
  (fp_rect (start -1.95 -2.45) (end 1.95 2.45) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
  (fp_text reference "REF**" (at 0 -3.5 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
  (fp_text value "SO-8_3.9x4.9mm_P1.27mm_HandSolder" (at 0 3.5 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
{chr(10).join(pads)}
  (model "${{KICAD10_3DMODEL_DIR}}/Package_SO.3dshapes/SO-8_3.9x4.9mm_P1.27mm.step"
    (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))
)
'''


def write_footprints(output_dir: Path) -> None:
    library = output_dir / "Zigbee_LED_Controller.pretty"
    library.mkdir(exist_ok=True)
    (library / "TerminalBlock_WJ350_1x02_P3.5mm.kicad_mod").write_text(
        terminal_footprint("TerminalBlock_WJ350_1x02_P3.5mm", 2), encoding="utf-8", newline="\n")
    (library / "TerminalBlock_WJ350_1x03_P3.5mm.kicad_mod").write_text(
        terminal_footprint("TerminalBlock_WJ350_1x03_P3.5mm", 3), encoding="utf-8", newline="\n")
    (library / "Mini360_17.9x12_PRELIMINARY.kicad_mod").write_text(mini360_footprint(), encoding="utf-8", newline="\n")
    (library / "Infineon_PG-TDSON-8_6.15x5.15mm_HandSolder_Pins1-8.kicad_mod").write_text(
        tdson_footprint(), encoding="utf-8", newline="\n")
    (library / "ESP32-C6-WROOM-1_DOIT_ESPC6-32.kicad_mod").write_text(esp_footprint(), encoding="utf-8", newline="\n")
    (library / "SO-8_3.9x4.9mm_P1.27mm_HandSolder.kicad_mod").write_text(
        so8_hand_solder_footprint(), encoding="utf-8", newline="\n")


def write_tables(output_dir: Path) -> None:
    (output_dir / "sym-lib-table").write_text(
        '(sym_lib_table\n  (lib (name "Zigbee_LED_Controller")(type "KiCad")(uri "${KIPRJMOD}/Zigbee_LED_Controller.kicad_sym")(options "")(descr "Project symbols"))\n)\n',
        encoding="utf-8", newline="\n")
    (output_dir / "fp-lib-table").write_text(
        '(fp_lib_table\n  (lib (name "Zigbee_LED_Controller")(type "KiCad")(uri "${KIPRJMOD}/Zigbee_LED_Controller.pretty")(options "")(descr "Project footprints"))\n)\n',
        encoding="utf-8", newline="\n")


def write_readme(path: Path) -> None:
    path.write_text(
        """# Zigbee LED Controller — KiCad 10 schematic

Редактируемая однолистовая принципиальная схема контроллера освещения на ESP32-C6:

- модуль DOIT ESPC6-32-N4 с питанием 3,3 В от Mini360;
- EP1: low-side Dimmable 1 до 3 А на UCC27517DBVR и BSC014N04LS, GPIO20;
- EP2: low-side Dimmable 2 до 3 А на UCC27517DBVR и BSC014N04LS, GPIO21;
- EP3: трёхпроводный выход адресной ленты 12 В, DATA = GPIO22;
- обычный индикаторный LED D1 на GPIO8, активный низким уровнем, через R16 = 1 кОм;
- три отдельных двухконтактных разъёма внешних кнопок 2,54 мм:
  BTN1/GPIO0 → EP1, BTN2/GPIO1 → EP2, BTN3/GPIO2 → EP3;
- непаяный разъём UART-программатора 2×3 с шагом 2,54 мм.
- все мелкие SMD-резисторы и конденсаторы выполнены в 0805 HandSolder;
  C4 остаётся 1206 HandSolder, UCC27517 — SOT-23-5 HandSoldering;
- C1 и C2 — танталовые KYOCERA AVX `227E` 220 мкФ / 25 В в корпусе 7343 HandSolder;
  C3 — такое же резервное место DNP. Полоса на корпусе обозначает анод (+).

Зафиксированные оговорки:

- маркировку фактически купленных MOSFET надо сверить до начала PCB; сейчас указан BSC014N04LS;
- прямой сигнал ARGB DATA 3,3 В через R15 = 100 Ом экспериментальный до проверки с реальной лентой;
- посадочное место Mini360 предварительное: до PCB надо измерить центры площадок и ориентацию купленного модуля;
- посадочное место DOIT основано на официальном land pattern ESP32-C6-WROOM-1 и требует физической сверки;
- геометрию корпуса клеммников WJ350 надо сверить до PCB;
- в ревизии 0.1 намеренно нет предохранителя, защиты от переполюсовки, TVS и test point'ов.

GPIO18 и GPIO19 зарезервированы под два будущих On/Off-канала расширенной платы.
На текущей компактной плате кнопки выведены только на GPIO0, GPIO1 и GPIO2;
дополнительные кнопки профиля отладочной платы на GPIO3 и GPIO10 не установлены.
Сервисная функция сопряжения использует BOOT/GPIO9.
GPIO8 имеет единое назначение status LED, но разную аппаратную реализацию:
на целевой PCB это обычный active-low LED, на nanoESP32-C6 — адресный WS2812;
прошивка должна выбирать соответствующий backend платы.

Назначение J2: 1 GND, 2 3V3, 3 ESP_TX, 4 ESP_RX, 5 BOOT/GPIO9, 6 EN/RESET.
При подключении USB–UART его RX идёт к J2.3, TX — к J2.4.

Файл `.kicad_sch` является источником истины по соединениям.
""",
        encoding="utf-8", newline="\n")


def build(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    specs = load_specs()
    schematic = build_schematic(specs)
    (output_dir / f"{PROJECT_NAME}.kicad_sch").write_text(schematic.render(), encoding="utf-8", newline="\n")
    write_project_file(output_dir / f"{PROJECT_NAME}.kicad_pro")
    write_custom_symbol_library(output_dir / "Zigbee_LED_Controller.kicad_sym", specs)
    write_footprints(output_dir)
    write_tables(output_dir)
    write_readme(output_dir / "README_RU.md")
    print(output_dir / f"{PROJECT_NAME}.kicad_pro")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate the Zigbee ESP32-C6 LED-controller schematic")
    parser.add_argument("--output-dir", type=Path, default=PROJECT_DIR)
    parser.add_argument("--dump-pins", action="store_true")
    args = parser.parse_args()
    specs = load_specs()
    if args.dump_pins:
        for key, spec in specs.items():
            print(f"[{key}] {spec.lib_id}")
            for number, pin in spec.pins.items():
                print(f"  {number:>3} {pin.name:<20} ({pin.x:g}, {pin.y:g}) {pin.rotation} {pin.electrical_type}")
        return
    build(args.output_dir.resolve())


if __name__ == "__main__":
    main()
