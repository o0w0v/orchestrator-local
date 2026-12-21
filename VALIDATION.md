# Validation of the Windows preview

## Attachment dispatch and saved output (0.8.2)

The standard MCP tests cover inbox files and inline CSV, classification shortcuts, a direct graph request, request replay, and the output schema for a single group array. Save tests cover recovery of a reversible report, loss that needs a targeted correction, and preservation of the original candidate and identifiers. The separate host integration tests cover file binding, deferred execution and review. The ordinary desktop connection does not control the chat turn lifecycle.

## Chat attachments and classification (0.8.1)

The Windows source suite passed 76 tests. The installer smoke test used a temporary profile and a fake backend. It checked the 13 MCP tools, the bundled Skill digest, OFF behavior, candidate review and saved results.

Two separate ephemeral Codex chats used the normal installed MCP connection and synthetic file mentions outside the inbox. Luna classified CSV grouping as GROUP_AGGREGATION:BASIC for Gemma and JSON team details as NESTED_TRANSFORM:BASIC for Luna. The conversation accepted both candidates unchanged. Parsed inputs, group sums, retained IDs and saved files matched the original data. The CSV chat tried a different encoding once before using the correct UTF-8 text. The chat tests used the app-server protocol and did not exercise the desktop attachment button. These two examples do not measure savings or general accuracy.

## Luna routing and lightweight review (0.7 series)

The published 0.7.2 Setup EXE and ZIP retain the exact SHA-256 values of the installed, tested build. The repository's download links and initial-use instructions were updated for publication afterward; the bundled README is the build-time snapshot. The GUI's Help button opens the current repository README. No runtime source, Skill or model setting changed for publication.

All 45 source tests passed with fake backends and temporary profiles. They include OFF and per-request opt-out without a Cloud call, routing deduplication and concurrent requests, failed-call preservation without retry, oversized-source fallback without truncation, the identical work contract and schema returned to the conversation, and native usage counter reconciliation. A regression fixture accepts only the exact pre-turn disabled-code-host notice; unknown errors and actual execution items remain rejected. The compiled 0.7.1 installer/application passed the isolated smoke test with ten MCP tools, two fake generations, no real inference, and an OFF routing call that invokes no Cloud model.

On the development PC, the app and Skill were updated while preserving the user's ON and Startup settings, existing job-file hashes, model settings and unrelated MCP configuration. A separate manual acceptance used one real Luna low routing call and one real Gemma generation for a 12-row ID-based join. The conversation checked the original sources, order and explicit three-ID evidence contract, then accepted and saved the candidate unchanged. Result files matched their manifest. An identical routing request returned the saved decision, and a per-request opt-out returned direct processing without starting another routing record.

The first real routing response completed successfully but the initial 0.7.0 parser mistook the CLI's disabled-host startup notice for model tool use. The original response and fallback record were retained. A Host-only parser recovery verified the existing native usage, response and original hashes without regenerating the answer; the correction is included from 0.7.1. The 0.7.2 packaging adds the linked documentation and aligns the older README paragraphs with the new behavior. No extra independent Sol reviewer or paid baseline was used. Real routing usage was captured; this chat's full review/setup Credits and actual invoice totals were not measured.

This proves one installation workflow on this PC, not automatic Skill selection in every host or a general quality/savings guarantee. The already-open chat must reload the MCP/Skill through a connection restart and a new chat. The 500-case synthetic study and its ambiguous evidence-ID case remain unchanged.

## Small code drafts 0.6.0

All 37 source tests passed with fake backends and temporary profiles. New checks cover requested source paths, Windows filename/path collisions, code-job deduplication, review and nested source exports, manifest hashes, preserving earlier revisions, and the installed Skill bridge's shared OFF guard. A GUI shutdown fix cancels pending timers and releases Tcl objects on the UI thread. The actual compiled Setup/application passed the isolated smoke test with Python removed from child PATH, nine MCP tools, both fake data/code generations, installed PowerShell Skill bridge calls, review/save and ON/OFF checks.

The real development PC was updated to 0.6.0, retaining all 19 previous job files, data/model paths, unrelated Codex settings, Startup preference and the user's ON setting. One real calculator job was interrupted by a PC crash before any completed candidate or usage record; that job remains INTERRUPTED. Windows recorded a bugcheck and earlier GPU-driver errors, which do not by themselves establish the cause. After the user's explicit request to continue, one separate recovery attempt used the same request and preserved the earlier record. There was no automatic retry or rerun of a completed generation.

The recovery job completed in 187.546 seconds (including local load), reporting 227 input and 7,213 output tokens. The conversation reviewed the returned single-file HTML/CSS/JavaScript calculator and accepted it without patches or regeneration. Actual browser button interactions passed eight checks: addition, subtraction, multiplication, division, decimals, division-by-zero error, clear, and calculation after clearing the error. The reviewed source was copied to a separate demo folder; the application did not execute code or edit a source repository. Saved file hashes matched the manifest. The first attempt used the installed Skill bridge, and the recovery used the reconnected native MCP tools.

This establishes one small coding workflow on this PC. It does not establish general coding quality or cost savings. Conversation-side Credits, the interrupted attempt's local usage and the direct-Codex comparison cost are unmeasured. No paid baseline or extra Cloud reviewer was called. The historical synthetic data study is not a coding benchmark.

## Power control 0.5.0

The home now centers a large vector power control. ON has a green ring and ON text; OFF has a gray ring and OFF text. The control also supports keyboard activation, a visible focus indicator, disabling during pending operations, and cancelling a pointer press dragged outside the circle. Details remains secondary.

All 33 existing tests passed after adapting the GUI assertions. The actual compiled installer/application smoke test checked green/ON and gray/OFF against the persisted delegation setting, along with the existing admission, generation and saved-result checks using a fake backend. On the real development PC, the final installer updated the application, preserved all 19 existing job files and the previous real result, and the actual EXE reported the OFF control with Details hidden. No real model generation was added for this UI update.

## Guided installer 0.4.1

All 33 source tests passed, including the guided wizard, migration from a registered source installation instead of an accidentally created GUI profile, preserving unrelated configuration/data, owned Startup migration with backup, refusal of customized Skills and active jobs, rollback after a simulated service-start failure, and rejecting an unsafe installer archive. The prior tests remain in the suite.

The actual single-file Setup EXE was exercised with an isolated destination and Start menu folder. Its installed application then passed the compiled GUI/MCP/fake-generation/save/OFF/singleton/shutdown checks with Python removed from child PATH. This uses temporary profiles and no real models.

A separate one-off acceptance was performed on the development PC's real existing installation, outside the automated suite. The Setup EXE installed the application files, and the same guided setup controller migrated the real Codex connection, Skill and login Startup. All 11 pre-existing job files retained their hashes; the original data and model locations were retained. A fresh MCP connection to the installed Runtime EXE made one real Gemma inventory job: allocation 6 with shortage 1 for the first order, allocation 4 for the next, cancelled order excluded, and remaining stock 2. The conversation checked the candidate and accepted the original, saving JSON, CSV and Markdown without regeneration. The local-delegation preference was returned to OFF. No extra Cloud call was used. Actual EXE rendering against the real profile showed the compact OFF home with Details hidden.

After fixing cancellation during wizard discovery, the final 0.4.1 installer was installed on the same PC and its fresh Runtime connection retrieved the identical saved real result without another generation. All 19 existing job files, including that result, retained their hashes during this final update.

This is not a claim that the already-open Codex conversation reloaded its old connection: Codex still needs a restart and a new conversation after migration. The visible installer click path on a different PC, Windows login/reboot and general prose equivalence have not been independently validated. Private settings, paths, logs and acceptance receipts are not published.

## Local delegation switch 0.3.0

The default home is a compact ON/OFF control. Setup and history are optional Details panels. The persisted local-delegation preference starts OFF, including when an older job database first gains the control table. The switch retains Skill registration and does not rewrite Codex skill configuration.

All 24 source tests passed, including a connected MCP session switching OFF without reconnecting, rejection of new jobs, holding queued work, allowing running work to finish and saved candidates to be finalized, persistent state across Store instances, the compact GUI button, and refusal to enable through a legacy runner. The Skill's instruction changes give conversation requests not to use it priority; this instruction-level behavior is not a separate model evaluation.

The actual Windows bundle smoke test additionally verifies initial OFF, hot OFF with the same MCP connection, no new fake model call while OFF, the hidden Details panel, and saving an existing candidate while OFF. Fake responses and temporary settings are used throughout. Real user settings and model weights are not changed.

## Desktop edition 0.2.0

The desktop edition adds setup/status/history controls and a Python-bundled Windows x64 ZIP. The application still uses the same service, Store, worker and conversation-side review. It does not add a model call or adopt a candidate from the GUI.

The source suite contains 19 tests, including temporary registration/removal, preserving conflicting Startup shortcuts, input import without overwrite, service singleton start/stop, candidate versus completed-result access, frozen command paths and Tk widget rendering.

`packaging/smoke_windows.py` exercises the actual EXEs with Python removed from child PATH: temporary connection and Startup registration, singleton service startup without generation, official MCP stdio client with eight tools, one fake backend generation, GUI status before/after review, acceptance and saved artifacts, and clean service shutdown. All paths point into a temporary profile; no real model or paid Cloud is used. The suite does not prove behavior on a different PC or through an OS login/reboot.

Build instructions and the GUI workflow are in [docs/GUI_JA.md](docs/GUI_JA.md). The unsigned distribution includes dependency notices, Python's license, and file/archive SHA-256 checksums. The earlier manual real-model acceptance below applies to the underlying worker and is not a new GUI inference test.

Validated on Windows with Python 3.11, MCP Python SDK 1.30.0, an existing Ollama installation, and Gemma4 26B. Other-PC acceptance testing has not been performed.

## Automated checks

Run from this directory after installing `requirements.lock`:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -v
```

Tests use the official MCP stdio client and a fake HTTP model backend. They cover request deduplication, reconnects, candidate acceptance, strict patches and result revisions, input paths and limits, CSV escaping, cancellation, failed/incomplete output, cold startup readiness, service interruption without automatic regeneration, and preservation of unrelated settings during registration/removal. No real inference or paid Cloud call is part of the automated suite.

The publication snapshot passed all 13 tests, including clean setup and removal from a source path containing spaces, using only temporary configuration, Skill and data directories.

## Manual acceptance already performed

- One real Gemma inference produced the expected allocation data: available stock 12; order 7 with lot 2 received 6 and backorder 1; the next order received 4; a cancelled order was excluded; remaining stock was 2.
- The conversation corrected only the unit in the report (`1件` to `1個`) and saved JSON, CSV and Markdown. No regeneration or extra Cloud reviewer was used. All saved file hashes matched their manifest.
- An actual Windows Startup shortcut launched the service. Launching it a second time retained the same service; neither launch created a job. An OS logout/reboot test was not performed.
- Existing user configuration was preserved. The same official stdio interface was exercised; the client app still needs to reload the registered MCP and Skill before first use. This does not claim end-to-end acceptance on every ChatGPT surface.

Two development failures were retained locally: an early stdio-owned child was interrupted, and cold-start readiness timed out before generation. They are not hidden retries of the successful inference. Local paths and private acceptance records are excluded from the source release.

This is functional validation of the application, not an independent audit of the prose or a general quality/cost guarantee. The separate 100-case synthetic study is linked from the repository README; it is not rerun during installation or tests.
