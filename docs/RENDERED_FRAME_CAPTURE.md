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
