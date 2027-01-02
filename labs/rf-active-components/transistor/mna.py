"""Small complex MNA: R, real L and C, VCCS, two 50 ohm ports, adjoint noise analysis."""
import numpy as np
from scipy.linalg import eig

K_B, Q_E = 1.380649e-23, 1.602176634e-19


class Net:
    def __init__(self):
        self.el = []          # ('R',a,b,value,noisy) ('L',...) ('C',...) ('G',a,b,c,d,gm)
        self.noise = []       # (a, b, current PSD in A^2/Hz)
        self.ports = {}
        self._n = 0

    def node(self):
        self._n += 1
        return "_x%d" % self._n

    def R(self, a, b, r, noisy=True):
        self.el.append(("R", a, b, r, noisy))

    def C(self, a, b, c):                       # ideal capacitor
        self.el.append(("C", a, b, c))

    def Lw(self, a, b, l):                      # ideal inductor (bond wire, via)
        self.el.append(("L", a, b, l))

    def G(self, a, b, c, d, gm):                # current gm*V(c,d) flows from a to b
        self.el.append(("G", a, b, c, d, gm))

    def Ind(self, a, b, l, q=40.0, cp=0.08e-12):
        """Chip inductor: L in series with loss resistance, Cp across. Q ~ sqrt(f), q at 915 MHz."""
        m = self.node()
        self.el.append(("RQL", a, m, l, q))
        self.el.append(("L", m, b, l))
        if cp:
            self.C(a, b, cp)

    def Cap(self, a, b, c, q=200.0, esl=0.4e-9):
        """Chip capacitor: C in series with ESL and ESR = 1/(w C q)."""
        m1, m2 = self.node(), self.node()
        self.C(a, m1, c)
        self.el.append(("RQC", m1, m2, c, q))
        self.Lw(m2, b, esl)

    def port(self, name, node):
        self.ports[name] = node

    def _assemble(self, f, z0=50.0, terminate=True):
        w = 2 * np.pi * f
        names = {}
        for e in self.el:
            for n in (e[1], e[2]) + ((e[3], e[4]) if e[0] == "G" else ()):
                if n != "0" and n not in names:
                    names[n] = len(names)
        for n in self.ports.values():
            names.setdefault(n, len(names))
        n = len(names)
        Y = np.zeros((n, n), complex)
        res = []

        def stamp(a, b, y):
            i, j = names.get(a), names.get(b)
            if i is not None:
                Y[i, i] += y
            if j is not None:
                Y[j, j] += y
            if i is not None and j is not None:
                Y[i, j] -= y
                Y[j, i] -= y

        for e in self.el:
            t = e[0]
            if t == "R":
                stamp(e[1], e[2], 1 / e[3])
                if e[4]:
                    res.append((e[1], e[2], e[3]))
            elif t == "C":
                stamp(e[1], e[2], 1j * w * e[3])
            elif t == "L":
                stamp(e[1], e[2], 1 / (1j * w * e[3] + 1e-9))
            elif t == "RQL":
                r = w * e[3] / (e[4] * np.sqrt(f / 915e6))
                stamp(e[1], e[2], 1 / r)
                res.append((e[1], e[2], r))
            elif t == "RQC":
                r = 1 / (w * e[3] * e[4])
                stamp(e[1], e[2], 1 / r)
                res.append((e[1], e[2], r))
            elif t == "G":
                a, b, c, d, gm = e[1:]
                for node, s in ((a, 1), (b, -1)):
                    if node in names:
                        if c in names:
                            Y[names[node], names[c]] += s * gm
                        if d in names:
                            Y[names[node], names[d]] -= s * gm
        if terminate:
            for p in self.ports.values():
                Y[names[p], names[p]] += 1 / z0
        return Y, names, res

    def poles(self, term=50.0, f_loss=915e6):
        """Natural frequencies (rad/s). term: 50.0 (loaded ports), None (open ports) or 0 (shorted ports).
        Frequency-dependent loss resistances are frozen at their value at f_loss."""
        short = set(self.ports.values()) if term == 0 else set()
        node = lambda n: None if n == "0" or n in short else names.setdefault(n, len(names))
        names = {}
        for e in self.el:
            for x in (e[1], e[2]) + ((e[3], e[4]) if e[0] == "G" else ()):
                node(x)
        inductors = [e for e in self.el if e[0] == "L"]
        n, m = len(names), len(inductors)
        A, E = np.zeros((n + m, n + m)), np.zeros((n + m, n + m))

        def stamp(M, a, b, y):
            i, j = node(a), node(b)
            for p, q, s in ((i, i, 1), (j, j, 1), (i, j, -1), (j, i, -1)):
                if p is not None and q is not None:
                    M[p, q] += s * y

        w = 2 * np.pi * f_loss
        k = n
        for e in self.el:
            t = e[0]
            if t == "R":
                stamp(A, e[1], e[2], 1 / e[3])
            elif t == "C":
                stamp(E, e[1], e[2], e[3])
            elif t == "RQL":
                stamp(A, e[1], e[2], e[4] / (w * e[3]))
            elif t == "RQC":
                stamp(A, e[1], e[2], w * e[3] * e[4])
            elif t == "L":
                for x, s in ((e[1], 1), (e[2], -1)):
                    i = node(x)
                    if i is not None:
                        A[i, k] += s
                        A[k, i] -= s
                E[k, k] = e[3]
                k += 1
            elif t == "G":
                a, b, c, d, gm = e[1:]
                for x, s in ((a, 1), (b, -1)):
                    i = node(x)
                    for y, u in ((c, 1), (d, -1)):
                        j = node(y)
                        if i is not None and j is not None:
                            A[i, j] += s * u * gm
        if term:
            for p in self.ports.values():
                A[names[p], names[p]] += 1 / term
        # scale time to nanoseconds so that the generalised eigenproblem is well conditioned
        s = eig(-A, E * 1e9, right=False)
        return s[np.isfinite(s) & (abs(s) < 1e8)] * 1e9

    def s_params(self, f, z0=50.0):
        Y, names, _ = self._assemble(f, z0)
        p = [names[x] for x in self.ports.values()]
        rhs = np.zeros((len(names), len(p)), complex)
        for k, i in enumerate(p):
            rhs[i, k] = 1 / z0                     # 1 V source behind z0
        V = np.linalg.solve(Y, rhs)
        return 2 * V[p, :] - np.eye(len(p))

    def noise_figure(self, f, t=290.0, zs=50.0):
        """NF with source = port 1 (zs) and noiseless load at port 2."""
        Y, names, res = self._assemble(f, terminate=False)
        p1, p2 = [names[x] for x in self.ports.values()]
        Y[p1, p1] += 1 / zs
        Y[p2, p2] += 1 / 50.0
        e = np.zeros(len(names))
        e[p2] = 1
        z = np.linalg.solve(Y.T, e)                # transimpedance from any injection to out

        def h2(a, b):
            za = z[names[a]] if a in names else 0
            zb = z[names[b]] if b in names else 0
            return abs(za - zb) ** 2

        src = 4 * K_B * t * np.real(1 / zs) * abs(z[p1]) ** 2
        tot = src
        for a, b, r in res:
            tot += 4 * K_B * t / r * h2(a, b)
        for a, b, psd in self.noise:
            tot += psd * h2(a, b)
        return 10 * np.log10(tot / src)

    def transducer_gain(self, f, zs, zl):
        """GT solved directly in MNA with complex source and load impedances."""
        Y, names, _ = self._assemble(f, terminate=False)
        p1, p2 = [names[x] for x in self.ports.values()]
        Y[p1, p1] += 1 / zs
        Y[p2, p2] += 1 / zl
        i = np.zeros(len(names), complex)
        i[p1] = 1 / zs                              # 1 V source behind zs
        v = np.linalg.solve(Y, i)
        p_load = abs(v[p2]) ** 2 * np.real(1 / zl)
        p_avail = 1 / (4 * np.real(zs))
        return p_load / p_avail
