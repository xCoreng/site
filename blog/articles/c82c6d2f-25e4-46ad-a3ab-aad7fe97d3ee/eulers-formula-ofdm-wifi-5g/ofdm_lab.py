"""OFDM laboratory: Euler's formula at work. Synthetic data, fixed seed. Needs numpy only."""
import json, time, numpy as np
rng = np.random.default_rng(1748)
R = {}
# 1. Euler identity and formula in floating point
R['identity_abs'] = float(abs(np.exp(1j*np.pi) + 1))
x = rng.uniform(-np.pi, np.pi, 100000)
R['formula_max_err'] = float(np.max(np.abs(np.exp(1j*x) - (np.cos(x) + 1j*np.sin(x)))))
N = 64; CP = 16                      # 802.11a/g like: 20 MHz, 64-point IFFT, 0.8 us guard
used = np.r_[1:27, 38:64]            # 52 occupied bins; pilots are sent but not counted
pil = np.array([7, 21, 43, 57]); data = np.setdiff1d(used, pil); ND = len(data)
R['n_data'] = int(ND)
# 2. orthogonality
n = np.arange(N)
E = np.exp(2j*np.pi*np.outer(np.arange(N), n)/N)
G = E @ E.conj().T / N
R['orth_max_offdiag'] = float(np.max(np.abs(G - np.eye(N))))
G2 = np.exp(2j*np.pi*np.outer([5, 5.5], n)/N)
R['half_spacing_leak'] = float(abs(G2[0] @ G2[1].conj())/N)
# 3. direct sum of exponentials versus IFFT
R['dft'] = []
for M in (64, 512, 4096):
    X = rng.standard_normal(M) + 1j*rng.standard_normal(M)
    W = np.exp(2j*np.pi*np.outer(np.arange(M), np.arange(M))/M)
    a = W @ X / M; b = np.fft.ifft(X)
    R['dft'].append(dict(N=M, direct_mults=M*M, fft_mults=int(M/2*np.log2(M)), ratio=M*M/(M/2*np.log2(M)), max_err=float(np.max(np.abs(a-b)))))
# constellations (Gray)
def qam(bits, M):
    k = int(np.log2(M))//2
    b = bits.reshape(-1, 2*k)
    def pam(c):
        g = c.copy()
        for i in range(1, k): g[:, i] ^= g[:, i-1]
        v = g @ (1 << np.arange(k)[::-1])
        return 2*v - (2**k - 1)
    s = pam(b[:, :k]) + 1j*pam(b[:, k:])
    return s/np.sqrt(2*(M-1)/3)
def deqam(s, M):
    k = int(np.log2(M))//2; L = 2**k
    s = s*np.sqrt(2*(M-1)/3)
    def bits(v):
        v = np.clip(np.round((v + L - 1)/2), 0, L-1).astype(int)
        v ^= v >> 1
        return (v[:, None] >> np.arange(k)[::-1]) & 1
    return np.hstack([bits(s.real), bits(s.imag)]).ravel()
def channel(L, decay=3.0):
    p = np.exp(-np.arange(L)/decay); p /= p.sum()
    return np.sqrt(p/2)*(rng.standard_normal(L) + 1j*rng.standard_normal(L))
def cnoise(shape, var):
    return np.sqrt(var/2)*(rng.standard_normal(shape) + 1j*rng.standard_normal(shape))
NS = 64
def trial(M, snr_db, h, mode, cp=CP):
    bits = rng.integers(0, 2, NS*ND*int(np.log2(M)))
    s = qam(bits, M).reshape(NS, ND)
    n0 = 10**(-snr_db/10)
    H = np.fft.fft(h, N)
    if mode.startswith('ofdm'):
        X = np.zeros((NS, N), complex); X[:, data] = s; X[:, pil] = 1
        x = np.fft.ifft(X, axis=1)*np.sqrt(N)
        g = cp if mode == 'ofdm' else 0
        tx = np.hstack([x[:, N-g:], x]).ravel()
        y = np.convolve(tx, h)[:tx.size] + cnoise(tx.size, n0)
        y = y.reshape(NS, N+g)[:, g:]
        Y = np.fft.fft(y, axis=1)/np.sqrt(N)
        sh = (Y/H)[:, data]
    else:                               # single carrier, same symbols, block with cyclic prefix
        b = s.ravel(); K = 64; b2 = b.reshape(-1, K)
        tx = np.hstack([b2[:, -CP:], b2]).ravel()
        y = np.convolve(tx, h)[:tx.size] + cnoise(tx.size, n0)
        y = y.reshape(-1, K+CP)[:, CP:]
        if mode == 'sc_raw':
            sh = y/h[0]
        else:                           # single carrier with one-tap MMSE in the frequency domain
            Hk = np.fft.fft(h, K); Wk = Hk.conj()/(np.abs(Hk)**2 + n0)
            sh = np.fft.ifft(np.fft.fft(y, axis=1)*Wk, axis=1)/np.mean(Wk*Hk)
    return np.mean(deqam(sh.ravel(), M) != bits)
snrs = list(range(0, 41, 4)); NCH = 300
chs = [channel(9) for _ in range(NCH)]
R['ber'] = {'snr': snrs}
for M in (4, 16):
    for mode in ('ofdm', 'ofdm_nocp', 'sc_raw', 'sc_mmse'):
        R['ber'][f'{mode}_{M}'] = [float(np.mean([trial(M, s, h, mode) for h in chs])) for s in snrs]
# 4. guard length sweep, 16-QAM at 40 dB, 9-tap channel (8 samples = 400 ns of spread)
R['cp_sweep'] = [dict(cp=c, ber=float(np.mean([trial(16, 40, h, 'ofdm' if c else 'ofdm_nocp', c) for h in chs]))) for c in (0, 2, 4, 6, 8, 16)]
# 5. exactness of the cyclic prefix: no noise, one symbol
h = chs[0]; X = np.zeros(N, complex); X[data] = qam(rng.integers(0, 2, ND*4), 16)
x = np.fft.ifft(X); tx = np.r_[x[-CP:], x]
Y = np.fft.fft(np.convolve(tx, h)[CP:CP+N])
R['cp_exact_err'] = float(np.max(np.abs(Y - np.fft.fft(h, N)*X)))
# 6. carrier frequency offset (fraction of the subcarrier spacing), flat channel, 30 dB
R['cfo'] = []
for eps in (0, 0.005, 0.01, 0.02, 0.05, 0.1):
    s = qam(rng.integers(0, 2, 4000*ND*4), 16).reshape(4000, ND)
    X = np.zeros((4000, N), complex); X[:, data] = s
    x = np.fft.ifft(X, axis=1)*np.sqrt(N)
    y = x*np.exp(2j*np.pi*eps*n/N) + cnoise(x.shape, 1e-3)
    Y = np.fft.fft(y, axis=1)[:, data]/np.sqrt(N)
    Y *= np.exp(-1j*np.angle(np.vdot(s, Y)))      # common phase removed, as pilots would
    sinr = 10*np.log10(np.mean(np.abs(s)**2)/np.mean(np.abs(Y-s)**2))
    R['cfo'].append(dict(eps=eps, sinr_db=float(sinr)))
# 7. peak to average power ratio, QPSK, 4x oversampling
R['papr'] = {}
thr = np.arange(4, 13.01, 0.25); R['papr']['thr_db'] = thr.tolist()
for M in (64, 256, 1024):
    X = qam(rng.integers(0, 2, 20000*M*2), 4).reshape(20000, M)
    Z = np.zeros((20000, 4*M), complex); Z[:, :M//2] = X[:, :M//2]; Z[:, -M//2:] = X[:, M//2:]
    p = np.abs(np.fft.ifft(Z, axis=1))**2
    v = 10*np.log10(p.max(1)/p.mean(1))
    R['papr'][str(M)] = dict(ccdf=[float(np.mean(v > t)) for t in thr], q999=float(np.quantile(v, 0.999)), median=float(np.median(v)))
json.dump(R, open('results.json', 'w'), indent=1)
for k, v in R.items():
    if k != 'papr': print(k, v if k != 'ber' else '\n'.join(f'  {a}: ' + ' '.join(f'{z:.2e}' for z in b) for a, b in v.items()))
print({k: (v['median'], v['q999']) for k, v in R['papr'].items() if k != 'thr_db'})
# 8. channel estimated from one known training symbol instead of given to the receiver
def est_trial(snr_db, h, kind):
    bits = rng.integers(0, 2, NS*ND*4); s = qam(bits, 16).reshape(NS, ND)
    n0 = 10**(-snr_db/10)
    T = np.zeros(N, complex); T[used] = 1 - 2*rng.integers(0, 2, used.size)
    X = np.zeros((NS, N), complex); X[:, data] = s; X[:, pil] = 1
    X = np.vstack([T, X])
    x = np.fft.ifft(X, axis=1)*np.sqrt(N)
    tx = np.hstack([x[:, -CP:], x]).ravel()
    y = np.convolve(tx, h)[:tx.size] + cnoise(tx.size, n0)
    Y = np.fft.fft(y.reshape(NS+1, N+CP)[:, CP:], axis=1)/np.sqrt(N)
    H = np.fft.fft(h, N)[used]
    Hls = Y[0, used]/T[used]
    if kind == 'perfect': Hh = H
    elif kind == 'ls': Hh = Hls
    else:                       # keep only 16 channel taps (no longer than the prefix), least squares fit
        F = np.exp(-2j*np.pi*np.outer(used, np.arange(CP))/N)
        Hh = F @ np.linalg.lstsq(F, Hls, rcond=None)[0]
    full = np.ones(N, complex); full[used] = Hh
    return np.mean(deqam((Y[1:]/full)[:, data].ravel(), 16) != bits)
R['est'] = {'snr': [12, 20, 28]}
for kind in ('perfect', 'ls', 'taps'):
    R['est'][kind] = [float(np.mean([est_trial(s, h, kind) for h in chs])) for s in R['est']['snr']]
json.dump(R, open('results.json', 'w'), indent=1)
print(R['est'])
# 9. a typical channel of the set (first tap power share closest to the median), used for Figure 7
share = np.array([abs(h[0])**2/np.sum(np.abs(h)**2) for h in chs])
hx = chs[int(np.argmin(np.abs(share - np.median(share))))]
R['example'] = dict(taps=np.abs(hx).tolist(), gain=np.abs(np.fft.fft(hx, N)).tolist())
json.dump(R, open('results.json', 'w'), indent=1)
