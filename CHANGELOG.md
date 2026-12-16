# Changelog

| Version | What and why |
|---|---|
| 2026.12.15.1 | Generated from labt's translator template (labt 2026.12.15.5): runs on the simulated instrument with the placeholder kinds `wait` and `move`. |
| 2026.12.15.2 | The control surface found (planning.md section 1, `docs/flex_remote_control.md`): FLEX Remote Control over RS-232 (one-byte commands, `K`/`N`/`L`/`E`/`D` answers, local control first), results from FLEX's Auto-Export files; the analyzer an S3000-family bench with the SDC (likely S3500); the study kinds proposed (section 2). No code change. |
| 2026.12.16.1 | [FLEX link pilot](docs/serialloom.md) for Windows x64. The standalone installer includes SerialLoom setup and a guided test of the virtual port pair and FLEX acknowledgement with Secure Boot enabled. Both installers use the psat package version. |
| 2026.12.16.2 | Added the Sync [commissioning plan](TESTING.md), [command inventory](docs/commands.json), read-only display probe and historical CSV studies `last_result` and `result`. The simulator replays a coffee export. Physical workflows remain disabled. |
| 2026.12.16.3 | Corrected binary display selectors, captured 701–708 and compared their values to coffee record 27. Added offline comparison and the read-only `list_sops` snapshot study. |
| 2026.12.16.4 | Added separate `current_sop` and `display_result` reads, packaged desktop and serial readers, and an offline parser for channel-only archives. Verified the live SOP reader and 27 saved names. A second live result comparison remains open. |
| 2026.12.16.5 | labt 2026.12.16.3 (pin, `copier update`): every `instrument` and `study_status` answer carries labt's `reporting` note; `psat connect` gives `psat-mcp` from the installed setup; the template's instructions as `_INSTRUCTIONS` with psat's own paragraph unchanged (no psat reporting rules yet, `studies.REPORTING_RULES` empty); `pyproject.toml`'s own libraries (pySerial) below labt's fixed line. |
| 2026.12.16.6 | An unknown kind's refusal names the kinds available again (`kind 'jump' is not one of ...`, which the release's installer check looks for: 2026.12.16.5's installer job failed on 158488a's wording), still without the simulator's `wait` and `move` on the instrument; `tests/test_refusal.py`. |
