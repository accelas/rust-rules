# Pipeline budget experiment

Copy this outline into a benchmark or test report. Use the workload's agreed limits. Without a limit, report measurements and leave the threshold undecided.

- Operation and independent output oracle
- Input generator, seed, record size and maximum record
- Fixed workers, batch size, queue capacity and sink speed
- Processes and native allocations included in the measurement
- Peak live byte limit and allowed copied bytes per input byte

| Run | Input bytes | Bytes consumed before first output | Peak live bytes | Copied bytes | Output verified |
|---|---:|---:|---:|---:|---|
| Small | | | | | |
| Large | | | | | |
| Large with skew | | | | | |
| Stalled sink | | | | | |

Generate records incrementally. Keep concurrency and batch size fixed. Compare large and small runs using the same measurement method. Pause the sink until saturation, then resume and cancel in separate runs. Check that retained work stays within the agreed budget and cancellation releases it. Record unavailable measurements explicitly. Peak RSS alone cannot show how many bytes were copied.
