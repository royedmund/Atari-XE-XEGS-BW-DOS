# VGAPLAY 1.0 • experimental dual-screen jukebox


Use the **VGAPLAY-0725** archive from the [GitHub Actions build](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/workflows/vgaplay.yml). Requires the Pico 2 W VGA setup from [VGA723](../VGA723/README.txt), a USB MIDI output and a compatible A/B updater installation. This is a hardware test. Back up the SD card and disk image. Keep your previous firmware recovery files.

1. With power off, put the matching 0.7.25 ATARISIO.UPD in the physical SD UPDATE folder. Use the offline image manager to add VGAPLAY.COM to D2:>MUSIC. Leave JUKEBOX.COM in place. Put a known working MID in the physical SD MIDI folder.
2. Eject the card, boot, run D2:>TOOLS>PICOUPD once and let the update finish. Do not reinstall the same version or downgrade. Check the drives before playback.
3. Run D2:>MUSIC>VGAPLAY. Confirm the same selection on both displays. P or Return plays or opens, Space stops, minus and equals step tracks, F switches folders and tracks, U goes up. R toggles random, L loop, S skip on error and D channel 10. Select profiles with 1 to 5 while stopped.
4. Check the VGA clock and progress, then compare the composite channel bars with a known MIDI track. Test stop, next, automatic advance, Escape back to DOS and TERM80 afterwards. Record any audio dropouts or loss of VGA sync.

The Pico handles SD, MIDI timing, USB and 640×480 VGA scanout. The Atari drives selection and playback commands. During playback it draws 16 independent peak-velocity columns in ANTIC 4 with decay per successful SIO poll. Labels 1 through 9, 0 and A through F correspond to channels 1 through 16. The visualiser measures MIDI events, not audio. The usual composite menu returns when stopped. Keep VGAPLAY running during playback.

The build overlays VGA723 in a disposable checkout. MIDI metadata command M reserves AUX2 250–255 for open (AUX1 86), close, zero-based selection, option bits, status and profile. The Pico reuses the inactive terminal cache for directory names and redraws changed rows. Ordinary directory and time replies supply names and timing. Peak data uses the existing V command. Stock firmware and VGA723 alone cannot drive this UI.

## Simulated VGA output

Example filenames and timing rendered by the firmware drawing code.

![VGA player with SC-55 selected](preview.png)
