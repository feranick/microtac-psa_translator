# psat: the PSA for LLM-based tools

psat (psa_translator) lets a chat run studies on the PSA (Microtrac PSA): it writes `{name: study}`,
psat checks it against the limits a person set, runs it one request at a time with a person's go-ahead before
anything moves, and reports what it read back. On a shared facility PC it runs on labt (lab_translator): each
account's limits, usage, sessions paired from the user's own computer, the admin page.

TEMPLATE: what the PSA is, what psat does with it today, and what it does not do yet.

## Install (development)

```
python installer/labt.py install
pip install -e ".[mcp,test]"
pytest -q tests                     # on the simulated instrument
```

## Use

| | |
|---|---|
| the instrument PC | `psat-setup-<version>.exe` from the releases (https://github.com/feranick/microtac-psa_translator/releases): `INSTALL.md` |
| a chat on the instrument PC or over SSH | `psat-mcp` (stdio); `psat connect` gives the Claude app's entry for another computer |
| the session window at the PC (the bridge to FLEX, the request, the go-ahead, STOP) | `psat session`; `psat bridge start` (from SSH), `bridge status`, `bridge ping` |
| a probe at the PC (everything readable, as JSON, to paste) | `psat probe` |
| a facility user's chat | `psat session` at the PC, then labt-client pairs (labt's USER_GUIDE) |
| the command line | `psat --help` |
| the simulator | `PSAT_MODE=sim` |

## Documents

For the first Windows serial check, see the [SerialLoom and FLEX pilot](docs/serialloom.md).

`INSTALL.md` (installing on the instrument PC), `GUIDE.md` (how to build psat for the instrument),
`CHANGELOG.md`, `planning.md`.

Generated from labt's translator template (labt 2026.12.15.5); `copier update` brings its later changes.
