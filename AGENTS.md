# Atari XE/XEGS development standard

Treat documentation and compatibility as part of each feature. Read the
[PICO Bus guide](PICO/docs/protocol.md) and [UI conventions](PICO/docs/pico-ui.md)
before extending the platform.

## Atari–Pico communication and process documentation

Document every new or changed exchange in the same change as its implementation.
This includes startup and shutdown, disk SIO, background work, protected
maintenance commands and workflows built from existing calls, even when
no public SDK ID changes. Link the relevant service document from the
[PICO Bus guide](PICO/docs/protocol.md) so each detail has one authoritative home.

For multi-step processes, show who initiates each step, what runs on each
device, the request and reply order, state transitions and how completion
is verified. Where applicable, describe polling, timeouts, safe retries,
cancellation, recovery after a lost reply or reset, and any persistent effects.
Identify which actions require local confirmation and which are available
to native or BASIC clients. Keep protected operations out of the public
dispatcher. If an existing description still applies, reference it.

## Definition of done for new functions

- Check the [operation catalogue](PICO/docs/protocol-calls.md) and shared libraries first.
  Put reusable functionality in the SDK. Keep application-specific presentation
  in the client and follow the JUKEBOX design conventions.
- Register each new public Atari–Pico operation in `PICO/tools/pico_protocol.py`
  and its wire definition in `PICO/tools/pico_bus.py`. Use the shared 6502
  bindings and BASIC bridge. Document any language or hardware limitations.
- Preserve published IDs, packet formats, return values and side effects.
  Give incompatible operations a fresh ID and wire operation. Retain the
  previous interface and its regression tests. Provide capability detection
  and safe handling of unsupported firmware.
- In the same change, update the programming guide and relevant service docs.
  Include purpose, parameters, buffer sizes and offsets, direction, results,
  errors, timing, ownership, cleanup, minimum firmware and build variants.
  Show a working example and update the README when users need new instructions.
- Run `python PICO/tools/pico_protocol.py` and commit the generated catalogue,
  JSON registry and BASIC listings. Keep the SDK and documentation in sync.
- Run `python PICO/tests/test_protocol.py` and `python PICO/tests/test_realtime.py`
  with py65 installed. Extend coverage for new operations, malformed requests,
  busy states, unsupported firmware and legacy clients. Preserve existing
  compatibility fixtures. Check affected standard and VGA builds.
- Record what was tested in emulation and on physical hardware, and flag any
  outstanding checks. Keep planned services clearly separate from available calls.

## Navigation for all new and updated apps

Follow the standard navigation section in PICO/docs/pico-ui.md and use PICO/tools/pico_ui.py. In navigation mode support Up (-), Down (=), Left (+), Right (*). Move former minus and plus actions to < and >, and separate equals and asterisk actions to Shift+= and Shift+*. Preserve text entry.

## Write code that others can reuse

Apply this to every new or changed example, shared routine, application,
firmware module and build tool. Improve nearby explanations as code changes.

- Explain what the routine does, where it runs, what the caller supplies,
  what comes back and what can fail. Give one small example for a reusable
  interface. Prefer meaningful names and explain the reason for a step.
- For Atari BASIC put numbered REM lines in the listing itself. Identify
  entry points, shared variables, units, buffer offsets, DATA blocks,
  error handling and cleanup. Preserve line targets and ATASCII endings.
  Put remarks in the generator when it owns the listing.
- For 6502 assembly and Python that emits opcodes, document register inputs
  and results, stack balance, scratch memory, side effects and OS calls.
  Explain branches, flags and address arithmetic where they affect correctness.
  Give readers a labelled route from BASIC USR to the machine instructions.
- For Pico and host code explain ownership, byte order, timing, bounds and
  retry behaviour where applicable. Link each end of a shared packet to
  its counterpart. Maintain one authoritative protocol description.
- For documentation-only changes regenerate affected outputs. Compare BASIC
  after removing stand-alone REM lines, check DATA and executable bytes,
  and run the affected tests. Report which checks still need hardware.
  Preserve third-party sources and licences.
