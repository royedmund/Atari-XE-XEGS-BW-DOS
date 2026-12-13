/* PICOUPD.XEX: read-only firmware updater client prototype for cc65.
 * No erase, write, reboot or update command is sent by this build.
 */
#include <stdio.h>
#include <string.h>

#define DCB ((volatile unsigned char *)0x0300)
#define MIDI_DEVICE 0x6d
#define UPDATE_CAP 0x04
extern unsigned char sio_call(void);
static unsigned char id[8], fw[16];

static unsigned char query(unsigned char command, unsigned char *buf,
                           unsigned char len)
{
    unsigned int p = (unsigned int)buf;
    memset(buf, 0, len);
    DCB[0] = MIDI_DEVICE; DCB[1] = 1;
    DCB[2] = command; DCB[3] = 0x40;
    DCB[4] = (unsigned char)p; DCB[5] = (unsigned char)(p >> 8);
    DCB[6] = 2; DCB[7] = 0;
    DCB[8] = len; DCB[9] = 0;
    DCB[10] = 0; DCB[11] = 0;
    return sio_call();
}

int main(void)
{
    unsigned char s;
    static const char * const state[] = {
        "No update file", "Validating", "Candidate valid",
        "Candidate rejected", "Busy"
    };
    puts("PICO 2 FIRMWARE UTILITY");
    puts("READ-ONLY PREVIEW");
    s = query(0x49, id, sizeof(id));
    if (s != 1 || memcmp(id, "MIDI", 4) != 0) {
        printf("Identification failed: $%02X\n", (unsigned int)s);
        goto done;
    }
    printf("Installed: %u.%u\n", (unsigned int)id[4],
           (unsigned int)id[5]);
    if (!(id[6] & UPDATE_CAP)) {
        puts("Firmware update not supported.");
        puts("No flash changes made.");
        goto done;
    }
    s = query(0x46, fw, sizeof(fw));
    if (s != 1 || memcmp(fw, "FWUP", 4) != 0 || fw[4] != 1) {
        printf("Preflight unavailable: $%02X\n", (unsigned int)s);
        goto done;
    }
    printf("Installed: %u.%u.%u\n", (unsigned int)fw[8],
           (unsigned int)fw[9], (unsigned int)fw[10]);
    if (fw[5] == 2) {
        printf("Candidate: %u.%u.%u\n", (unsigned int)fw[11],
               (unsigned int)fw[12], (unsigned int)fw[13]);
    }
    if (fw[5] < sizeof(state)/sizeof(state[0])) puts(state[fw[5]]);
    else puts("Unknown preflight state");
    printf("Error: %u\n", (unsigned int)fw[6]);
done:
    puts("Read-only: no flash programming.");
    puts("Press RETURN to exit.");
    (void)getchar();
    return 0;
}
