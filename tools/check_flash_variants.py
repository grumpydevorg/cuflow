"""Check FLASH1/FLASH3 pin assignments and manufactured copper.

Generate with python flash8.py first, then run python -m tools.check_flash_variants.
This is a connectivity/layout check, not a manufacturing preflight.
"""

import csv
import json
from pathlib import Path

from tools.pcb_preflight import Audit, audit_intended_netlist
from tools.pcb_topology import (
    build_topology, net_clearance_violations, parse_cuflow_gerber, parse_excellon,
)


def check(count):
    name = f"flash{count}"
    layers = {layer: parse_cuflow_gerber(Path(f"{name}.{layer}"))
              for layer in ("GTL", "G2L", "G3L", "GBL")}
    topology = build_topology(layers, parse_excellon(Path(f"{name}.TXT")))
    audit = Audit()
    audit_intended_netlist(audit, Path(f"{name}.net.json"), name, topology)
    nets = json.loads(Path(f"{name}.net.json").read_text())["nets"]
    net_by_pin = {(p["designator"], p["pad_index"]): n["id"]
                  for n in nets for p in n["terminals"]}

    def same_net(pins):
        identities = {net_by_pin.get(pin) for pin in pins}
        return len(identities) == 1 and None not in identities

    for slot in range(count):
        flash = f"U{slot + 1}"
        audit.add(f"Slot {slot} direct select", same_net([
            ("J2", 6 + slot), (flash, 1), (f"R{3 + 2 * slot}", 2),
            (f"D{slot + 1}", 2)]), "CS/A/B to flash CS, pull-up and LED cathode")
        audit.add(f"Slot {slot} LED anode", same_net([
            (f"D{slot + 1}", 1), (f"R{4 + 2 * slot}", 2)]),
            "LED anode to series resistor")
        for header_pin, flash_pin in ((1, 6), (2, 5), (3, 2), (4, 3), (5, 7)):
            audit.add(f"Slot {slot} bus pin {flash_pin}", same_net([
                ("J2", header_pin), (flash, flash_pin)]), "Shared SPI/QSPI bus")
        audit.add(f"Slot {slot} GND", same_net([
            ("J1", 1), ("J1", 2), (flash, 4), (f"C{slot + 1}", 2)]),
            "Flash and decoupling to ground plane")
        audit.add(f"Slot {slot} 3.3 V", same_net([
            ("J1", 3), ("J1", 4), (flash, 8), (f"C{slot + 1}", 1),
            (f"R{3 + 2 * slot}", 1), (f"R{4 + 2 * slot}", 1)]),
            "Flash, decoupling, CS pull-up and LED resistor to power plane")

    audit.add("IO2/IO3 pull-ups", same_net([("J2", 4), ("R1", 2)])
              and same_net([("J2", 5), ("R2", 2)])
              and same_net([("J1", 3), ("R1", 1), ("R2", 1)]),
              "Both shared auxiliary signals pulled high")
    rows = list(csv.DictReader(Path(f"{name}-jlcpcb-bom.csv").open()))
    quantities = {row["Comment"]: len(row["Designator"].split(",")) for row in rows}
    audit.add("Population", quantities == {
        "3.3V SPI NOR (user populated)": count, "6": 1, "8": 1,
        "10k": 2, "470": count, "1.5k": count, "100nF": count,
        "KT-0603YG": count}, "No shift register or shift-control passives")
    # Allow 0.0005 mm for Gerber polygon/drill approximation, as the
    # nominal 0.100 mm inner-plane antipads export at about 0.0998 mm.
    violations = net_clearance_violations(topology, 0.0995)
    audit.add("Copper clearance", not violations, str(violations[:5]))
    for item in audit.checks:
        if not item.passed:
            print(f"{name}: FAIL {item.name}: {item.detail}")
    print(f"{name}: {sum(c.passed for c in audit.checks)}/{len(audit.checks)} checks passed")
    return audit.passed


if __name__ == "__main__":
    results = [check(count) for count in (1, 3)]
    raise SystemExit(0 if all(results) else 1)
