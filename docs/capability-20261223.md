# Muse capability check 2026-12-23

Request: 【依頼】Museでできる作業の範囲と上限を教えてください (deadline 2026-12-24 12:00 JST)

## Tested

1. Clone/push: shallow clone of private KOBA1616/DMPJ succeeded in 17.7s (main f389ea7, 85MB). This file is pushed to branch muse/capability-20261223.
2. Python/Rust/pip: Python 3.12.3 ran; pip install into a venv succeeded (six 1.17.0); cargo/rustc 1.100.0 (~/.cargo/bin, PATH addition needed) built and ran a hello program.
3. Resources: nproc 4 (shared), memory total about 7.8GiB with tight free space, disk 150GB with about 143GB free. Previous OOM: single process RSS grew to about 3.85-3.98GB; chunked runs (100 items, 25 for heavy blocks) avoided it. Single commands should stay minute-scale; long work needs splitting/backgrounding.
4. Long runs (30+ min): possible via background execution plus periodic checks and a reply on completion, conditional on checkpointing/log splitting, staying within memory, and weekly usage below 90%; design for restart after interruption.
5. PR review: GitHub PR list and diff reading verified (e.g. PR #925 diff, 965 lines, changed-file list). Review by reply is possible; posting PR comments only when instructed.
6. Concurrency/reply time: requests can run in parallel per request, but CPU/memory/weekly quota are shared, so more concurrency raises delay/OOM risk and no guaranteed concurrency limit exists. Simple investigations: minutes to tens of minutes; test runs/long processing: can take hours. Deadlines help prioritize.

Free weekly usage at check time: 8% (reset Dec 26 07:35 JST).
