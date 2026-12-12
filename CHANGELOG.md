# Changelog

## 0.8.12 - 2026-12-12

- Make the live spectrum move more smoothly while music plays.
- Use less CPU when the window is hidden while keeping the GNOME panel meter
  and loudness measurements active.
- Retry audio routing when the output device appears late at login.
- Keep frequency and Q labels visible even in a short window.
- Update the Flatpak to PipeWire modules 1.6.12, pipewire-gobject 0.3.11 and
  NumPy 2.5.5.

## 0.8.11 - 2026-11-16

- Adjust left/right balance with the Balance button next to the output
  selector.
- Balance stays active during A/B Compare and remembers your setting across
  presets and outputs. Mono outputs stay centered.

## 0.8.10 - 2026-10-29

- Remember the A/B Compare setting across restarts, including at login.
- Update the Flatpak runtime to GNOME 51 and the bundled PipeWire modules to
  1.6.10.
- Support GNOME Shell 51 in the Mini EQ Controls extension.

## 0.8.9 - 2026-10-13

- Keep the audio device stable when changing presets or filter types, avoiding
  media-player pauses caused by device removal.
- Avoid processing unused Off bands while keeping all 32 band slots available.
- Stop analyzer animation and spectrum calculations while frozen, and stop
  animation while the window is hidden.
- Use audio-driven analyzer wakeups and coalesced display updates while
  preserving loudness measurement and background Shell meters.

## 0.8.8 - 2026-09-17

- Harden single-instance lock handling against unsafe files and concurrent
  startup races.
- Keep EQ frequency controls consistent across processing sample rates using
  native rate-aware PipeWire biquads.
- Follow the processing clock for response curves and AutoEq requests, keeping
  downloaded AutoEq profiles cached separately for each sample rate.
- Make large preset libraries searchable and scrollable in the GNOME Shell
  extension.
- Improve background permission error messages.
- Update bundled PipeWire filter modules to 1.6.9 and NumPy to 2.4.6.
- Require pipewire-gobject 0.3.10 for runtime graph-clock observation.

## 0.8.7 - 2026-06-12

- Fix saved preset loading when many presets are stored.
- Use a searchable preset picker for larger preset libraries.
- Avoid a GTK accessibility warning from band fader range values.

## 0.8.6 - 2026-06-04

- Fix auto presets at login for outputs where PipeWire restores the selected
  speaker sink before reporting the active port route.

## 0.8.5 - 2026-05-31

- Fixed auto presets sometimes resetting to Neutral when PipeWire route
  metadata changed.

## 0.8.4 - 2026-05-23

- Fix system-wide EQ not being applied automatically at login when PipeWire
  outputs appear after Mini EQ starts.

## 0.8.3 - 2026-05-20

- Recover EQ controls after PipeWire filter-chain resets.
- Strengthen runtime checks for signal processing and recovery paths.
- Update pipewire-gobject to 0.3.9.
- Tune graph and fader drag activation to avoid accidental edits without
  resisting movement.

## 0.8.2 - 2026-05-16

- Fixed routed audio recovery after PipeWire or WirePlumber relinks playback
  streams while system audio routing is enabled.
- Fixed output recovery when speakers, headphones, or displays are recreated
  under the same PipeWire name.

## 0.8.1 - 2026-05-14

- Fix first-run Flatpak window sizing and state restoration.
- Fix GNOME Shell startup notification handling when launching Mini EQ from the
  app icon.

## 0.8.0 - 2026-05-13

- Add direct AutoEq profile search, curve preview, and on-demand headphone
  correction import.
- Show generated AutoEq target, preamp, source, and filter count before
  importing a profile.
- Remember window size across launches and show current release notes in the
  About dialog.
- Clarify modified curves and auto preset state in the GNOME Shell extension.

## 0.7.4 - 2026-05-11

- Run filter-chain readiness callbacks from the GLib main context when PipeWire
  reports the virtual sink asynchronously, avoiding thread-loop sync failures
  during system-wide EQ startup.
- Require pipewire-gobject 0.3.7 and re-apply the active filter controls when
  PipeWire creates or activates links on the Mini EQ processing path, so audio
  resumed after silence starts processing without requiring an A/B toggle.
- Refresh port-aware output preset scope when PipeWire reports route parameter
  serial changes on the active output device.

## 0.7.3 - 2026-05-11

- Require pipewire-gobject 0.3.6 and use its synchronous PipeWire registry,
  metadata, node, and device APIs for startup and routing state.
- Replace Mini EQ's PipeWire startup and routing sleep loops with bounded sync
  or registry-event waits for route params, virtual sink creation, and stream
  routing.
- Avoid a headless startup hang when system-wide EQ fails synchronously before
  the GLib main loop starts.
- Hide the GNOME Shell extension's mini analyzer while monitoring is turned
  off, keeping the panel item available without showing stale meter bars.

## 0.7.2 - 2026-05-10

- Finish GNOME Shell startup notification after Mini EQ's delayed first-window
  setup, avoiding a stuck busy cursor when launching from the app icon.
- Rename the delayed startup setup path in code to make the readiness barrier
  clearer for future maintenance.
- Clarify the unmatched-output fallback action so it refers to the loaded saved
  preset instead of the ambiguous current curve.

## 0.7.1 - 2026-05-09

- Fix port-aware auto presets when the active port changes on the same
  hardware output, such as switching between built-in speakers and headphones.
- Avoid guessing a port when PipeWire exposes ambiguous route data for one
  output, and refresh preset handling from the observed PipeWire change.
- Clarify unmatched-output fallback preset wording and tighten the compact
  utility-pane layout.
- Improve the app icon's small-size readability without changing its
  GNOME/Flathub footprint.

## 0.7.0 - 2026-05-09

- Replace the direct WirePlumber Python integration with pipewire-gobject for
  app-facing PipeWire registry, metadata, routing, and monitor-capture access.
- Use pipewire-gobject device route params so auto preset links follow the
  detected output port when available while preserving output-node links as a
  fallback.
- Bundle pipewire-gobject 0.3.5 in Flatpak and require
  `pipewire-gobject>=0.3.5,<0.4` for PyPI installs.
- Keep system-wide EQ, monitor capture, output changes, and shutdown behavior
  covered by a live nested-GNOME/AT-SPI runtime smoke test.
- Remove the old WirePlumber 0.4 compatibility build path and tighten release
  preflight around the new PipeWire dependency boundary.

## 0.5.1 - 2026-05-07

- Keep routing, EQ, analyzer, and output-preset switches synchronized with
  confirmed state after errors and D-Bus control calls.
- Retarget the running PipeWire filter-chain output when the selected output
  changes, avoiding a full engine restart when WirePlumber can move the stream.
- Pause routed stream monitoring during engine restarts and restore streams
  before routing them through the restarted EQ path.
- Improve headroom meter range, peak formatting, and compact label stability.

## 0.5.0 - 2026-05-06

- Add a Default Preset fallback for outputs that do not have their own linked
  preset.
- Reset to neutral only when changing away from an auto-applied output preset
  and the new output has no linked preset or default fallback.
- Keep manual preset choices and unsaved curve edits when the selected output
  has no linked preset.
- Add a Start Active at Login option so startup routing can automatically apply
  the EQ path.
- Improve analyzer band resolution and preset-state refresh after preamp edits.

## 0.4.0 - 2026-05-05

- Add opt-in background mode so closing the window can keep Mini EQ active.
- Add Start at Login support through the Background portal in Flatpak and XDG
  autostart for native installs.
- Add D-Bus state fields and a Quit method for Shell extension compatibility.
- Keep GNOME event sounds, notifications, and other system streams out of
  system-wide EQ routing.
- Route streams by writing both PipeWire `target.node` and `target.object`
  metadata, avoiding metadata readback as a routing acknowledgement.

## 0.3.2 - 2026-05-04

- Fix Flatpak system-wide routing by requesting PipeWire manager access from the WirePlumber client.
- Restore partially routed streams when initial routing fails and reset the routing switch after failures.
- Avoid restarting output routing during GTK close shutdown.
- Add a local Flatpak runtime smoke test and an experimental manual CI job for routing checks.

## 0.3.1 - 2026-05-04

- Improve adaptive layout spacing across compact, tall, and wide windows.
- Remove unnecessary utility-pane scrolling at the minimum window height.
- Lighten the utility pane presentation so tall windows keep focus on the controls.

## 0.3.0 - 2026-05-03

- Add optional live LUFS loudness metering through libebur128 and the existing JACK monitor stream.
- Bundle libebur128 in the local Flatpak manifest for the live loudness readout.

## 0.2.0 - 2026-05-02

- Add per-output preset links so headphones, speakers, HDMI, and other outputs can automatically use different saved presets.
- Add preset actions to use the current preset for the selected output or clear that output link.
- Protect unsaved curve edits when an output changes instead of replacing them with an automatic preset.
- Show output preset link status in the GNOME Shell extension.
- Keep the SVG icon and package asset cleanup from the post-0.1.8 review work.

## 0.1.8 - 2026-05-02

- Improve Flathub presentation metadata, screenshots, and SVG app icon assets.
- Switch local and packaged app icon installation to scalable SVG plus symbolic SVG.
- Add a second dark-style screenshot while keeping the default light screenshot first.
- Refine graph, analyzer, fader, and utility-pane spacing for the public screenshot.

## 0.1.7 - 2026-04-30

- Add System, Light, and Dark appearance modes.
- Improve light-theme readability for the graph, analyzer, faders, and signal controls.
- Replace the persistent output warning banner with compact Signal state chips.
- Refresh the public screenshot and social preview assets.

## 0.1.6 - 2026-04-30

- Improve compact window sizing so the minimum layout uses available vertical space.
- Add release preflight guidance for deciding when a GNOME Shell extension upload is needed.
- Move owner-specific release runbook details out of public documentation.
- Refresh the public screenshot and social preview assets.

## 0.1.5 - 2026-04-30

- Improve analyzer rendering responsiveness by moving spectrum drawing into a dedicated snapshot widget.
- Improve GNOME Shell extension controls, packaging checks, and demo tooling for review screenshots.
- Clarify Equalizer APO and AutoEq preset import guidance in the README.
- Remove unused legacy code and document repeatable cleanup checks for maintainers.

## 0.1.4 - 2026-04-30

- Add the Mini EQ Controls GNOME Shell extension for panel routing, EQ, preset, and analyzer controls.
- Add the Mini EQ D-Bus control API used by the companion GNOME Shell extension.
- Improve system-wide EQ compare controls and refresh the public screenshot and social preview assets.
- Add release checks and packaging helpers for the GNOME Shell extension bundle.

## 0.1.3 - 2026-04-29

- Redesign the signal inspector with compact headroom, preamp, and monitor controls.
- Replace the large peak warning with inline headroom status and a quick safe-preamp action.
- Add a local symbolic monitor settings icon and refresh public screenshots.
- Require Libadwaita 1.7+ for the updated adaptive layout.

## 0.1.2 - 2026-04-28

- Refine the main workspace layout, graph sizing, and compact adaptive behavior.
- Polish the compact selected-band editor and bottom-sheet workflow.
- Improve band fader rendering, selected-band editor stability, and graph presentation.
- Improve dependency diagnostics and add coverage for app startup, dependency checks, and window behavior.
- Switch the local Flatpak manifest to YAML and add generated Flatpak Python dependencies.
- Add Flathub maintenance notes, the Flathub install badge, and updated install guidance.
- Improve PyPI and GitHub discoverability metadata.
- Refresh the public screenshot and add a generated social preview image.
- Tighten CI scope detection so unchanged jobs can skip their heavy work.

## 0.1.1 - 2026-04-27

- Fix PyPI classifier metadata for package-index publishing.
- Add production PyPI publishing automation using trusted publishing.

## 0.1.0 - 2026-04-26

- Initial standalone Mini EQ source package.
- GTK/Libadwaita system-wide parametric equalizer UI.
- PipeWire filter-chain builtin biquad processing through WirePlumber.
- Output routing, default-output following, preset import/export, and analyzer support.
- Runtime dependency diagnostics through `mini-eq --check-deps`.
