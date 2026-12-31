# 38 physics and engineering formulas in C++

Companion lab of the xCoreng Technologies series. One folder per formula. C++20 and Boost 1.83.0 (pinned).
All data in this lab are simulated with fixed seeds. It is teaching code, not a navigation or safety system.

| Folder | Formula | Use case |
| --- | --- | --- |
| `01-displacement` | displacement, dx = xf - xi | odometry of a differential drive warehouse robot |
| `02-position` | position, dx = x2 - x1 on one axis | absolute position of a lift car, levelling |

## Build, test, run (Ubuntu 24.04)

```sh
sudo apt-get install -y g++ cmake libboost-all-dev
cmake -S . -B build
cmake --build build -j
ctest --test-dir build --output-on-failure
./build/01-displacement/displacement 01-displacement/results   # rewrites output.txt and the CSV files
```

## 01-displacement

| File | Content |
| --- | --- |
| `include/odometry.hpp` | units (metres and encoder ticks are different types), counter wrap, three pose updates, input checks |
| `include/sim.hpp` | the simulated warehouse route, the encoders, floor markers and the UMBmark square |
| `src/main.cpp` | the experiments; every number in the article is in `results/output.txt` |
| `tests/test_displacement.cpp` | Boost.Test cases |

Simplifications: flat floor, instantaneous changes of speed, no controller, no sensor fusion, marker fixes replace the pose.
Error magnitudes are teaching values, not measurements of any product.

## 02-position

| File | Content |
| --- | --- |
| `include/position.hpp` | point and difference types, counter wrap, teaching frame with the BiSS CRC, plausibility tracker, landings, levelling |
| `include/sim.hpp` | the simulated building, ropes and sensors |
| `src/main.cpp` | the experiments; every number in the article is in `results/output.txt` |
| `tests/` | Boost.Test cases; `must_not_compile.cpp` checks at configure time that two positions cannot be added |

It is not a safety function, carries no safety integrity level and must not be connected to a lift.
The creep, rope and frame values are teaching values, not measurements of any product.
