# matter-wave-strain

Lab for the xCoreng article "Timing Matter Waves". It simulates time-of-flight neutron events from a
weld in ferritic steel, converts each arrival time into a wavelength (de Broglie), the wavelength into a
lattice spacing (Bragg), fits the reflection and turns three strains into three stresses (Hooke).

All data are simulated. Nothing here replaces a measurement on an instrument, or ISO 21432.

```bash
cargo test --release
cargo run --release              # every experiment in the article
cargo run --release -- scan      # one experiment: broglie, scan, counting, estimators,
                                 # systematics, geometry, throughput, export
```

Needs Rust 1.88 or later and no external crates. Seeds are fixed; only the throughput figures
change between machines. `results/output.txt` is the run quoted in the article.
