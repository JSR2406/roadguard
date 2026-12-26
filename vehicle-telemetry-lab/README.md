# Vehicle Telemetry Lab (RoadGuard companion)

An **AI-assisted learning prototype** for C11/C++17 systems programming, Linux SocketCAN, defensive parsing and telemetry quality checks. It is entirely fictional and separate from RoadGuard's existing app. It is not vehicle-control software or an automotive safety product. No actual OEM message IDs, physical CAN bus, hardware or standards compliance are implied.

## Run on Linux

Requires GCC, G++, Make, Python 3 and Linux CAN headers. Build/test:

```sh
make test
./build/telemetry-lab fixtures/synthetic.csv
```

The Makefile uses strict warnings and UndefinedBehaviorSanitizer by default. No third-party libraries, cloud credentials, real car, or network service are needed.

## Design

```text
synthetic CSV or optional local vcan0 receive-only adapter
        -> strict frame parser
        -> C decoder (fictional payload)
        -> C++ monitor / bounded FIFO
        -> per-sample JSON and aggregate quality counters
```

The fictitious 11-bit identifier 0x321 carries five bytes: unsigned big-endian speed in tenths of km/h, signed big-endian temperature in tenths of °C, and an 8-bit sequence. Any ID/value is for demonstration only. The monitor rejects malformed payloads, unknown IDs, repeated sequence values and backwards timestamps; it counts sequence gaps and gaps over 1 s and evicts old samples from a bounded FIFO. A gap count is an event count, not a measured loss rate.

## Linux adapter

`./build/telemetry-lab --vcan` is optional and **receive-only**, binds only the named local vcan0 interface, polls for up to five seconds, filters the fictional frame ID and never transmits. Run only in a disposable virtual CAN lab where vcan0 is configured as a virtual device. The build verifies the Linux headers; this run environment did not have vcan0, so successful live virtual-bus reception **has not been verified**. Never connect this educational prototype to actual vehicles.

Reference: [Linux kernel SocketCAN documentation](https://docs.kernel.org/networking/can.html).

## Verification, 26 Dec 2026

- GCC/G++ 14.2 on Linux; compilation with strict warnings and UBSan.
- 31 assertions covering parsing, C decoder, unsigned/signed endianness, bounds, wraparound, duplicates, timestamp rollback, gaps and bounded retention.
- CLI integration tests passed: nine synthetic rows produce four accepted samples, one malformed line, one unknown ID, one rejected value, one duplicate, one sequence gap, one timestamp rollback and one stale gap. A missing input file returns exit 2.
- vcan0 absence returns exit 2 and directs the learner to offline replay. No live hardware test has been run.

## Learning and interview checklist

This is a starting implementation for hands-on study, not evidence of independent mastery. Before adding the project as personal experience to a resume, the learner should run the commands, explain the design, modify at least one test and implement a small improvement independently.

1. Explain what a CAN frame identifier and payload length mean vs fictional signals.
2. Trace byte-to-value conversion, signed conversion, sequence wraparound, bounds and invalid input.
3. Explain why the FIFO's memory is bounded and what each counter does.
4. Explain socket binding, filters, poll, read, return codes and RAII cleanup.
5. Add and test a configurable stale threshold or statistically defined gap metric.
6. Describe why synthetic tests do not demonstrate real-vehicle correctness or RTOS expertise.

AddressSanitizer + UBSan also passed with leak detection disabled; LeakSanitizer is unsupported in the current traced environment.
