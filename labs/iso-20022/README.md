# ISO 20022 C++20 teaching lab (xCoreng Technologies)

All data is synthetic. IBANs use bank code `00000000` / `ZZZZ`, BICs are `ZZZ...00` (test form),
LEIs `ZZZZ00SYNTHETIC...`, ISIN `ZZSYNTH00015`, PAN starts with `999999`. Check digits are valid,
so a value could in principle collide with an issued one; none refers to a known real party.

## Build, test, run

```sh
sudo apt-get install g++ cmake libxml2-dev libpugixml-dev catch2   # Ubuntu 24.04
cmake -S . -B build && cmake --build build -j
ctest --test-dir build
./build/demo .
./build/bench reader 5000 50        # modes: none | reader | dom | pugi
cmake -S . -B build-asan -DSANITIZE=ON && cmake --build build-asan -j && ctest --test-dir build-asan
```

## Excerpts for the article (markers `// >>> excerpt:NAME` in the sources, each 20-60 lines)

| Excerpt | File | How to use | Where it applies |
|---|---|---|---|
| money | src/money.cpp | `parse_money(text, ccy)` | every amount field, ledgers |
| safe_parse | src/xml.cpp | call before touching any inbound XML | gateways, file drops, queues |
| parse_pacs008 | src/parse_pacs008.cpp | `parse_pacs008(envelope)` | interbank inbound processing |
| business_validate | src/parse_pacs008.cpp | returns violated rule codes | pre-release checks |
| escaping, build_pacs008, build_pain001, control_sum | src/build.cpp | fill structs, call builder, `check_pain001_totals` | ERP/treasury (pain.001), bank to bank (pacs.008) |
| xsd | src/xsd.cpp | `validate_xsd(element, path)` | schema gate |
| check_digits, identifiers, address | src/validate.cpp | pure functions | static data, onboarding, screening input |
| state_machine, idempotency | src/status.cpp | `open()`, then `apply()` in any arrival order | instant/RTGS/correspondent tracking |
| camt053, reconcile | src/recon.cpp | parse, then match against ledger | treasury, nostro, safeguarding |
| unpack8583, map8583 | src/card.cpp | unpack, map, review `losses` | card modernisation, data platforms |
| sese025, report | src/securities.cpp | SIMPLIFIED | custody, CSD settlement, trade reporting |
| streaming | apps/bench.cpp | pull parser for bulk files | bulk payments, statements |

## Message versions used (verify against your scheme before use)

pacs.008.001.08, head.001.001.02, pain.001.001.09, pacs.002.001.10, camt.053.001.08,
sese.025.001.09 (version varies by CSD). pacs.004, camt.056 and camt.029 appear only as state
machine events (no XML parser here). `auth.030-like` and `cain-like` are private teaching
namespaces, not ISO schemas. iso20022.org was blocked by the build environment's network policy,
so no official XSD was downloaded or tested.

## Address rule: check the date before publishing

Swift announced on 27 August 2026 a change to the SR2026 timeline; the 14 November 2026 end of
unstructured addresses in payments was deferred. The CBPR+ roadmap, version 2026.12 of
18 December 2026, says that from the 2027 release a textual rule requires fully structured or
hybrid addresses whenever an address is provided, and that the structured or hybrid address
readiness period ends in November 2027. Removal of the unstructured element from the usage
guidelines has no date. Do not read this as a confirmed network rejection date. Some Swift pages
still show the old date, and other operators have their own calendars. The lab therefore takes
`AddressPolicy` as a parameter.
- https://www.swift.com/news-events/news/swift-accepts-community-request-extend-structured-address-migration-iso-20022-payment-messages
- https://www.swift.com/sites/default/files/files/cbpr-phase2_roadmap_detailed_0.pdf
- https://www.ecb.europa.eu/paym/groups/shared/docs/a4f06-ami-pay-2026-05-05-1.5-pmpg-hybrid-postal-address-call-to-action.pdf (hybrid = TownName + Country, up to 2 AdrLine of 70)

## Actual test output

g++ 13.3.0, CMake 3.28.3, libxml2 2.9.14 (distribution build), pugixml 1.14, Catch2 3.4.0.
Library compiled with `-Wall -Wextra -Wpedantic -Werror`. The ASan+UBSan build passed the same
20 test cases.

```
Internal ctest changing into directory: lab/build
Test project lab/build
      Start  1: money is exact and per currency
 1/20 Test  #1: money is exact and per currency ...........................................   Passed    0.00 sec
      Start  2: adversarial amounts are refused
 2/20 Test  #2: adversarial amounts are refused ...........................................   Passed    0.00 sec
      Start  3: pacs.008 sample parses, validates and round trips
 3/20 Test  #3: pacs.008 sample parses, validates and round trips .........................   Passed    0.00 sec
      Start  4: bad pacs.008 fails closed
 4/20 Test  #4: bad pacs.008 fails closed .................................................   Passed    0.00 sec
      Start  5: truncation at every byte is refused
 5/20 Test  #5: truncation at every byte is refused .......................................   Passed    0.03 sec
      Start  6: XXE, billion laughs and encoding tricks are refused
 6/20 Test  #6: XXE, billion laughs and encoding tricks are refused .......................   Passed    0.00 sec
      Start  7: XSD teaching subset rejects structural errors
 7/20 Test  #7: XSD teaching subset rejects structural errors .............................   Passed    0.00 sec
      Start  8: check digits and identifiers
 8/20 Test  #8: check digits and identifiers ..............................................   Passed    0.00 sec
      Start  9: address policy
 9/20 Test  #9: address policy ............................................................   Passed    0.00 sec
      Start 10: builders escape markup and refuse unrepresentable input
10/20 Test #10: builders escape markup and refuse unrepresentable input ...................   Passed    0.00 sec
      Start 11: pain.001 control sum, count and duplicate UETR
11/20 Test #11: pain.001 control sum, count and duplicate UETR ............................   Passed    0.00 sec
      Start 12: status machine: idempotency and ordering
12/20 Test #12: status machine: idempotency and ordering ..................................   Passed    0.00 sec
      Start 13: status machine: recall before and after settlement
13/20 Test #13: status machine: recall before and after settlement ........................   Passed    0.00 sec
      Start 14: status machine: a parked contradiction is kept, not dropped
14/20 Test #14: status machine: a parked contradiction is kept, not dropped ...............   Passed    0.00 sec
      Start 15: pacs.002 parsing never assumes success
15/20 Test #15: pacs.002 parsing never assumes success ....................................   Passed    0.00 sec
      Start 16: camt.053 reconciliation
16/20 Test #16: camt.053 reconciliation ...................................................   Passed    0.00 sec
      Start 17: ISO 8583 mapping masks the PAN and reports loss
17/20 Test #17: ISO 8583 mapping masks the PAN and reports loss ...........................   Passed    0.00 sec
      Start 18: securities and reporting examples
18/20 Test #18: securities and reporting examples .........................................   Passed    0.00 sec
      Start 19: review regressions: balances, entry status, matching, dates, namespaces
19/20 Test #19: review regressions: balances, entry status, matching, dates, namespaces ...   Passed    0.00 sec
      Start 20: random mutations only ever produce Error or a parsed result
20/20 Test #20: random mutations only ever produce Error or a parsed result ...............   Passed    0.29 sec

100% tests passed, 0 tests failed out of 20

Total Test time (real) =   0.38 sec
```

Direct run of the Catch2 binary:

```
lab/tests/test_lab.cpp:391: warning:
  mutations accepted=1065 refused=18935

===============================================================================
All tests passed (2349 assertions in 20 test cases)
```

## Benchmark (honest and narrow)

Intel Xeon @ 2.30 GHz (KVM virtual machine, 4 vCPU, 15 GiB), Linux 6.18, g++ 13.3.0 `-O3 -DNDEBUG`,
single thread, 50 measured runs after 3 warm-ups (1-transaction runs are batches of 100).
Task: parse and sum every `IntrBkSttlmAmt` exactly. Message is a reduced pacs.008-like bulk
document (602 bytes / 1 transaction, 2,069,081 bytes / 5000; CBPR+ itself is one per message).
No XSD, no safety pre-check, no business validation. `none` = process baseline incl. message.

First execution:
```
none tx=1 bytes=602 runs=0 peak_rss_kb=4616
reader tx=1 bytes=602 runs=50 median_us=6.36203 min_us=6.06812 max_us=8.01949 MB_per_s=94.6239 peak_rss_kb=5548
dom tx=1 bytes=602 runs=50 median_us=6.26523 min_us=5.71588 max_us=7.07606 MB_per_s=96.0859 peak_rss_kb=5396
pugi tx=1 bytes=602 runs=50 median_us=0.47204 min_us=0.46603 max_us=0.91424 MB_per_s=1275.32 peak_rss_kb=4628
none tx=5000 bytes=2069081 runs=0 peak_rss_kb=8696
reader tx=5000 bytes=2069081 runs=50 median_us=14093.9 min_us=13892.2 max_us=17336.9 MB_per_s=146.807 peak_rss_kb=8700
dom tx=5000 bytes=2069081 runs=50 median_us=21227.7 min_us=18146.2 max_us=25062.2 MB_per_s=97.471 peak_rss_kb=27620
pugi tx=5000 bytes=2069081 runs=50 median_us=3022.26 min_us=2952.3 max_us=4014.59 MB_per_s=684.613 peak_rss_kb=16376
```
Second execution:
```
none tx=1 bytes=602 runs=0 peak_rss_kb=4584
reader tx=1 bytes=602 runs=50 median_us=6.33495 min_us=6.06443 max_us=6.95237 MB_per_s=95.0284 peak_rss_kb=5512
dom tx=1 bytes=602 runs=50 median_us=6.27525 min_us=5.8262 max_us=6.90216 MB_per_s=95.9324 peak_rss_kb=5412
pugi tx=1 bytes=602 runs=50 median_us=0.47293 min_us=0.46258 max_us=0.91534 MB_per_s=1272.92 peak_rss_kb=4636
none tx=5000 bytes=2069081 runs=0 peak_rss_kb=8720
reader tx=5000 bytes=2069081 runs=50 median_us=13960.8 min_us=13849.9 max_us=14542.3 MB_per_s=148.206 peak_rss_kb=8696
dom tx=5000 bytes=2069081 runs=50 median_us=21737 min_us=18190.6 max_us=24926.5 MB_per_s=95.1871 peak_rss_kb=27564
pugi tx=5000 bytes=2069081 runs=50 median_us=3080.67 min_us=2970.94 max_us=3310.47 MB_per_s=671.633 peak_rss_kb=16368
```
Reading: on the 2 MB message the libxml2 reader was about 1.5x faster than libxml2 DOM and showed
no measurable extra peak memory (DOM: about +19 MB). pugixml DOM was about 4.6x faster than the
libxml2 reader, but it is a lighter parser that does not enforce XML well-formedness as strictly,
so it is not a like-for-like replacement at a trust boundary. On the tiny message libxml2 reader
and DOM are equal. A VM gives noisy numbers; measure on your own hardware.

## Known limits

- The XSD is a hand-written TEACHING SUBSET, not the official ISO 20022 or CBPR+ schema. Passing
  it proves nothing about network acceptance.
- No CBPR+ / SEPA / market infrastructure usage guideline rules beyond those shown.
- No XML signatures, transport security, authentication, sanctions screening or fraud checks.
- IBAN length table has 8 countries, currency table 12 codes; unknown values are refused.
- Parser handles one pacs.008 transaction, IBAN accounts and BICFI agents only.
- camt.053: one TxDtls per entry, single page, no batch bookings; reconciliation is O(n*m).
- State machine is in memory: no persistence, no locking, unbounded parked and dedup stores, no
  timeouts; returns are not reconciled with charges or FX.
- ISO 8583 profile is ASCII and invented for teaching; real network dialects differ. PAN stays in
  process memory in `CardMessage` (not zeroised): this code is not PCI DSS compliant.
- sese.025 and the derivatives record are simplified; `TradDtls` and report fields are not complete.
- Identifier checks prove format and check digits only, not existence or ownership.
- Hybrid address: duplication of town/country inside AdrLine is not detected.
- The safety gate rejects any message containing the text `<!DOCTYPE`, even inside a comment.
- `FIN X` character rule is applied to identifiers only.
