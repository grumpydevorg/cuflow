"""Two-layer flash clip adapter for the original SPIDriver."""

from pathlib import Path

import shapely.affinity as sa

import cuflow as cu
import dip
import htmlout
import svg_loader
from dualflash import FLASH_PIN_NAMES, FlashHeader
from hexboard import HexBoard
from spidriver_headers import SPIDriverHeaderPair


BOARD_SIZE = (24.0, 48.5)
CORNER_RADIUS = 2.0
FLASH_X = BOARD_SIZE[0] - 6.4
POUR_INSET = 0.30
FIXTURE_PITCH = 19.0
FIXTURE_DIAMETER = 2.5
LOGO_WIDTH = 15.6
SPI_SIGNALS = ("CS", "MISO", "MOSI", "SCK")
AUX_SIGNALS = ("A", "B")


class ClipHeader(FlashHeader):
    def text(self, dc, s):
        # The inherited HDR8 pin-1 legend is only 0.81 mm high at scale 1.
        dc.copy().ctext(s, scale=1.45)


def add_fixture_holes_and_logo(board):
    cx, cy = (d / 2 for d in board.size)
    for x in (cx - FIXTURE_PITCH / 2, cx + FIXTURE_PITCH / 2):
        board.hole((x, cy), FIXTURE_DIAMETER)

    logo = svg_loader.load(
        Path(__file__).with_name("assets") / "spidriver-logo.svg", tolerance=0.04)
    x0, y0, x1, y1 = logo.bounds
    scale = LOGO_WIDTH / (x1 - x0)
    # SVG y increases downwards. Centre the ink between the fixture pins.
    board.layers["GTO"].add(sa.affine_transform(logo, (
        scale, 0, 0, -scale,
        cx - scale * (x0 + x1) / 2, cy + scale * (y0 + y1) / 2,
    )))


def route_flash(board, headers, flash):
    spi = headers.spi
    half = headers.PITCH / 2
    x, y = flash.center.xy

    # Keep all four signals over a continuous ground plane. CS goes around
    # the left of the SPI header so it can enter the top row of the clip.
    cs = spi.s("CS")
    sck = spi.s("SCK")
    miso = spi.s("MISO")
    left = cs.xy[0] - half
    bend = half / 2
    paths = {
        "CS": [(left + bend, cs.xy[1]), (left, cs.xy[1] + bend),
               (left, sck.xy[1] + bend), (left + bend, flash.s("CS").xy[1])],
        "MISO": [(miso.xy[0] + 3, y), (miso.xy[0] + 3 + half, y + half)],
        # SCK and MOSI enter the gaps between the left column's pads.
        "SCK": [(x - bend, sck.xy[1]), (x, sck.xy[1] - bend), (x, y)],
        "MOSI": [(x, y - 2 * half)],
    }
    for name, points in paths.items():
        source, target = spi.s(name), flash.s(name)
        trace = source.copy()
        for point in points:
            trace.straight(board.DC(point))
        trace.straight(target).wire(width=0.25)
        board.addnet(source, target)


def add_aux_header(board, spi):
    x = board.size[0] - spi.center.xy[0]
    y = (spi.s("A").xy[1] + spi.s("B").xy[1]) / 2
    aux = dip.SIL(board.DC((x, y)), "2")
    aux.footprint = "1x2 pin header, 2.54 mm"
    for pad, name in zip(aux.pads, AUX_SIGNALS):
        pad.setname(name)
        source = spi.s(name)
        source.copy().straight(pad).wire(width=0.25)
        board.addnet(source, pad)
        board.DC((x - 2, pad.xy[1])).rtext(name, scale=1.45)


def add_power_header(board, headers):
    power = headers.power
    x = board.size[0] - power.center.xy[0]
    output = dip.SIL(board.DC((x, power.center.xy[1])), "6")
    output.footprint = "1x6 pin header, 2.54 mm"
    headers.label_power(board, x - 4.75)
    for source, target in zip(power.pads, output.pads):
        target.setname(source.name)
        if source.name == "5V":
            source.copy().straight(target).wire(width=0.6)
            board.addnet(source, target)

    # JP2 pins 5 and 6 share the same 5VB rail on the original SPIDriver.
    first, second = output.pads[4:6]
    first.copy().straight(second).wire(width=0.6)
    board.addnet(first, second)
    return output


def pour_power(board, power, output, flash):
    for layer, net in (("GTL", "VCC"), ("GBL", "GND")):
        pads = [pad for pad in power.pads + output.pads if pad.name == net]
        pads.append(flash.s(net))
        for pad in pads:
            pad.copy().thermal(1.2).wire(layer=layer, width=0.35)
        for pad in pads[1:]:
            board.addnet(pads[0], pad)
        # Discard floating strips trapped between the SPI traces.
        board.fill_any(layer, net, edge_clearance=POUR_INSET, keep_largest=True)


def make_board():
    board = HexBoard(
        BOARD_SIZE,
        trace=0.127,
        space=0.4 - 0.127,
        via_hole=0.3,
        via=0.6,
        via_space=cu.mil(5),
        silk=cu.mil(5),
    )
    for layer in ("GL2", "GL3"):
        del board.layers[layer]
        del board.layer_extensions[layer]
    board.outline(corner_radius=CORNER_RADIUS)
    add_fixture_holes_and_logo(board)

    # Align the two boards' bottom edges with the sockets facing left.
    headers = SPIDriverHeaderPair(board)
    for header in (headers.power, headers.spi):
        header.footprint = "1x6 right-angle socket, 2.54 mm"

    # Align the clip's centre with MISO to use the half-pitch routing gaps.
    y = headers.spi.s("MISO").xy[1]
    flash = ClipHeader(board.DC((FLASH_X, y)), "Flash clip header")
    flash.inBOM = True
    flash.footprint = "4x2 pin header, 2.54 mm"
    # The guide's in-circuit clip hookup leaves IO2 (3) and IO3 (7) open.
    # https://spidriver.com/spidriver.pdf#page=16
    for pad, name in zip(flash.pads, FLASH_PIN_NAMES):
        pad.setname(name)
    board.DC((FLASH_X, y + 6.5)).ctext("FLASH", scale=1.45)
    route_flash(board, headers, flash)
    add_aux_header(board, headers.spi)
    output = add_power_header(board, headers)
    pour_power(board, headers.power, output, flash)

    return board


if __name__ == "__main__":
    board = make_board()
    records = board.save("spiflashclip")
    _, spi, flash, aux, _ = board.parts["J"]
    signals = [(spi.s(name), flash.s(name)) for name in SPI_SIGNALS]
    signals.extend((spi.s(name), aux.s(name)) for name in AUX_SIGNALS)
    records["netlist"] = board.save_netlist("spiflashclip", signals)
    htmlout.write(board, "spiflashclip.html", records)
