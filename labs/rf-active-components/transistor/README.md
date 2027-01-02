# 915 MHz small-signal gain stage (series article 1, RF transistors)

SIMULATION ONLY. No board was built, no part was measured, no certification is implied.
The transistor is a generic Si/SiGe RF NPN model (see `device.py`), not a real part number.

## Run
```
pip install numpy scipy
apt-get install ngspice            # only for the cross-check
python3 lab.py > output.txt        # about 25 s, writes results.json
python3 ngspice_check.py           # adds the "ngspice" key to results.json
python3 search.py                  # optional: how the stabiliser was chosen
python3 design.py                  # optional: how the matching networks were chosen
```
Run `lab.py` before `ngspice_check.py`, because `lab.py` rewrites `results.json`.

## Design history
The emitter resistor is 130 ohm. An earlier revision used 100 ohm and exceeded the 6 mA total supply budget when hot.
The stabiliser and matching values were chosen with 100 ohm (`search.py`, `design.py`; `search_output.txt` and
`design_output.txt` were produced then) and retained. Every reported number comes from `lab.py` with 130 ohm.
`results.json` holds total supply current (`ICC_mA`, collector plus divider), a hot worst corner (`supply_corner`)
and the natural frequencies of the linearised network (`poles_max_real_rad_s`, computed by `mna.py`).

## Versions used
Python 3.13.18, NumPy and SciPy as recorded in `results.json` under `versions`, ngspice 42 (Ubuntu package 42+ds-3build1).

## Files
| File | Content |
|---|---|
| `device.py` | Gummel-Poon DC solve, temperature laws, hybrid-pi linearisation |
| `mna.py` | complex MNA, S-parameters, adjoint noise analysis, transducer gain |
| `twoport.py` | K, mu, MSG, MAG, Mason U, stability circles, conjugate match |
| `amp.py` | full stage netlist and chosen component values |
| `search.py`, `design.py` | stabiliser and E24 matching searches |
| `lab.py` | all studies, closed form versus numerical, Monte Carlo (fixed seeds 1 and 2) |
| `ngspice_check.py` | independent bias, AC and noise check |

## Limits
Linear small-signal model; no P1dB, IP3 or large-signal behaviour. Parasitics are assumed values, not extracted
from a layout. No microstrip or PCB model, no coupling between parts. Passive Q follows a simple sqrt(f) law.
The generic model has no flicker noise, no breakdown, no self-heating and no transit-time excess phase.
