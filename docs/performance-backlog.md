# Open question: how lean is Debian Gentle in real use?

Deferred by request. No benchmarks or numerical release thresholds are part of the current [build-first plan](../odd/tasks/debian-gentle-build-first.md). The priority is a usable GPUI session without unrelated software.

When the functional image is stable, record the artifact digest, hardware or VM configuration, graphics backend and test conditions. Separate cold and warm runs.

- Live: time from boot to an interactive GPUI terminal, idle memory after startup, ISO and installed filesystem sizes.
- Docker: time from launch to a usable Wayland window, container memory and image size. Report host compositor costs separately.
- Both: identify background services and large dependencies. Change one variable at a time and repeat functional checks before retaining an optimization.

Set targets only after collecting a baseline. Do not trade away graphics support, recovery, integrity or user control for a smaller number.
