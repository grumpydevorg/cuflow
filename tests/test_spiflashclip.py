import unittest
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from shapely.geometry import LineString, Point, box

from spiflashclip import make_board
from tools.pcb_topology import (
    build_topology, net_clearance_violations, parse_cuflow_gerber, parse_excellon,
)


class SPIFlashClipTests(unittest.TestCase):
    def test_flash_clip_wiring(self):
        board = make_board()
        with TemporaryDirectory() as directory:
            base = Path(directory) / "spiflashclip"
            board.save(str(base))
            copper = {layer: parse_cuflow_gerber(base.with_suffix("." + layer))
                      for layer in ("GTL", "GBL")}
            silk = parse_cuflow_gerber(base.with_suffix(".GTO"))
            topology = build_topology(copper, parse_excellon(base.with_suffix(".TXT")))

        self.assertCountEqual([hit.diameter for hit in topology.drill_hits],
                              [0.8] * 28 + [2.5] * 2)
        fixture = [topology.drill_hits[i] for i in topology.unmapped_drill_indices]
        self.assertCountEqual([hit.xy for hit in fixture], [(2.5, 24.25), (21.5, 24.25)])
        for hit in fixture:
            self.assertEqual(hit.diameter, 2.5)
            for layer in (*copper.values(), silk):
                self.assertGreaterEqual(layer.distance(Point(hit.xy)) - hit.diameter / 2,
                                        0.4)
        logo = silk.intersection(box(0, 22.5, 24, 26))
        self.assertFalse(logo.is_empty)
        self.assertAlmostEqual(logo.envelope.centroid.x, 12, places=2)
        self.assertAlmostEqual(logo.envelope.centroid.y, 24.25, places=2)
        self.assertFalse(net_clearance_violations(topology, board.space))
        # Both 5 V traces must cross the board even though they share a net.
        source, output = board.parts["J"][0], board.parts["J"][-1]
        for a, b in zip(source.pads[4:6], output.pads[4:6]):
            self.assertAlmostEqual(a.xy[1], b.xy[1])
            self.assertTrue(copper["GTL"].covers(LineString([a.xy, b.xy])))
        for layer, power_pin in (("GTL", 3), ("GBL", 1)):
            pad = board.parts["J"][0].pads[power_pin - 1]
            plane = topology.largest_component(layer)
            self.assertTrue(plane.geometry.covers(pad.boundary.centroid))
            self.assertAlmostEqual(copper[layer].distance(board.outline_polygon.boundary),
                                   0.30, places=3)

        groups = defaultdict(list)
        for header in board.parts["J"]:
            for pin, pad in enumerate(header.pads, 1):
                component = topology.component_at("GTL", pad.xy)
                groups[topology.net_for_component(component)].append(f"{header.id}.{pin}")
        self.assertEqual(len(topology.nets), len(groups), "floating copper")
        self.assertCountEqual([" ".join(group) for group in groups.values()], [
            "J1.1 J1.2 J3.4 J5.1 J5.2", "J1.3 J1.4 J3.8 J5.3 J5.4",
            "J1.5 J1.6 J5.5 J5.6",
            "J2.1 J3.6", "J2.2 J3.2", "J2.3 J3.5", "J2.4 J3.1",
            "J2.5 J4.1", "J2.6 J4.2", "J3.3", "J3.7",
        ])
