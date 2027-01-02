# 38 physics and engineering formulas in C++

Companion lab of the xCoreng Technologies series. One folder per formula. C++20 and Boost 1.83.0 (pinned).
Labs 01 to 03 and 05 use data simulated with fixed seeds. Lab 04 uses real AIS files that you download yourself.
It is teaching code, not a navigation or safety system.

| Folder | Formula | Use case |
| --- | --- | --- |
| `01-displacement` | displacement, dx = xf - xi | odometry of a differential drive warehouse robot |
| `02-position` | position, dx = x2 - x1 on one axis | absolute position of a lift car, levelling |
| `03-average-speed` | average speed, S = d/t | enforcement between two gantries, with bounds on d and t |
| `04-linear-speed` | linear speed, v = dS/dT | speed of ships over short windows from AIS positions |
| `05-acceleration` | acceleration, a = (v - u)/t | harsh braking detection in vehicle telemetry |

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

## 03-average-speed

| File | Content |
| --- | --- |
| `include/average_speed.hpp` | units, strict UTC stamps, the lower bound on speed, plate matching with expiry, average over legs |
| `include/road.hpp` | a simulated carriageway measured with Boost.Geometry |
| `include/sim.hpp` | the simulated traffic and gantry stamps |
| `src/main.cpp` | the experiments; every number in the article is in `results/output.txt` |
| `tests/` | Boost.Test cases |

It is not a type approved speed meter and must not be used to fine anybody. One section, one direction, and passages
fed in time order. Durations come from UTC labels, which do not count leap seconds. Records are not signed or encrypted.
Clock, survey and plate reader error sizes are teaching values.

## 04-linear-speed

| File | Content |
| --- | --- |
| `include/linear_speed.hpp` | units, geodesic distance on WGS 84, chord, polyline and least squares speeds, turning hull |
| `include/window.hpp` | centred and trailing windows with coverage and gap rules, live monitor on a circular buffer |
| `include/tracks.hpp` | reader of the Danish Maritime Authority CSV and the cleaning rules, including track cuts |
| `src/main.cpp` | the experiments; every number in the article is in `results/<day>/output.txt` |
| `tests/` | Boost.Test cases |

The results of this lab contain data from the Danish Maritime Authority that is used in accordance with the conditions
for the use of Danish public data. The AIS files themselves are not redistributed here. Download and unzip:

| File | SHA-256 of the zip |
| --- | --- |
| <http://aisdata.ais.dk/2024/aisdk-2024-06-15.zip> | `0ac579c87d1d115ce9886ecf3b4b8ccc85bd943d6d1ad7af4877ea0d651df29b` |
| <http://aisdata.ais.dk/2025/aisdk-2025-01-15.zip> | `1898732bd26cbe99d842cb071c81186b0c0a037b96b1daee0477377ca6d67ab0` |

```sh
mkdir -p results/mine
./build/04-linear-speed/linear_speed aisdk-2024-06-15.csv results/mine
```

The program prints no vessel identities. The coverage, gap, jump and steadiness thresholds are choices of this lab.
It is not a navigation or safety system.

## 05-acceleration

| File | Content |
| --- | --- |
| `include/acceleration.hpp` | units, the formula, trailing window estimator on a circular buffer, event detector with hysteresis |
| `include/sim.hpp` | simulated driving with a known true acceleration, speed sensors and accelerometer |
| `include/score.hpp` | recall, precision and delay against the true events |
| `src/main.cpp` | the experiments; every number in the article is in `results/output.txt` (about 90 s to run) |
| `tests/` | Boost.Test cases |

All data is simulated. The 3.0 m/s^2 threshold, the 0.5 s minimum duration and the sensor noise values are choices of
this lab, not a standard and not measurements of any product. It is not a safety function and must not be used to
score or price a real driver.
