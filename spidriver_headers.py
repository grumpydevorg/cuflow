"""Mating headers for original SPIDriver accessory boards."""

import dip
import shapely.geometry as sg


class SPIDriverHeaderPair:
    """Two right-angle 1x6 female headers facing the accessory's left edge.

    In mm, x is the pad column and top is the Y of the first GND pad.
    Defaults align the bottom edge with the 48.5 mm Eagle board. Both
    connectors run north to south. The board owns routing and BOM metadata
    for the separate power and spi parts. VCC is the 3.3 V output.
    """

    PITCH = dip.T
    # praxic/pcb/spidriver-eagle/spidriver.brd, JP2 and JP1 at R270.
    SPAN = (38.192 - 10.910) + 5 * PITCH  # first GND to B
    LABEL_SCALE = 1.452
    POWER_NAMES = ("GND", "GND", "VCC", "VCC", "5V", "5V")
    SPI_NAMES = ("SCK", "MISO", "MOSI", "CS", "A", "B")

    def __init__(self, board, x=2.27, top=44.542, *, labels=True):
        self.power = dip.SIL(
            board.DC((x, top - 5 * self.PITCH / 2)), "6")
        for pad, name in zip(self.power.pads, self.POWER_NAMES):
            pad.setname(name)
        # Preserve placement order: power silk precedes the signal header.
        if labels:
            self.label_power(board, x + 7.5)

        count = len(self.SPI_NAMES)
        center_y = top - self.SPAN + (count - 1) * self.PITCH / 2
        self.spi = dip.SIL(board.DC((x, center_y)), str(count))
        for pad, name in zip(self.spi.pads, self.SPI_NAMES):
            pad.setname(name)
            if labels:
                board.DC((x + 7.5, pad.xy[1])).rtext(
                    name, scale=self.LABEL_SCALE)

    def label_power(self, board, label_x):
        """Label the three power pairs at the given text right edge."""
        pair_centers = []
        for pair, label in zip(
                (self.power.pads[0:2], self.power.pads[2:4], self.power.pads[4:6]),
                ("GND", "3.3V", "5V")):
            y = sum(pad.xy[1] for pad in pair) / 2
            pair_centers.append(y)
            board.DC((label_x, y)).rtext(label, scale=self.LABEL_SCALE)

        bar_ys = [pair_centers[0] + self.PITCH]
        bar_ys += [(a + b) / 2 for a, b in zip(pair_centers, pair_centers[1:])]
        bar_ys.append(pair_centers[-1] - self.PITCH)
        bar_width, bar_length = 0.4, 6.3
        half_line = (bar_length - bar_width) / 2
        bar_x = label_x - 0.4
        for y in bar_ys:
            line = sg.LineString(((bar_x - half_line, y),
                                  (bar_x + half_line, y)))
            board.layers["GTO"].add(line.buffer(bar_width / 2))
