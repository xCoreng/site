"""Run every calculation and write results.json."""
import json
import platform
from pathlib import Path

import cantera as ct

import cycles
import derived
import flame
import heating_values
import piston
import profiles
import rocket


def rounded(x):
    if isinstance(x, float):
        return float(f"{x:.7g}")
    if isinstance(x, dict):
        return {k: rounded(v) for k, v in x.items()}
    if isinstance(x, list):
        return [rounded(v) for v in x]
    return x


def main():
    results = dict(
        meta=dict(python=platform.python_version(), cantera=ct.__version__,
                  data=["nasa_gas.yaml", "nasa_condensed.yaml",
                        "nDodecane_Reitz.yaml (c12h26 only)"],
                  units="SI unless the key says otherwise; LHV/HHV in MJ/kg"),
        piston=piston.run(), heating_values=heating_values.run(),
        flame=flame.run(), cycles=cycles.run(), rocket=rocket.run(),
        profiles=profiles.run(), derived=derived.run())
    path = Path(__file__).with_name("results.json")
    path.write_text(json.dumps(rounded(results), indent=1) + "\n")
    return results


if __name__ == "__main__":
    main()
