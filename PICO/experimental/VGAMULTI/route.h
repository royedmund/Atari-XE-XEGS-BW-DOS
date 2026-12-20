#pragma once
#include <stdbool.h>
#include <stdint.h>
/* One shared DIN bus; the bench wiring permanently reserves 01 and 10. */
enum { ROUTE_AUTO, ROUTE_SC55, ROUTE_EMT, ROUTE_MUTE };
enum {ROUTE_NONE=255};
typedef struct {
    uint8_t policy, channel, patch; /* channel is zero based; 255 = unassigned */
} RouteView;
