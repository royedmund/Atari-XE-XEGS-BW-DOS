# PicoSIO V0.4.8 Atari development utilities

Complete `build-pc-048/ATARI` output from [CI run 49117067008](https://github.com/royedmund/Atari-XE-XEGS-BW-DOS/actions/runs/49117067008), source commit bcd0ba9056d6b267807d7cb89680e90a8ec232c1. These are development candidates; physical PC serial commissioning is pending.

| File | Bytes | Purpose |
|---|---:|---|
| IMPORT2.XEX | 2638 | V0.3 SD-to-BW-DOS import with Y/N overwrite prompt |
| EXPORT2.XEX | 2395 | V0.2 BW-DOS-to-SD export |
| PCSTAT.XEX | 294 | Protocol 2 SIO diagnostic (not a physical RS-232 test) |
| PICOUPD.XEX | 2205 | V0.2 A/B firmware installer |

Back up the entire SD card before copying these four XEX files into FAT32 `/TRANSFER`. Preserve existing Atari applications before replacing them; import to a writable drive. This snapshot is not the entire MIDI application library. Firmware packages remain separate in `/UPDATE`.

### SHA-256

```
a6584bbad5f67770d47f8a4a662bf509b2f5060540fcb40ff123a3194df9778f  IMPORT2.XEX
230efae7d5027223d23d3f60051c2f47b65d0759d7d0dd73e10d05dbdeca4b7e  EXPORT2.XEX
b52ead3cee0dfb382dae04fa2a98b9edb97ea62621d9f8fbef017805c0292c5c  PCSTAT.XEX
d25f7f43865ede82f6b91e7fe79e8724950220cc88d3014090aa1183bd6dc467  PICOUPD.XEX
```
