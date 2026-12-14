#include <assert.h>
#include "pc_terminal_state.h"
int main(void){
    term_session s={0};
    assert(term_parser_allowed(&s));
    assert(!term_open(&s,false,1,0));
    assert(!term_open(&s,true,3,0));
    assert(term_open(&s,true,1,10));
    assert(!term_parser_allowed(&s));
    assert(!term_open(&s,true,2,20));
    assert(term_touch(&s,100));
    term_expire(&s,10000099);
    assert(s.state==TERM_RAW);
    term_expire(&s,10000100);
    assert(s.state==TERM_QUARANTINE);
    assert(!term_touch(&s,10000101));
    assert(!term_parser_allowed(&s));
    assert(!term_open(&s,true,1,10000102));
    assert(term_close(&s));
    s=(term_session){0};
    assert(term_open(&s,true,2,0));
    assert(term_close(&s)&&s.state==TERM_QUARANTINE);
    assert(!term_parser_allowed(&s));
    return 0;
}
