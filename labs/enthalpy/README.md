# Enthalpy at Work: From the Piston to the Rocket Nozzle (lab)

Code behind the xCoreng article. Every number is in `results.json`.

```bash
python -m venv /tmp/venv && /tmp/venv/bin/pip install -r requirements.txt
/tmp/venv/bin/python run_all.py     # writes results.json
/tmp/venv/bin/python -m pytest -q
```

Generated with Python 3.13 and Cantera 3.2.0.

| File | Content |
|---|---|
| `piston.py` | h, u, pv; Q = dH = dU + p dV |
| `heating_values.py` | LHV/HHV from formation enthalpies |
| `flame.py` | flame temperature, constant pressure vs constant volume |
| `cycles.py` | Otto, Diesel, ideal turbocharger turbine |
| `rocket.py` | chamber equilibrium, nozzle, vacuum Isp |
| `profiles.py` | p-v traces and RS-25 nozzle stations for the figures |
| `derived.py` | arithmetic quoted in the article (published or hypothetical inputs) |
| `enthalpy_piston.py` | the short listing printed in the article |

## Data

- Gas species: NASA Glenn polynomials in Cantera's `nasa_gas.yaml`. `gri30.yaml` is not used.
- Liquid water: `nasa_condensed.yaml`.
- n-Dodecane gas is not in `nasa_gas.yaml`; `c12h26` comes from Cantera's `nDodecane_Reitz.yaml`.
- Liquid formation enthalpies (NIST WebBook):
  [iso-octane -259.3](https://webbook.nist.gov/cgi/cbook.cgi?ID=C540841&Mask=2),
  [ethanol -276](https://webbook.nist.gov/cgi/cbook.cgi?ID=C64175&Mask=2),
  [n-dodecane -352.1 kJ/mol](https://webbook.nist.gov/cgi/cbook.cgi?ID=C112403&Mask=2FF).
- Cryogenic reactants (NASA CEA cards as printed by RocketCEA):
  [H2(L) -2154 cal/mol at 20.27 K, O2(L) -3102 cal/mol at 90.18 K](https://rocketcea.readthedocs.io/en/latest/std_examples.html),
  [CH4(L) -21390 cal/mol at 111.66 K](https://rocketcea.readthedocs.io/en/latest/temperature_adjust.html).

## Published values used for comparison

- LHV/HHV of H2, CH4, ethanol: [Engineering ToolBox](https://www.engineeringtoolbox.com/fuels-higher-calorific-values-d_169.html).
- HHV of iso-octane and n-dodecane: NIST measured liquid combustion enthalpies
  (5461.3 and 8086.0 kJ/mol, links above). This is a consistency check rather
  than an independent one, since NIST formation enthalpies derive from the same measurements.
- [RS-25 data sheet](https://www.l3harris.com/sites/default/files/2024-07/l3harris-ar-rs-25-spec-sheet.pdf):
  452.3 s vacuum, area ratio 69, O/F 6.03, 2994 psia.
- [Merlin 1D Vacuum](https://en.wikipedia.org/wiki/SpaceX_Merlin) (secondary source):
  348 s, area ratio 165, 9.7 MPa. **O/F = 2.36 is our assumption**, not on that page.
- [Raptor Vacuum](https://en.wikipedia.org/wiki/SpaceX_Raptor) (secondary source):
  382 s and area ratio 200 are **2016 design targets**, not measured performance of a
  flying engine; O/F about 3.6 is for the family. **300 bar is our assumption.**
- [CEA reference case](https://rocketcea.readthedocs.io/en/latest/std_examples.html):
  LOX/LH2, 1000 psia, O/F 6, area ratio 40: Tc 3483.35 K, Isp vac 451.7 s
  (equilibrium), 436.7 s (frozen at throat). This lab: 3488 K, 451.7 s, 436.9 s.

## What each model omits

- **Piston:** ideal gas, frozen air composition, quasi-static, no friction or heat loss.
- **Heating values:** 298.15 K, ideal-gas products, complete combustion.
- **Flame temperature:** adiabatic equilibrium with gas-phase fuel at 298.15 K, so no
  evaporative cooling; dry air without argon; 23 product species plus the fuel; no soot,
  no kinetics, no heat loss. Flame temperatures were not checked against literature.
- **Otto/Diesel:** air-standard. Heat is added to air (1800 kJ/kg); no combustion
  chemistry, dissociation, residual gas, heat loss, friction, pumping or finite burn
  time. Real brake efficiencies are far lower. The two cycles are at different
  compression ratios (10 and 18).
- **Turbocharger:** isentropic turbine and compressor, steady flow, assumed inlet
  state (900 K, 2.5 bar, phi 0.65), complete combustion products, no exhaust pulses,
  bearing or wastegate losses. The turbine "surplus" shrinks a lot in real hardware.
- **Rocket:** 1-D ideal flow, infinite-area chamber, complete mixing, no boundary
  layer, divergence, film cooling, finite-rate chemistry, condensation or engine cycle
  (gas-generator flow lowers Merlin's delivered Isp). n-Dodecane stands in for RP-1.
  Real Isp is expected between or below the equilibrium and frozen limits; agreement
  of one limit with a data sheet does not validate that limit.
