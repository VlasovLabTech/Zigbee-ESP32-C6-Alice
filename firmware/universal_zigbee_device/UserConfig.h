#pragma once

// This is the only file that an ordinary user should edit.

#ifndef ZD_PROFILE
#define ZD_PROFILE ZD_PROFILE_2_ONOFF_2_DIMMABLE_1_ADDRESSABLE_RGB
#endif

// The nanoESP32-C6 V1.0/V1711 GPIO backend drives four 3.3 V logic outputs and
// one WS2812-compatible addressable RGB DATA output. It also enables five
// active-low local buttons and the on-board BOOT button as the service key.
#ifndef ZD_OUTPUT_BACKEND
#define ZD_OUTPUT_BACKEND ZD_OUTPUT_BACKEND_NANO_ESP32C6
#endif

// Every pixel receives the same color for now. Change this value to match the
// number of LEDs connected to the addressable RGB DATA output.
#ifndef ZD_ADDRESSABLE_RGB_LED_COUNT
#define ZD_ADDRESSABLE_RGB_LED_COUNT 20
#endif

// TEMPORARY BENCH DEBUG: after boot, light the external strip purple without
// changing the saved application state. Set to 0 after the strip test.
#define ZD_DEBUG_STARTUP_PURPLE 1

// Lights return to their last saved state after a normal power cycle.
#define ZD_RESTORE_LIGHTS ZD_RESTORE_LAST
