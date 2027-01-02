"""Independent cross-check with ngspice: nonlinear Gummel-Poon model for bias, then AC and noise at 915 MHz.
Run after lab.py; adds the key "ngspice" to results.json."""
import json, subprocess, tempfile, os
import numpy as np
import amp, device as d

P, F0 = d.P, amp.F0
W = 2 * np.pi * F0


def netlist(temp_c, dc_only):
    keep = d.add_bjt

    def only_package(net, b, c, e, ss, p=P, package=True, extrinsic=True):
        net.Lw(b, "bx", p["LB"]); net.Lw(c, "cx", p["LC"]); net.Lw(e, "ex", p["LE"])
        net.C(b, e, p["CBEP"]); net.C(c, e, p["CCEP"]); net.C(b, c, p["CBCP"])

    d.add_bjt = only_package
    try:
        n = amp.amplifier(None, amp.MATCH_IN, amp.MATCH_OUT)
    finally:
        d.add_bjt = keep
    lines, k = [], 0
    for e in n.el:
        k += 1
        t, a, b = e[0], e[1], e[2]
        if t == "R":
            v = e[3]
            if a in ("vd", "dec") and b == "0" and v in (d.BIAS["R1"], d.BIAS["RC"]):
                b = "vcc"
            lines.append("R%d %s %s %.10g%s" % (k, a, b, v, "" if e[4] else " noisy=0"))
        elif t == "C":
            lines.append("C%d %s %s %.10g" % (k, a, b, e[3]))
        elif t == "L":
            lines.append("L%d %s %s %.10g" % (k, a, b, e[3]))
        elif t == "RQL":                       # coil loss: a 915 MHz value, not a DC resistance
            lines.append("R%d %s %s %.10g" % (k, a, b, 1e-3 if dc_only else W * e[3] / e[4]))
        elif t == "RQC":
            lines.append("R%d %s %s %.10g" % (k, a, b, 1 / (W * e[3] * e[4])))
    nodes = sorted({x for e in n.el for x in e[1:3] if x != "0"})
    lines += ["Rleak%d %s 0 1e12 noisy=0" % (i, x) for i, x in enumerate(nodes)]
    model = " ".join("%s=%.10g" % (key, P[key]) for key in ("IS", "BF", "BR", "VAF", "IKF", "EG", "XTI", "XTB", "RB", "RE", "RC", "CJE", "TF", "CJC"))
    return "\n".join(["* 915 MHz stage",
                      ".options temp=%g tnom=27 reltol=1e-7" % temp_c,
                      ".model gen npn (%s MJE=0 MJC=0 CJS=%.10g MJS=0)" % (model, P["CCS"]),
                      "Q1 cx bx ex gen", "Vcc vcc 0 %g" % d.BIAS["VCC"],
                      "Vs src 0 dc 0 ac 2", "Rs src in 50", "Rl out 0 50 noisy=0"] + lines)


def run(temp_c, dc_only):
    control = """
.control
set numdgt=12
op
print @q1[ic] @q1[ib]
ac lin 1 %g %g
print real(v(out)) imag(v(out)) real(v(in)) imag(v(in))
noise v(out) vs lin 1 %g %g
setplot noise1
print onoise_spectrum
.endc
.end
""" % (F0, F0, F0, F0)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "a.cir")
        open(path, "w").write(netlist(temp_c, dc_only) + control)
        out = subprocess.run(["ngspice", "-b", path], capture_output=True, text=True, cwd=tmp).stdout
    vals = {}
    for line in out.splitlines():
        if "=" in line:
            key, _, v = line.partition("=")
            try:
                vals[key.strip()] = float(v.split()[0])
            except (ValueError, IndexError):
                pass
    return vals, out


if __name__ == "__main__":
    res = {"version": subprocess.run(["ngspice", "-v"], capture_output=True, text=True).stdout.split("\n")[1].strip("* ")}
    res["dc"] = []
    for tc in (-40, 27, 85):
        v, out = run(tc, True)
        if "@q1[ic]" not in v:
            raise SystemExit(out)
        py = d.dc_solve(tc + 273.15)
        res["dc"].append(dict(T_C=tc, IC_ngspice_mA=v["@q1[ic]"] * 1e3, IC_python_mA=py["IC"] * 1e3,
                              error_pct=100 * (py["IC"] / v["@q1[ic]"] - 1)))
        if tc == 27:
            v, out = run(tc, False)            # AC and noise, coil loss included
            s21 = complex(v["real(v(out))"], v["imag(v(out))"])
            s11 = complex(v["real(v(in))"], v["imag(v(in))"]) - 1
            on = v["onoise_spectrum"]
            nf = 10 * np.log10(on ** 2 / (4 * 1.380649e-23 * 300.15 * 50 * abs(s21 / 2) ** 2))
    dc, ss = amp.nominal_ss()
    a = amp.amplifier(ss, amp.MATCH_IN, amp.MATCH_OUT)
    S = a.s_params(F0)
    res["ac_915"] = dict(S21_dB_ngspice=20 * np.log10(abs(s21)), S21_dB_python=20 * np.log10(abs(S[1, 0])),
                         S11_dB_ngspice=20 * np.log10(abs(s11)), S11_dB_python=20 * np.log10(abs(S[0, 0])),
                         S21_phase_ngspice_deg=np.angle(s21, deg=True), S21_phase_python_deg=np.angle(S[1, 0], deg=True),
                         NF_dB_ngspice_300K=nf, NF_dB_python_300K=a.noise_figure(F0, t=300.15))
    res = json.loads(json.dumps(res, default=float))
    R = json.load(open("results.json"))
    R["ngspice"] = res
    json.dump(R, open("results.json", "w"), separators=(",", ":"))
    print(json.dumps(res, indent=1))
