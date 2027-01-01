#!/usr/bin/env bash
# Build and run every example with GCC 15, warnings as errors, AddressSanitizer and UBSan.
# ./run.sh            run and compare with results/output.txt
# ./run.sh --update   rewrite results/output.txt
set -euo pipefail
cd "$(dirname "$0")"
FLAGS="-std=c++23 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all"
mkdir -p build results
out=build/output.txt
: > "$out"
for f in src/*.cpp; do
  n=$(basename "$f" .cpp)
  g++ $FLAGS "$f" -o "build/$n"
  { echo "== $n"; "./build/$n"; } >> "$out"
done
if [[ "${1:-}" == "--update" ]]; then cp "$out" results/output.txt; echo updated; else diff -u results/output.txt "$out" && echo "28/28 outputs match"; fi
