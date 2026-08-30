#pragma once

// This is the only file that an ordinary user should edit.

// The default development-board backend and the compact-PCB backend use the
// same outputs (GPIO20/21/22), local buttons (GPIO0/1/2), and service button
// (BOOT/GPIO9). They differ only in the GPIO8 status LED implementation.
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
#ifndef ZD_DEBUG_STARTUP_PURPLE
#define ZD_DEBUG_STARTUP_PURPLE 1
#endif

// Lights return to their last saved state after a normal power cycle.
#define ZD_RESTORE_LIGHTS ZD_RESTORE_LAST
