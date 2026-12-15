# psat: planning

What is decided, what is next, and what was found at the instrument (with the date and the request id), newest last.

## 0. Setup (NEW_TRANSLATOR.md steps 1-6)

**2026-12-15, steps 1-4.** The repository held only `.gitignore` (on GitHub too), so steps 1-5 were done this day:
`NEW_TRANSLATOR.md` copied at labt 2026.12.15.5 (its checklist is ticked as steps pass), then
`copier copy --vcs-ref 2026.12.15.5 https://github.com/feranick/lab_translator.git .` with these answers
(`.copier-answers.yml`):

| Answer | Value | Status |
|---|---|---|
| `tool` | `psat` | Nicola's |
| `port` | 8943 (after innot's 8933; not used by any other translator) | confirmed by Nicola, 2026-12-15 |
| `package`, `prefix` | `psa_translator`, `PSAT` | the template's defaults for `psat` would be `psat_translator`; `psa_translator` chosen to match the repository's name |
| `title` | "the PSA" | placeholder, to confirm |
| `instrument_name` | "Microtrac PSA" | placeholder: the analyzer's model as on its label or in FLEX (Sync, S3500 series or Wave DLS: see section 1) |
| `software` | "FLEX" | from Nicola's screenshot of FLEX's About box, 2026-12-15 |
| `version` | 2026.12.15.1 | |

The placeholders change with `copier recopy --data title=... --data instrument_name=... --data software=...` (after
a commit), or by hand where they appear (`grep -rn "Microtrac PSA" .`). The maker is Microtrac (Microtrac MRB, part of Verder Scientific); the repository keeps its name `microtac-psa_translator`.

`.gitignore`: Copier offered the template's; it has the same entries as the repository's, in another order, so the
repository's was kept.

Step 4 ran in a Linux workspace with Python 3.14.6 (the Mac's own run is the same commands): `installer/labt.py
install`, `pip install -e ".[mcp,test]"`, `pytest -q tests`: **50 passed, 1 skipped** (the NSIS test). By hand, with
`PSAT_MODE=sim`: `psat validate examples/studies.json` ok; `psat run` gave request `20261215_163621_192_67a6`,
waiting for the go-ahead ("psat will move the PSA (shift to 1.5 mm)..."); `psat confirm ... yes`; finished,
`settle` waited 1.0 s, `shift` at 1.5 mm. The MCP server over stdio (an MCP client in place of the Claude app):
server `psat`, 8 tools (`study_format`, `validate_studies`, `instrument`, `run_studies`, `study_status`, `confirm`,
`cancel`, `jobs`), `validate_studies` on the examples ok.

**Next, step 5 and step 6's first tag** (one command: commit, tag 2026.12.15.1, push): the `tests` workflow on Linux
and Windows, and the `release` workflow's installer job, which builds `psat-setup-2026.12.15.1.exe`. Then, at the
instrument PC as an Administrator (step 6.2-6.5): run the setup; Start > psat > psat session; `psat connect` for the
Claude app's entry over SSH; with `PSAT_MODE=sim`, the examples from the chat; `operator.chat_answers` in the profile
for development; `psat admin init`, `psat profile show`, `psat profile set reviewed true`.

For labt: add 8943 (psat) to the taken ports in `NEW_TRANSLATOR.md` step 2.

## 1. The control surface

TEMPLATE: the PSA's SDK, its software's scripting, or its user interface (GUIDE.md, section 3): what was probed,
what it can set and read back, what it cannot.

**2026-12-15, the software** (Nicola's screenshots, `docs/vendor/screenshots/2026-12-15_FLEX_*.jpg`):

- **FLEX Application Software 12.2.0**, Microtrac Inc. (Microtrac MRB, part of Verder Scientific); Git-Commit
  9914cdf; built 20 October 2023; its About box lists a MATLAB build (2023-07-18T10:21:01, 64ecf19), so FLEX is
  at least partly a compiled MATLAB application; Windows 10 Pro (64) on the instrument PC.
- FLEX's Application panel: Database (Open Database for Recall, Change Database, Create New Database); Open Analyzer
  (**Sync Analyzer, S3500 Series Analyzer, Wave DLS Analyzer**: FLEX drives all three families); Application (Exit,
  Help, About); Configuration (Hardware Configuration, Configure Data View); Security.
- To find out: which analyzer this PC drives (sets `instrument_name`); whether FLEX offers an API, automation or
  scripting (the folder `other`), or only its user interface; where its database lives and in what format
  (results can be read from it after a run, as dsxt reads its `.dsx` files); what FLEX's Security section enforces
  (accounts in FLEX itself, beside labt's).

The documents on how to reach the software (the folder `other`, with its APIs) are not in the repository
yet. Step 8 starts from them: into `docs/vendor/`, then this section, in GUIDE.md section 3's order (an SDK or API
first, then the software's scripting, its user interface last).

## 2. The study kinds

TEMPLATE: the kinds a person will ask for, their keys and units, which need the go-ahead.

## 3. Phases at the instrument

TEMPLATE: each phase written down before it is run (GUIDE.md, section 7).
