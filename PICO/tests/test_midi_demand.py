"""Exercise the production USB worker and service handover with mock hardware."""
from pathlib import Path
import subprocess
import tempfile

fw = Path(__file__).resolve().parents[1] / "firmware"
src = (fw / "sio_update_main.c").read_text()
worker = src[src.rindex("#ifdef ATARI_WIFI",0,src.index("static void midi_idle_check")):src.index("\n#endif\n\nint main(void)")]
test = r'''
#include <assert.h>
#include <setjmp.h>
#include <stdint.h>
#define ATARI_WIFI
static uint64_t now;
static uint64_t time_us_64(void){return now;}
static void sleep_ms(unsigned ms){now+=ms*1000;}
#include "midi_demand.h"
enum { USB_WAIT, USB_READY, USB_PLAYING, USB_DONE, USB_ERROR };
enum { RESET_USBCTRL, HCD_SPEED_NONE, HCD_SPEED_FULL };
static unsigned status,starts,resets,steps,scenario;
static jmp_buf finished;
static unsigned usb_status(void){return status;}
static void usb_set(unsigned s){status=s;}
static void hcd_init(void){assert(midi_running());starts++;}
static void reset_block_num(int n){assert(!midi_running() && n==RESET_USBCTRL);resets++;}
static void fw_core1_init(void){}
static void fw_core1_checkpoint(void){
    assert(++steps<100);
    if(atomic_load(&midi_mode)==MIDI_OFF){
        assert(starts==resets && status==USB_WAIT);
        if(starts==2)longjmp(finished,1);
        assert(midi_start());
    }else if(midi_running() && (status==USB_READY || status==USB_ERROR || (scenario==1 && starts))){
        midi_stop_request();
    }
}
static int hcd_port_speed(void){return scenario==1?HCD_SPEED_NONE:HCD_SPEED_FULL;}
static void hcd_bus_reset(void){}
static bool otg_enumerate(void){return scenario!=2;}
static bool otg_sound_ready(void){return true;}
static bool play_scale(void){assert(false);return false;}
'''
test += worker + r'''
int main(void){
    assert(!midi_running());
    assert(midi_command(0x52)&&midi_command(0x6c)&&midi_command(0x50));
    assert(!midi_command(0x71)&&!midi_command(0x68)&&!midi_command(0x47)&&!midi_command(0x49));
    for(scenario=0;scenario<3;scenario++){
        starts=resets=steps=0;
        if(!setjmp(finished))usb_worker();
        assert(starts==2&&resets==2&&midi_wait_stopped());
    }
    assert(midi_start());
    now+=31000000;status=USB_PLAYING;midi_idle_check();assert(midi_running());
    status=USB_DONE;now+=31000000;midi_idle_check();assert(!midi_running());
    assert(!midi_wait_stopped()&&!midi_start());
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "test"
    subprocess.run(["cc","-std=c11","-Wall","-Werror","-I",str(fw),"-x","c","-","-o",str(exe)],input=test,text=True,check=True)
    subprocess.run([exe],check=True,timeout=5)
