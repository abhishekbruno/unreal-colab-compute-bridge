# Control Center resource smoke check

A localhost HTTP client loaded the three static files, verified foreign Host
and Origin rejection, and received two real SSE messages. The second sample
reported 43.6% host CPU, approximately 12.01 GiB of host RAM in use, and
182 MiB of device-wide NVIDIA memory at 53.44 °C and 4.2 W. Eight ledger events
were visible. Other workstation activity was present.

The Python backend process snapshot reported 4,382,720 bytes working set and
0.015625 seconds cumulative CPU time. This was a short smoke check. Sustained
CPU averages, browser overhead, GPU overhead and the impact on Unreal frame
times remain unmeasured.
