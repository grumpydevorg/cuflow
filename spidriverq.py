"""Mating header pair for SPIDriver Quattro accessory boards."""

from spidriver_headers import SPIDriverHeaderPair


class SPIDriverQHeaderPair(SPIDriverHeaderPair):
    """1x6 power and 1x8 SPI connectors with a 41 mm span from GND to B.

    The common pad column is x and the first GND pad's Y position is top.
    Defaults fit the existing 49 mm boards. Power and signal headers remain
    separate CuFlow parts for routing and BOM metadata.
    """

    SPAN = 41.0
    SPI_NAMES = ("SCK", "MOSI", "MISO", "IO2", "IO3", "CS", "A", "B")

    def __init__(self, board, x=2.27, top=45.0, *, labels=True):
        super().__init__(board, x, top, labels=labels)
