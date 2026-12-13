# Stage 5 - deliver

Activate `fpoc-deliver`.

1. Update `brief.json`: acceptance statuses, `limitations` (every must-feature not delivered, every
   accepted WARN that matters to the customer, test coverage limits), `out_of_scope`.
2. `S lint` and a last `S build` on the final code (the package carries the build status).
3. `S deliver --version v<N>`. ERROR (scrub term) -> remove it and re-run. WARN (absolute path,
   TODO, confidentiality marking) -> fix unless clearly fine.
4. Report to the FAE in <= 10 lines: package path, what works (acceptance table), limitations,
   waivers, and what to check before sending. Never send it yourself.
