#pragma once

// This is the only file that an ordinary user should edit.

// The default development-board backend and the compact-PCB backend use the
// same outputs (GPIO20/21/22), local buttons (GPIO0/1/2), and service button
// (BOOT/GPIO9). They differ only in the GPIO8 status LED implementation.
#ifndef ZD_OUTPUT_BACKEND
#define ZD_OUTPUT_BACKEND ZD_OUTPUT_BACKEND_NANO_ESP32C6
#endif

// Number of LEDs connected to the addressable RGB DATA output.
#ifndef ZD_ADDRESSABLE_RGB_LED_COUNT
#define ZD_ADDRESSABLE_RGB_LED_COUNT 93
#endif

// The tested strip expects bytes in RGB order. Select GRB here for the more
// common WS2812 variants that use GRB wire order.
#ifndef ZD_ADDRESSABLE_RGB_COLOR_ORDER
#define ZD_ADDRESSABLE_RGB_COLOR_ORDER ZD_ADDRESSABLE_COLOR_ORDER_RGB
#endif

// TEMPORARY BENCH DEBUG: after boot, show 20 red, 20 blue, 20 green, and all
// remaining pixels purple without changing the saved application state.
#ifndef ZD_DEBUG_STARTUP_COLOR_BANDS
#define ZD_DEBUG_STARTUP_COLOR_BANDS 1
#endif

// Lights return to their last saved state after a normal power cycle.
#define ZD_RESTORE_LIGHTS ZD_RESTORE_LAST
