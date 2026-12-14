#include <assert.h>
#include "pc_sync_state.h"
int main(void){
    pc_sync_state s={0};
    assert(!pcs_request(&s,true,0)&&!pcs_locked(&s));
    assert(!pcs_arm(&s,false,1));
    assert(pcs_arm(&s,true,1)&&pcs_locked(&s));
    assert(!pcs_request(&s,false,2));
    assert(!pcs_request(&s,true,11000000));
    assert(pcs_locked(&s)); /* stale resident cannot silently unlock */
    pcs_poll(&s,12000000,true);
    assert(pcs_request(&s,true,12000001));
    assert(!pcs_cancel(&s,true)&&!pcs_release(&s));
    pcs_poll(&s,12000002,false);assert(s.state==PCS_REQUESTED);
    pcs_poll(&s,12000003,true);assert(s.state==PCS_APPLYING);
    pcs_complete(&s,true);assert(s.state==PCS_DONE&&pcs_locked(&s));
    assert(pcs_release(&s)&&!pcs_locked(&s));assert(pcs_release(&s));
    assert(pcs_arm(&s,true,13000000));assert(pcs_cancel(&s,true));
    assert(!pcs_locked(&s));assert(pcs_arm(&s,true,14000000));
    assert(pcs_request(&s,true,14000001));pcs_poll(&s,14000002,true);
    pcs_complete(&s,false);assert(s.state==PCS_ERROR&&pcs_locked(&s));
    assert(!pcs_release(&s)&&!pcs_cancel(&s,true)&&!pcs_arm(&s,true,15000000));
    return 0;
}
