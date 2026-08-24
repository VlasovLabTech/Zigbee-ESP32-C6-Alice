#pragma once

// This is the only file that an ordinary user should edit.

#ifndef ZD_PROFILE
#define ZD_PROFILE ZD_PROFILE_2_ONOFF_2_DIMMABLE_1_ADDRESSABLE_RGB
#endif

// The diagnostic backend touches no external load. It logs every change and
// mirrors the last command on the nanoESP32-C6 on-board RGB LED.
#define ZD_OUTPUT_BACKEND ZD_OUTPUT_BACKEND_DIAGNOSTIC

// Physical GPIO assignments are intentionally deferred until the exact board
// pinout is verified. The default profile reserves one low-voltage dry-contact
// input per endpoint plus one separate service/commissioning button.

// Lights return to their last saved state after a normal power cycle.
#define ZD_RESTORE_LIGHTS ZD_RESTORE_LAST
