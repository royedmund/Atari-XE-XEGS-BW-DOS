# Pico 2 W for BW-DOS

[Atari ↔ Pico programming guide and BASIC SDK](docs/protocol.md)

[WSL build and verification](docs/build-wsl.md) · [Build and install](../README.md#build-a-clean-pico-2-w-release) · [Wiring](docs/hardware-wiring.md) · [Wi-Fi and Telnet](docs/wifi.md) · [Windows transfers](docs/windows-transfer.md) · [Update firmware](docs/pcsync-update.md)

The Atari uses SIO for disks and coprocessor commands. The Pico handles microSD storage, USB-MIDI and network traffic. Windows connects only over Wi-Fi. Keep the physical card and offline image manager available for recovery.

## VGA8 0.7.42

[VGAGAIA](docs/vgagaia.md) routes playback to the GAIA SH-01, RD-6 and EMT-10 while silencing the SC-55. Use the VGA8 firmware variant and check the channel filter before starting. The [original VGAMULTI setup](experimental/VGA/README.md#vgamulti-with-sc-55) remains available.

## Development

- [PICO UI](docs/pico-ui.md) and [PICO Bus](docs/pico-bus.md) · [RT1 protocol](docs/realtime-bus.md)
- [GAIA workstation](docs/gaia-studio.md)
- [Current VGA music and terminal](experimental/VGA/README.md)
- [MIDI Jukebox](docs/midi-jukebox.md)
- [Storage design](docs/picohd-design.md)
- [Atari import and export](atari/bwtools/transfer/README.md)

The [original project](https://github.com/royedmund/Atari-XE-Midi-Player) is frozen. Keep new development here.
