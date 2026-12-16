# Changelog

**FLEX link pilot 2026.12.16.1** — Standalone Windows installer and guided SerialLoom pair and FLEX
acknowledgement tests. The [pilot guide](docs/serialloom.md) covers deployment and checks at the PC.
The pilot has its own version and runs alongside psat.

| Version | What and why |
|---|---|
| 2026.12.15.1 | Generated from labt's translator template (labt 2026.12.15.5): runs on the simulated instrument with the placeholder kinds `wait` and `move`. |
| 2026.12.15.2 | The control surface found (planning.md section 1, `docs/flex_remote_control.md`): FLEX Remote Control over RS-232 (one-byte commands, `K`/`N`/`L`/`E`/`D` answers, local control first), results from FLEX's Auto-Export files; the analyzer an S3000-family bench with the SDC (likely S3500); the study kinds proposed (section 2). No code change. |
