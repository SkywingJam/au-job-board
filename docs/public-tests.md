# Public offline tests

This page describes the curated, offline test entry for the project. It is for
contributors and CI, not for a normal installation. A normal source install
still only needs the two short offline checks in
[install.md](install.md).

## The entry

`tools/run_public_tests.py` runs an explicit, fixed list of synthetic,
offline tests. There is no test discovery or globbing: the inventory is a
literal list, so a maintainer-only test that needs a private corpus can never
be collected by accident. The entry currently has 60 checks: 50 Python tests
plus ten Node behavior tests.

Run it from the project root with the project interpreter:

```bash
.venv/bin/python tools/run_public_tests.py
.venv/bin/python tools/run_public_tests.py --list
```

The optional MCP adapter has two opt-in integration entries:
`python tools/run_public_tests.py --with-mcp` (62 entries on macOS).
It requires `requirements-mcp.txt` in addition to the runtime dependencies;
missing SDK dependencies fail the opt-in run. The default local command keeps
60 entries. Release CI installs the optional SDK and runs the platform-applicable inventory.
See [MCP](mcp.md).

Entries run concurrently: `--jobs N` sets the worker count (default
`min(4, CPU count)`; `--jobs 1` runs them one after another in inventory order
with live output). Each entry's output is buffered and printed as one block
when it finishes, followed by a results list in inventory order and a summary.
A few entries are never run beside another one; they run alone, after the
parallel group (`--list` marks them):

| Entry | Why it runs alone |
|---|---|
| `tools/test_mcp_http.py` | Reserves a panel port and relies on "panel port + 1" staying free between its probe and the real bind. |
| `tools/test_demo.py` | Compares a snapshot of every file in the checkout before and after the demo run. |

Each entry still has its own pass/fail result; the runner exits non-zero if
any applicable entry fails. Interrupting the runner (Ctrl-C or SIGTERM) stops
every running test process and its children. If a required test file or the
Node runtime is missing it reports a failure instead of silently skipping it.
The macOS LaunchAgent test is shown as "not applicable" on a non-macOS system.
Tests must keep to their own temporary directories and ephemeral ports so they
stay safe to run concurrently; an entry that cannot should be added to the
serial group in the runner.

## Requirements

- **Python 3.12** with the runtime dependencies:
  `python -m pip install -r requirements.txt`.
- **Node.js 24.21.0** for the ten panel behavior tests. Node is only
  needed to run the full public suite. It is **not** part of the product
  installation, the panel does not depend on it at runtime, and a normal
  install does not need it.

The tests themselves are offline. Installing dependencies may use the network;
nothing in the suite fetches listings.

## What the tests cover

| Test | Covers | Platform |
|---|---|---|
| `tools/test_map_pages.py` | Registered page permission and origin checks, core query/group/order parity, summary privacy and snapshot/reference bounds | all |
| `tools/test_map_reference.py` | Offline ABS postcode package hashes, leading zeros, parts, holes and interior points | all |
| `tools/test_map_bridge.mjs` | Source/channel/operation validation, capacity, stale responses, membership and core detail delegation | all |
| `tools/test_plugin_panel.py` | Plugin settings navigation, isolated debug records, roundtrip toggles, config conflicts/lock, Host/Origin validation, safe output, corrupt data and demo boundaries | all |
| `tools/test_plugin_consent_backend.py` | Consent gate, fingerprint changes and trusted worker boundaries | all |
| `tools/test_plugin_host.py` | Plugin process failures, bounded results and analysis generations | all |
| `tools/test_windows_runtime.py` | Listener ownership and bind without reverse DNS, lock handoff, supervisor success/busy/start failure, process-tree timeout, interruption and retry; run-state replace/read under a concurrent reader (Windows sharing retry, POSIX unchanged); `platform` skips WMI on CPython < 3.13.4 (gh-130727); native forced-parent-exit and platform lookup checks | all; native case on Windows |
| `tools/test_file_security.py` | POSIX modes, Windows ACL dispatch/failures and native private/public token checks | all; native ACL case on Windows |
| `tools/test_platform_install.py` | Melbourne DST, Git autocrlf byte stability, Chinese/space paths | all |
| `tools/test_agent_api.py` | Authenticated read-only HTTP, frozen pagination/detail, scope and external client failures | all |
| `tools/test_agent_snapshot_lifecycle.py` | Existing reads during builds, pending-slot and byte budgets, disconnected readers and response failures, build deadlines, deferred frozen excerpts, half-closed HTTP readers, safe error classification | all |
| `tools/test_job_history.py` | Copy-job and API/MCP posting history: bounded related postings with locations, unknown vs zero, latest successful batch reference, frozen snapshots, no verdict wording | all |
| `tools/test_plugin_settings_race.mjs` | A delayed initial plugin read cannot overwrite a switch saved on the page | all |
| `tools/test_batch_labels.py` | Opt-in batch label write: gate and config, one-transaction group-aware action/priority assignment, explicit clears, no-op repeats, whole-batch rejection, rollback/retry, concurrent partial edits, schema/missing DB, HTTP boundaries and the client transport; malformed HTTP and invalid responses after a committed write retain safe unknown-result guidance without retry (the MCP tool is in the opt-in MCP entries) | all |
| `tools/test_batches.py` | Exact fetch membership, source transactions and schema 3 recovery | all |
| `tools/test_seek_source.py` | SEEK jobSearchV7 request, field mapping, paging and source failure marking | all |
| `tools/test_location_http.py` | Group-level writes, location query guidance and same-origin protection | all |
| `tools/test_locations.py` | Offline Australian geography, ambiguity, three-tier matching and the ABS metropolitan-area reference | all |
| `tools/test_location_search.py` | Representative selection, CBD / metropolitan / fallback block ordering and pagination | all |
| `tools/test_panel_location_views.py` | One location box, dividers and simplified group detail | all |
| `tools/test_ineligible_last.py` | Ineligible-last zones over effective qualification (machine rule categories, human overrides, unknown): panel/API/MCP parameter, whole-result paging, location blocks, frozen snapshots, control placement | all |
| `tools/test_panel_locations.mjs` | Group save identity, location search drafts and navigation guards | all |
| `tools/test_panel_shortcuts.mjs` | Keyboard profiles, cookie persistence, native text selection and input/overlay guards | all |
| `tools/test_panel_copy.mjs` | Complete JD copy, clipboard fallbacks, safe text and restored focus/selection | all |
| `tools/test_label_migration.py` | Atomic legacy upgrade, independent priority, correction provenance, concurrent partial edits and frozen action state | all |
| `tools/test_patch_boundaries.py` | Concurrent partial labels, explicit group clears and legacy events, config candidate limit, unknown-employer grouping, detail retries and score/CSV values | all |
| `tools/test_pipeline_boundaries.py` | Real interrupted writes, timeout finalization and competing standalone analysis | all |
| `tools/test_render_security.py` | Markdown URL attribute injection and ordinary rendering controls | all |
| `tools/test_skill_edit_concurrency.py` | Seed restoration, atomic file publication and competing overlay editors across processes | all |
| `tools/test_salary.py` | Decimal percentages/money, shared range units and numeric controls | all |
| `tools/test_config_edit.py` | YAML roundtrip/CLI semantics, allowlist, conflicts, shared lock, applied and legacy-file snapshots | all |
| `tools/test_run_state.py` | Unified run/fetch facts, generations and orphan-worker recovery | all |
| `tools/test_public_configuration.py` | Public example configuration, source selection, loopback binding, read-only profile command | all |
| `tools/test_citizenship_rules.py` | Citizenship rules against the synthetic fixture | all |
| `tools/test_eeo_rules.py` | Citizenship EEO / welcome guard | all |
| `tools/test_experience_rules.py` | Experience-year scoring signals | all |
| `tools/test_legacy_rule_profiles.py` | The six legacy rule profiles and per-rule switches | all |
| `tools/test_legacy_rule_profile_integration.py` | Profile wiring through analyze, report and panel | all |
| `tools/test_eligibility_profile.py` | Eligibility profile parsing, validation and the read-only command | all |
| `tools/test_labels_notes.py` | Manual labels and notes | all |
| `tools/test_panel_logic.py` | Panel core logic | all |
| `tools/test_panel_i18n.py` | Panel English / Chinese text: key parity and matching `{placeholders}` across languages | all |
| `tools/test_panel_stats_http.py` | Read-only header-count endpoint (same counts as the page, same-origin/host checks, no write path) and the rendered hooks for detail navigation, the mobile label sheet, the filter drawer and skill candidates | all |
| `tools/test_panel_multiselect.py` | Panel multi-select bulk marking: same-origin `POST /api/labels/batch` (independent of the token API write gate), source `panel`, absolute assignment, no-op repeats, group sharing, 1–100 items, strict JSON and size limits, whole-batch rejection with no partial write, Host/Origin rejection, database failure rollback and retry, concurrent single/batch writes, and the rendered checkbox circle with its SVG tick, bulk bar with the "Mark as…" menu (disabled until cards are selected) and untouched search row in both languages | all |
| `tools/test_panel_display.py` | Panel display layer: card/detail keep every score, salary and label signal (moved, not removed), `render.tags_for` output for report/CSV/search is unchanged, Display menu option order, update confirmation, settings sections | all |
| `tools/test_panel_update.py` | Frozen fetch settings, background-run state, locks, partial failure, timeout and label preservation | all |
| `tools/test_panel_update_http.py` | Update API, same-origin/host checks, JSON input and disabled demo | all |
| `tools/test_skills_and_search.py` | Skill vocabulary, compatible display names and search matching | all |
| `tools/test_demo.py` | Synthetic demo end to end (isolated, loopback only) | all |
| `tools/test_legacy_cleanup.py` | Legacy single-path end to end | all |
| `tools/test_fixture_boundary.py` | Test-data boundary and export contract | all |
| `tools/test_launchd_examples.py` | macOS LaunchAgent templates and renderer | macOS |
| `tools/test_panel_note_separators.mjs` | Panel note separators, default labels (UI-02, UI-03) and generation-based refresh, draft protection and destination navigation, update confirmation, card progress text and the unknown-outcome status line | all |
| `tools/test_panel_navigation.mjs` | Detail previous/next and profile keys over the frozen list (save/draft gate, pending result version, repeated keys, ignored keys), mobile label sheet, the portrait swipe-back gesture (accepted right swipe, rejected gestures and controls, identity changes, repeated events, save/draft/new-result gates, click suppression), header-count refresh, card multi-select and long press (hidden-until-selecting circles, "Mark as…" menu, phone-layout sticky mode with 0 selected versus wide-layout exit rules, layout switching, focus hand-off, busy/failure/navigation/update-signal gates, late responses), mobile filter drawer apply/discard, per-view memory of the ineligible-last option, unchanged list/detail targets after a qualification correction, and skill candidates writing canonical names | all |

The fixture-boundary test also guards that a private label export is not used
by default; it is part of keeping the public test data synthetic. Its output
contains one `[FAIL]` line from a deliberate negative control (a wrong expected
value used to prove the check can fail). Judge a run by the exit status of each
test and the entry's summary line, not by a single printed line.

Docker has a separate opt-in smoke test: `python tools/test_docker.py`. It
requires an active Docker Engine and may download packages during the build.
Runtime sources are mocked; pipeline containers have no network, while
published API/MCP port checks use a temporary bridge without fetching. See
[docker.md](docker.md) for its checks and actual tested architecture.

## Windows coverage

The same entry runs on native Windows x64 / Python 3.12. On Windows there are
52 default entries or 54 with MCP; only the macOS LaunchAgent entry is
inapplicable. CI also runs it on GitHub-hosted `windows-2022` from the documented `.venv`,
with `PYTHONUTF8=1` and Git for Windows' openssl; that job uses the runner's
administrator account, so ordinary-account acceptance stays a separate native
check, and it is not a required check yet. See [Windows setup](windows.md)
for the supported environments.

Within the tests, the detached POSIX file-descriptor test keeps its POSIX-only
scope; `test_windows_runtime` covers native Windows inherited handles, atomic Job association (including venv launchers), forced
supervisor exit, process-tree timeout and saved-note/retry behavior. Windows
in-process pipeline tests inject controlled interruption instead of SIGALRM;
the real deadline is checked by the supervisor integration. Mode assertions use
ACL validation on Windows. The Windows HTTP MCP entry runs all cases in one
process, so a native crash in a later server lifecycle fails the entry. An earlier
access violation came from CPython's `_wmi` query thread (gh-130727), reached
through `platform.uname()`; `jobs` disables that WMI path on CPython < 3.13.4.
A symlink test may skip if the account lacks symlink
privilege; ordinary regular-file saves remain covered. The runtime supervisor
also runs on macOS with a POSIX process-tree adapter, which tests the control
flow but cannot establish native Windows API behavior. Native ACL and forced
Windows-exit cases are explicitly skipped on macOS.

## What is not in the public entry

| Test | Why it is excluded |
|---|---|
| `tools/test_workspace_frontend.mjs` | Opt-in synthetic browser checks of the Workspace sidebar and compare frames against a mock host. Same Playwright/Chromium requirements; run `node tools/test_workspace_frontend.mjs`. |
| `tools/test_map_frontend.mjs` | Opt-in synthetic browser journeys. Requires a maintainer Playwright installation and Chromium; run `TEST_MODULE_CORS=1 node tools/test_map_frontend.mjs` with `CHROMIUM_PATH` and `PLAYWRIGHT_MODULE` when needed. Basemap networking is blocked. |
| `tools/build_map_reference.py` | Maintainer-only pinned ABS package rebuild, with GIS tooling and a public source ZIP cached outside the checkout. |
| `tools/test_public_snapshot.py` | It tests the maintainer public-snapshot planner, not the installed product. It is internal release tooling, so it does not belong in a user-facing public suite. |
| `tools/regression_corpus.py` | It needs a private job corpus. |
| `tools/build_metro_reference.py` | Maintainer tool that rebuilds the bundled metropolitan-area reference from three large official ABS downloads; it needs the network or a local copy of those files and is not used at runtime. |
| `tools/capture_demo_screenshots.py`, `tools/capture_demo_screenshots.sheets.py`, `tools/capture_demo_video.py`, `tools/prepare_screenshot_mock.py` | Media and presentation tooling, not product tests; it also needs browser or video tools that a CI test job should not install. |

## Continuous integration

`.github/workflows/offline-tests.yml` runs the same entry on
`macos-15` with Python 3.12 and Node 24.21.0. That macOS 15 / Python 3.12
combination is the only environment with evidence so far; Linux, Windows and
other Python versions are not verified and are deliberately not configured.

The workflow runs automatically for a pull request into `main` or `dev` and for every
push to `main` or `dev`, and it can be started by hand (`workflow_dispatch`). It has no
path filter and does not skip drafts, so a documentation-only change still
produces the check. The job is named `macOS 15 / Python 3.12 / Node 24.21.0`;
that is the check name to look for on a pull request. It uses the ordinary
`pull_request` event with read-only repository access and no secrets.
Before the tests it lists the tracked paths and refuses to run if it finds a
known private path (the private configuration, the vocabulary overlay, the
corpus, runtime data or the real deployment plists). It reads file names only,
never file contents.

A manual cloud run on macOS 15 / Python 3.12 / Node 24.21.0 passed 16 of 16 on
2026-10-08; the run and its limits are recorded in
[installation-verification.md](installation-verification.md).

## Boundary

Everything here is synthetic and offline. The tests use temporary directories,
do not open the production database, do not fetch, and stop any loopback server
they start. A pass is evidence about this source tree only. It is not a
guarantee about real job data, live platform access, other operating systems or
other Python versions, and it is not a public-release acceptance.
