"""Instruction-level checks for shared screen primitives on a stock 6502."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from py65.devices.mpu6502 import MPU
from asm6502 import ASM
import pico_ui as ui


def execute(a, renderer, source=0):
    a.e(0x60)
    code = renderer.finish()
    cpu = MPU()
    cpu.memory[0x3000:0x3000+len(code)] = code
    cpu.memory[0x2000] = source
    cpu.memory[0x1000:0x1003] = [0x20,0,0x30]
    cpu.pc = 0x1000
    cpu.x,cpu.y = 93,37
    for _ in range(5000):
        cpu.step()
        if cpu.pc==0x1003:
            return cpu
    raise AssertionError('UI routine failed to return')


def test_all():
    assert len(ui.title('MIDI MONITOR','0.2'))==40
    assert ui.options('N NEXT  ESC EXIT')==bytes([46|128])+ui.codes(' NEXT  ')+bytes(c|128 for c in ui.codes('ESC'))+ui.codes(' EXIT')
    assert ui.display(0x8000,0x8400)[-3:]==bytes([65,0,132])
    for args in [(0x8f00,0x8400),(0x8000,0x87ff),(0x8000,0x8400,0x9200)]:
        try:ui.display(*args)
        except ValueError:continue
        raise AssertionError(args)
    a=ASM(0x3000)
    r=ui.UI(a,0x8000)
    r.text(0,0,ui.title('TEST','1.0'))
    r.text(1,0,'HELLO WORLD')
    r.text(2,0,'HELLO WORLD')
    assert len(r.pool)==2
    cpu=execute(a,r)
    assert cpu.x==93 and cpu.y==37 and cpu.sp==255
    assert bytes(cpu.memory[0x8000:0x8028])==ui.title('TEST','1.0')
    assert bytes(cpu.memory[0x8050:0x805b])==ui.codes('HELLO WORLD')
    for n in range(40):
        a=ASM(0x3000)
        r=ui.UI(a,0x8000)
        r.progress(0,1,0x2000,39)
        cpu=execute(a,r,n)
        count=n*16//39
        assert bytes(cpu.memory[0x8001:0x8013])==ui.codes('[')+bytes([0x80])*count+ui.codes('.'*(16-count)+']')
        assert cpu.memory[0x8000]==cpu.memory[0x8013]==0
    print('PASS PICO UI: ANTIC boundaries, inverse keys, text pooling, registers, 40 progress states')


if __name__=='__main__':test_all()
