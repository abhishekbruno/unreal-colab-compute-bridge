# Presented-frame capture

The official PresentMon 2.6.1 console executable was downloaded from the
upstream release and matched the SHA-256 digest from its release asset metadata.
It ran and advertised the console capture flags. A live capture against the
disposable Unreal process was blocked because Windows denied the ETW trace
session. The official tool reported that this session requires an administrator
or an account in Performance Log Users. No account privileges were changed.

For a permitted capture, select the exact Unreal PID and use the official
console options `--process_id PID --v1_metrics --date_time --timed 30
--terminate_after_timed --output_file FILE`. Pick the relevant viewport swap
chain using separate observation before reporting FPS. Then use
`python -m uccb.presented_frames FILE --pid PID --swap-chain HEX_ADDRESS`.
The parser ignores other PIDs and swap chains, drops the first interval at the
capture boundary and reports displayed intervals only when at least 100
observations are available. Slate callback timings are independent diagnostics.

## Approved elevated capture

The elevated trace recorded 6,125 presents for the disposable Unreal PID
across six swap chains. The two highest-volume chains did not pass strict
positive-interval validation for the entire trace. Two other chains each
contained 239 presents and yielded 56.57 and 56.71 presented FPS. Neither
chain was identified as the viewport. These values are diagnostic and
cannot establish rendered FPS for a profile.

The lab completed three measured windows before aborting on a viewport
resize. DXGI local peaks were 796.68 MiB at Baseline, 802.04 MiB at Eco and
999.96 MiB at Balanced. The receipt verifies settings restoration. The raw
PresentMon CSV and lab timing and memory receipts remain in local lab output.

Use `python -m uccb.presented_frames FILE --pid PID --list-chains` to inventory
each surface without assigning viewport identity. In this recording the two
long-lived surfaces overlapped. One logged mostly Hardware Composed:
Independent Flip, and the other logged exclusively Composed: Flip.
Two 239-present surfaces ended before the first measured benchmark interval.
Neither the count nor the presentation mode maps a surface to a viewport.
Future correlation needs an independently verified window or swap-chain
identity, ideally a controlled standalone presentation surface with QPC
timestamps logged on both sides.
