#ifndef AXIOM_FILES_H
#define AXIOM_FILES_H
#include "axiom_seq.h"
/* Core 0 only, with USB core holding the exclusive take gate. */
enum { AXF_OK,AXF_BUSY,AXF_DIR,AXF_NAME,AXF_IO,AXF_FORMAT,AXF_EMPTY,AXF_RECOVERY };
unsigned axfile_open(axiom_seq *q,const char *path);
unsigned axfile_save(axiom_seq *q,char path[24],bool overwrite);
unsigned axfile_tutor(axiom_seq *q,unsigned op,unsigned index,char path[24]);
#endif
