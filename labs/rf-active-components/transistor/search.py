import itertools, numpy as np, amp, twoport as tp
dc, ss = amp.nominal_ss()
freqs = np.logspace(7, np.log10(12e9), 90)
res = []
for rser, rpar, rbs, rfb in itertools.product([0,4.7,10,15,22,33,47], [None,150,220,330,470,680,1000,2200], [0,4.7,10], [None,470,560,680,820,1000,1200,1500,2200]):
    st = dict(amp.STAGE, RSER=rser, RPAR=rpar, RBS=rbs, RFB=rfb)
    n = amp.stage_net(ss, st)
    S0 = n.s_params(915e6)
    if tp.rollett_k(S0) < 1: continue
    g = 10*np.log10(tp.mag(S0))
    if g < 12: continue
    res.append((g, rser, rpar, rbs, rfb, st))
res.sort(key=lambda r: -r[0])
best = []
for r in res:
    n = amp.stage_net(ss, r[5])
    m = min(tp.mu(n.s_params(f)) for f in freqs)
    if m > 1.03:
        best.append((r[0], n.noise_figure(915e6), m) + r[1:5])
    if len(best) >= 12: break
print(len(res))
for b in best: print(b)
print("none", [tp.mu(amp.stage_net(ss).s_params(f)) for f in (1e7,1e8,3e8,915e6,2e9,4e9,6e9)])
S=amp.stage_net(ss).s_params(915e6); print(tp.rollett_k(S), 10*np.log10(tp.msg(S)), np.abs(S))
