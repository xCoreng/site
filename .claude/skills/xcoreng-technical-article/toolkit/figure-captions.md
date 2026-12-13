latencia: Figure 1. Typical tick-to-trade latency by technology, from Linux kernel sockets (5 to 20 µs) and C++ with kernel bypass (1 to 3 µs) to a complete FPGA pipeline (150 to 450 ns) and the 13.9 ns STAC-T0 network I/O record. Values other than STAC-T0 are orders of magnitude for well-tuned systems.

jornada: Figure 2. The tick-to-trade journey of a single market event in eight blocks, from the exchange matching engine and co-location network to RX, parsing, order book, strategy, pre-trade risk and order transmission. Blocks 1 and 2 lie outside the FPGA; Blocks 3 to 8 form the hardware critical path.

orcamento: Figure 3. Wire-to-wire latency budget of a 25 GbE reference design, broken down by block, totaling 150 to 450 ns with a reference value of about 230 ns. Nearly half of the budget is consumed at the RX and TX edges and in wire time rather than in strategy logic.

arquitetura: Figure 4. Reference architecture separating the FPGA data plane (ingress, A/B arbitration, parser, book, trigger, inline risk and order egress) from the host CPU control plane, linked by PCIe with CSRs and DMA and synchronized by PTP. The narrow fast path handles the critical path; the wide slow path handles parameters, sessions, recovery and audit.

c4n12: Figure 5. C4 model, Levels 1 and 2: the trading system in context with the exchange (UDP multicast market data, TCP order entry) and the trading desk and risk function, and its two containers in the co-location rack, the FPGA card and the host server.

c4n3: Figure 6. C4 model, Level 3: the component chain inside the FPGA, from receive transceiver and PCS through MAC, A/B arbitration, parser, book, strategy, risk and order generator to the transmit transceiver, alongside the CSR bank, DMA engine and PTP-disciplined timestamp module.

cutthrough: Figure 7. True cut-through on the wire: the arrival time of the decisive field at 10 GbE and 25 GbE versus the start of order transmission, including the speculative-transmission window bounded by the TCP checksum at byte 50 of the outbound frame.

risco: Figure 8. Pre-trade risk checks executed in parallel in hardware (price collar, fat-finger check, maximum notional, exposure and position, message throttle and kill switch), combined by a logical AND before order release, with FCS corruption shown only as a last-resort abort path.

b3: Figure 9. The B3 setup: Binary UMDF market data (SBE, market by order, A/B incremental feeds, instrument definition and snapshot recovery) and TCP order entry through EntryPoint or Binary EntryPoint, with LiNe and Line EntryPoint pre-trade risk ahead of the PUMA matching engine.

decisao: Figure 10. Decision tree for adopting FPGA trading, based on strategy horizon, co-location availability, competitive landscape, frequency of logic changes, and budget and investment horizon.
