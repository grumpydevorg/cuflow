import unittest

import cuflow as cu
from spidriver_headers import SPIDriverHeaderPair
from spidriverq import SPIDriverQHeaderPair


class SPIDriverHeaderTests(unittest.TestCase):
    def setUp(self):
        self.board = cu.Board((24, 49), trace=0.25, space=0.1, via_hole=0.2,
                              via=0.45, via_space=0.1, silk=0.127)

    def test_eagle_mating_positions(self):
        pair = SPIDriverHeaderPair(self.board)
        self.assertEqual(self.board.parts["J"], [pair.power, pair.spi])
        self.assertEqual(len(self.board.holes[0.8]), 12)
        self.assertTrue(self.board.layers["GTO"].polys)
        for header, center_y, names in (
                (pair.power, 38.192, "GND GND VCC VCC 5V 5V"),
                (pair.spi, 10.910, "SCK MISO MOSI CS A B")):
            self.assertEqual([pad.name for pad in header.pads], names.split())
            for i, pad in enumerate(header.pads):
                self.assertAlmostEqual(pad.xy[0], 2.27)
                self.assertAlmostEqual(pad.xy[1], center_y + 6.35 - i * 2.54)

    def test_translated_without_labels(self):
        pair = SPIDriverHeaderPair(self.board, x=5, top=43, labels=False)
        self.assertFalse(self.board.layers["GTO"].polys)
        self.assertAlmostEqual(pair.power.pads[0].xy[1], 43)
        self.assertAlmostEqual(pair.spi.s("B").xy[0], 5)
        self.assertAlmostEqual(pair.spi.s("B").xy[1], 43 - 39.982)

    def test_quattro_layout(self):
        pair = SPIDriverQHeaderPair(self.board)
        self.assertAlmostEqual(pair.power.pads[0].xy[1], 45)
        self.assertEqual([pad.name for pad in pair.spi.pads],
                         "SCK MOSI MISO IO2 IO3 CS A B".split())
        self.assertAlmostEqual(pair.spi.s("SCK").xy[1], 21.78)
        self.assertAlmostEqual(pair.spi.s("B").xy[1], 4)
