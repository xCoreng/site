# The C++ Standard Library, Priced: lab

Companion lab of the xCoreng Technologies article: 28 small programs, their recorded output and one benchmark.

Needs GCC 15 (for `std::flat_map`). With Docker:

```sh
docker run --rm -v "$PWD":/w -w /w gcc:15 ./run.sh          # build with sanitizers, run, compare outputs
docker run --rm -v "$PWD":/w -w /w gcc:15 bash -c 'g++ -std=c++23 -O2 -DNDEBUG bench/bench.cpp -o /tmp/b && /tmp/b'
```

| Path | Content |
| --- | --- |
| `src/NN_name.cpp` | one program per section of the article |
| `results/output.txt` | the output the article prints |
| `bench/bench.cpp`, `results/bench.txt` | the measurements quoted in the article |

Timings depend on the machine. This is teaching code, not production or trading software.
