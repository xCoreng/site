"""Netlist of the 915 MHz stage: bias, stabiliser, DC blocks and L-section matching."""
import numpy as np
from mna import Net
import device as d

F0 = 915e6
# Stabiliser and fixed parts (chosen by design.py search)
STAGE = dict(RSER=15.0, RPAR=2200.0, RBS=0.0, RFB=2200.0, CFB=10e-12,
             LCH=100e-9, CE=10e-9, CDEC=1e-9, CBLK=100e-12, LVIA=0.1e-9)


def stage(ss, st=STAGE, p=d.P, bias=d.BIAS, b_in="in", c_out="out"):
    """Stabilised, biased transistor between b_in and c_out (DC blocked)."""
    n = Net()
    add_stage(n, ss, st, p, bias, b_in, c_out)
    return n


def add_stage(n, ss, st, p, bias, b_in, c_out):
    n.Cap(b_in, "blk_b", st["CBLK"])
    if st["RBS"]:
        n.R("blk_b", "b", st["RBS"])
    else:
        n.R("blk_b", "b", 1e-3, noisy=False)
    d.add_bjt(n, "b", "c", "e", ss, p)
    # emitter: DC resistor, RF bypass through a via
    n.Lw("e", "eg", st["LVIA"])
    n.R("eg", "0", bias["RE"])
    n.Cap("eg", "0", st["CE"])
    # base bias: divider node is decoupled, 1k feed to the base
    n.R("vd", "0", bias["R1"]); n.R("vd", "0", bias["R2"])
    n.Cap("vd", "0", st["CDEC"])
    n.R("vd", "b", bias["RFEED"])
    # collector: choke to decoupled node, RC to VCC
    n.Ind("c", "dec", st["LCH"])
    n.Cap("dec", "0", st["CDEC"])
    n.R("dec", "0", bias["RC"])
    if st["RPAR"]:
        n.R("c", "dec", st["RPAR"])
    if st["RFB"]:
        n.R("c", "fb", st["RFB"]); n.Cap("fb", "b", st["CFB"])
    n.R("c", "cs", st["RSER"] if st["RSER"] else 1e-3, noisy=bool(st["RSER"]))
    n.Cap("cs", c_out, st["CBLK"])


def add_match(n, ends, dev, port):
    """L-section between a 50 ohm port node and a device-side node.
    ends = list of (kind, 'series'|'shunt', value) ordered from the port towards the device."""
    node = port
    for i, (kind, pos, val) in enumerate(ends):
        if pos == "series":
            nxt = dev if all(e[1] != "series" for e in ends[i + 1:]) else n.node()
            (n.Cap if kind == "C" else n.Ind)(node, nxt, val)
            node = nxt
        else:
            (n.Cap if kind == "C" else n.Ind)(node, "0", val)


def amplifier(ss, mi, mo, st=STAGE, p=d.P, bias=d.BIAS):
    n = Net()
    add_stage(n, ss, st, p, bias, "bm", "cm")
    add_match(n, mi, "bm", "in")
    add_match(n, mo, "cm", "out")
    n.port("p1", "in"); n.port("p2", "out")
    return n


def stage_net(ss, st=STAGE, p=d.P, bias=d.BIAS):
    n = stage(ss, st, p, bias)
    n.port("p1", "in"); n.port("p2", "out")
    return n


def nominal_ss(T=d.T0, p=d.P, bias=d.BIAS):
    dc = d.dc_solve(T, p, bias)
    return dc, d.small_signal(dc, p)


# Matching networks selected from design.py (E24 values), ordered port -> device
MATCH_IN = [("C", "shunt", 2.2e-12), ("L", "series", 6.8e-9)]
MATCH_OUT = [("C", "series", 2.0e-12), ("L", "shunt", 15e-9)]
