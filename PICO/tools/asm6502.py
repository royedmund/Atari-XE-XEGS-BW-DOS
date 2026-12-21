"""Build 6502 code on the PC. The Atari runs only the resulting bytes.

Read A, I, E, L and R in the app builders as aliases for a, i, e, label
and r below. Check the local alias assignment first. A typical loop is

    cpu = ASM(0x4000)
    cpu.i(0xA2, 3)           # LDX #3
    cpu.label('again')       # $4002, no bytes emitted
    cpu.e(0xCA)              # DEX
    cpu.r(0xD0, 'again')     # BNE back three bytes from $4005
    cpu.e(0x60)              # RTS
    code = cpu.finish()      # A2 03 CA D0 FD 60

The caller selects the opcode and addressing mode. This helper resolves
label references after the last byte has been placed.
"""
import struct


class ASM:
    def __init__(self, base):
        self.base = base       # Address where the Atari will load byte zero.
        self.b = bytearray()
        self.labels = {}       # Label name -> absolute Atari address.
        self.fix = []          # (operand offset in b, name, addend, encoding)

    def label(self, s):
        self.labels[s] = self.base + len(self.b)

    def e(self, *v):
        """Append raw bytes, including single-byte instructions and tables."""
        self.b.extend(v)

    def a(self, op, v, add=0):
        """Emit opcode plus a 16-bit address. Use add for a field offset."""
        self.e(op)
        if isinstance(v, str):
            self.fix.append((len(self.b), v, add, 'w'))
            self.e(0, 0)  # Reserve space so later labels stay in place.
        else:
            self.b.extend(struct.pack('<H', v + add))

    def i(self, op, v):
        """Emit a one-byte operand, e.g. i(0xA9, 7) means LDA #7."""
        self.e(op, v & 255)

    def lo(self, op, v, hi=False):
        """Load one half of a label address, e.g. for a buffer pointer."""
        self.e(op)
        self.fix.append((len(self.b), v, 0, 'h' if hi else 'l'))
        self.e(0)

    def r(self, op, v):
        """Reserve a signed displacement for a conditional branch."""
        self.e(op)
        self.fix.append((len(self.b), v, 0, 'r'))
        self.e(0)

    def finish(self):
        """Resolve operands and return a snapshot without a DOS header."""
        for p, n, d, t in self.fix:
            v = self.labels[n] + d
            if t == 'w':
                self.b[p:p+2] = struct.pack('<H', v)  # Low byte first.
            elif t == 'r':
                # The CPU has already read the displacement at offset p.
                # A branch starts counting at the following instruction.
                v -= self.base + p + 1
                assert -128 <= v < 128
                self.b[p] = v & 255  # e.g. -3 is stored as $FD.
            else:
                self.b[p] = (v >> 8 if t == 'h' else v) & 255
        return bytes(self.b)


def seg(a, b):
    """Wrap bytes in an Atari segment. The last load address is inclusive."""
    return struct.pack('<HH', a, a + len(b) - 1) + b
