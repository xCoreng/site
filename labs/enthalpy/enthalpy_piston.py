# enthalpy_piston.py
import cantera as ct

nasa = {s.name: s for s in ct.Species.list_from_file("nasa_gas.yaml")}
gas = ct.Solution(thermo="ideal-gas", species=[nasa["O2"], nasa["N2"]])
m, p = 1e-3, 500e3          # kg, Pa

gas.TPX = 600, p, "O2:1, N2:3.76"
h1, u1, v1 = gas.enthalpy_mass, gas.int_energy_mass, gas.v
gas.TP = 1800, p             # heat at constant pressure
h2, u2, v2 = gas.enthalpy_mass, gas.int_energy_mass, gas.v

Q = m * (h2 - h1)            # closed, constant p, only pV work
dU = m * (u2 - u1)
W = p * m * (v2 - v1)
print(f"Q = {Q:.0f} J, dU = {dU:.0f} J, p dV = {W:.0f} J")
