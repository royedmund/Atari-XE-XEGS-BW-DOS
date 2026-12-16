# PICO MIDI Studio — stock Atari graphical workstation architecture

Design notes, 16 December 2026. Applies to the GAIA Studio experimental branch, starting after GAIAEDIT 0.1 / firmware 0.6.3. This is a proposed architecture, not a benchmark or a delivered GUI implementation.

## Objective

Build an original native Atari XL/XE/XEGS musical workspace, not a desktop OS replacement. Preserve stock 64 KiB compatibility, BW-DOS, normal boot and the validated SIO peripheral services. Prioritise direct keyboard controls, readable text, immediate visible feedback, compact tiled pages and optional joystick/mouse navigation. A mouse or RAM/cartridge upgrade must not be required.

## References and lessons

- [Jonathan Halliday, Atari 8-bit Graphical OS](https://atari8.co.uk/gui/): flat window records, clipped invalidation of changed rectangles, fast typography, and application-independent pointer. The author reports substantial rendering improvement from abandoning window masks for dirty rectangles. His intended expanded baseline is 128 KiB, flash cartridge and mouse; do not make that a requirement here. His [software terms](https://atari8.co.uk/about/) restrict redistribution/modification; link and credit, independently implement techniques, do not incorporate code/assets without permission.
- [Atarimania historical Atari GUI FAQ](https://www.atarimania.com/machines/atari-400-800-xl-xe/faq/88): Diamond GOS, Boss-X and historical approaches. Study menus, launchers, file browsers and clear control hierarchy, not a pixel-identical desktop.
- [AtariAge New GUI for the Atari 8-bit](https://forums.atariage.com/topic/154520-new-gui-for-the-atari-8-bit/): early bitmap pointer experiments and implementation discussion. Halliday's final project page describes a simulated hires sprite pointer; don't assume standard PMG alone is a full 320-pixel-resolution cursor.
- [Atari System Reference Manual, display lists](https://atarionline.pl/biblioteka/materialy_ksiazkowe/Atari%20System%20Reference%20Manual.pdf): ANTIC display lists, memory boundaries.
- [Altirra Hardware Reference Manual](https://www.atari800xl.eu/docs/reference/altirra-hardware-reference-manual.pdf): ANTIC high-resolution modes, GTIA, PMG and DMA. [De Re Atari](https://www.atarimania.com/8bit/files/De-Re-Atari.pdf): practical display-list and DLI programming.

## Responsibility split

Atari: application navigation, screen/display-list management, physical input, focus, local widgets, clipping and dirty rendering, graphical previews from compact semantic data, status indicators, interactive edits and BW-DOS integration. Keep visual response independent of MIDI round trips; the displayed committed value and graphs must remain authoritative, pending edits visibly distinct. The current blocking OS SIO polling is a baseline, not a non-blocking renderer.

Pico 2: USB/DIN-facing MIDI communication through existing adapter, SysEx parsing/checksums, model profile and allowed parameter IDs, validated cache, request/reply state, edit validation/confirmation/undo, future timestamped sequencing and automation, recording buffers, SD/library indexing, SMF parsing/playback, compact status and event summaries. The Pico owns musical timing; the Atari owns its own graphics. Do not stream 320x192 frames over SIO. At an illustrative 19200-bit/s 8N1 line rate, even a raw 7680-byte screen consumes at least 4 s before SIO framing/turnaround. Actual throughput to be measured.

Retain current GSH! v1 compatibility. New operations should negotiate capabilities, use explicit sequence/generation numbers, bounds checks, ACK/poll/error states, compact parameter deltas and bounded queues. No blind retries for uncertain writes. On connection loss/patch change/snapshot mismatch invalidate affected cached graphics, pending action and edit history with an explicit status. Existing full-dump readback is the verified baseline; do not silently weaken it for performance. Current firmware exclusively owns USB on core 1 and blocks competing operations via busy gates. Concurrency between sequencing, disk, SysEx and screen polling is a future scheduler milestone, not a current guarantee. Preserve update recovery and drive write protection.

## Display strategy

- Keep normal-width ANTIC mode F where curves, waveforms, piano roll and automation require crisp 320-pixel detail. Normal high-resolution playfield hue is shared between two luminance levels, not arbitrary per-pixel colours. Mode E is an optional 160-pixel four-colour bitmap for activity meters/visualisers, and 40-column mode 2 text is excellent for labels. Mixed-mode display lists organise these into horizontal bands.
- The existing hardware-proven viewer uses 12 text rows of 40 characters plus a 320x96 bitmap (96 text scanlines + 96 bitmap scanlines); the full normal logical surface is 320x192. Keep it until measured changes prove better.
- Add a limited number of DLI colour bands for header, graph and status areas. DLIs change registers along scanlines, not independent colours in side-by-side mode F panels. Keep handlers very short, preserve registers, restore vectors/colour shadows, avoid MIDI/SIO work in interrupt context; qualify SIO reliability under DLI and disable custom DLIs during transfers if needed.
- PMG is an optional hardware-overlaid selection marker/cursor. Reserve aligned 1 KiB for double-line or 2 KiB single-line PMG; normal PMG horizontal movement is in colour clocks (two hires pixels), so a true hires pointer requires additional techniques. Vertical movement needs sprite data changes and DMA steals some CPU cycles. Reuse a player for focus/cursor to avoid modifying bitmap under it; preserve GTIA priority and restore OS state.
- Stay with 40-column system/custom readable fonts for primary UI and labels. Consider 4x8 bitmap text (theoretical 80 columns) only for dense numeric columns after testing readability on real PAL/NTSC/composite displays. Avoid small text for essential controls.
- ANTIC screen memory rolls at 4 KiB boundaries; insert LMS and never let a scanline wrap incorrectly. Keep display lists within 1 KiB or jump explicitly. Never put live bitmap/template in BASIC ROM address space or overwrite DOS via unverified RAMTOP/MEMLO. Reserve arrays/code explicitly, verify load segments and OS screen restoration.

## Memory budget (planning figures, not claimed free RAM)

| Region | Bytes |
|---|---:|
| Current live graph bitmap, 320 × 96 / 8 | 3840 |
| Current text surface, 40 × 12 | 480 |
| Current graph background template | 3840 |
| Suggested custom character set (optional) | 1024 |
| Suggested single-line PMG allocation (optional) | 2048 |
| Subtotal | 11232 |
| Alternative full 320 × 192 bitmap alone | 7680 |

The current XEX reserves a larger 1024-byte screen segment than its visible 480 bytes; actual allocation must account for that, code, DCB/status buffers, display list, alignment padding, OS/DOS working space, stacks, tables, application state and overlays. Never interpret 64 KiB installed as 64 KiB freely available. An additional full framebuffer is not the default strategy.

## Native widget renderer

Flat table of widget IDs, bounds, enabled state, focus index, dirty bits, draw routine and value source. No arbitrary overlapping desktop frames. A page is a set of non-overlapping widgets; a modal panel temporarily covers a predefined region and marks it dirty when dismissed. Raster primitives use table-driven scanline address, clipped lines, fills, blits, text/value updates and cached icons. Avoid floats and per-pixel division; use lookup tables, fixed-point/integer scaling and existing line routines. Keep a bounded invalidation list, merge adjacent updates when cheaper, fall back to a panel redraw if list full.

Immediate next optimisation: GAIAEDIT currently redraws both complete graphs by restoring all 3840 template bytes. On an ADSR change, restore only the changed 160×96 panel (20×96=1920 bytes) or the union of previous/new trace bounding boxes aligned to byte boundaries; redraw the affected trace. A cutoff/level numeric-only change should not clear the graph. A tone change updates both panels; an unchanged value should not invalidate graphics. Keep static grid intact, avoid XOR overlap artefacts, test bitmap equality against full-render reference. For large displays prefer row/strip updates to whole-screen clears. Consider a small offscreen scratch panel only if profiling shows visible tearing.

## Application pages

1. Studio shell: patch name, active profile, transport/control status and four primary pages. Keyboard first, visible focus, direct hotkeys, optional joystick/mouse. Avoid repeated commands from uncontrolled key repeat; adjustable fine/coarse steps and optional repeat after verified response.
2. GAIA tone editor: tone tabs, oscillator waveform/variation, filter and amp sections, dual ADSR plots, pending/verified state, undo and restore. Extend parameters only after checking Roland's map and validating hardware writes.
3. Patch library: indexed SD file list and name/category search, preview, explicit backup and versioned save, compare, audition in temporary area; persistent writes remain separately gated.
4. Sequencer: patterns, piano roll later, parameter automation, track activity, transport. Pico timestamp/event queue; Atari requests visible bars only and renders incremental strip updates.
5. MIDI monitor/mixer: event summaries, per-channel activity bars, configurable profiles for GM and SC-55 later. Never conflate the GAIA device-specific model and its separate GM/PCM capabilities.

## Performance and validation gates

Phase A — optimise the real-hardware-proven editor before adding an operating environment: separate widget updates from transport, graph dirty-panel/rectangle redraw, keyboard focus, original text and colour styling. Compare full and partial renderer pixel output under all tone selections, extreme ADSR values, clipping and error resets. Count bytes touched and measure elapsed frames; initial acceptance is no graph writes on numeric-only edits and at most 1920 template bytes restored on a single envelope edit. Do not state a measured frame rate until real profiling.

Phase B — add DLI bands and optional PMG pointer with timed PAL/NTSC tests. Measure response from accepted key to visible pending indicator, verified value latency separately, display corruption, SIO errors, cursor movement and ESC restoration. Render in bounded slices; no heavy ISR. Preserve default BW-DOS keyboard/graphics on exit. Test stock 64 KiB, BASIC enabled/disabled, Altirra plus real XEGS.

Phase C — shell plus SD librarian using versioned data and recovery. Phase D — Pico MIDI scheduling/event queue, timer drift and jitter tests under simultaneous UI activity, explicit error reporting, then wider instrument profiles. Initial aspirational targets: focus feedback within 1–2 video frames under no blocking SIO, panel-only updates, no dropped events in stress tests and measured low jitter; these are design targets, not promises.

No existing firmware or Atari emulator artifacts are changed by these notes.
