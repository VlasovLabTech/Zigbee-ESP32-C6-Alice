#pragma once

// This is the only file that an ordinary user should edit.

#ifndef ZD_PROFILE
#define ZD_PROFILE ZD_PROFILE_2_ONOFF_1_DIMMABLE_1_RGB
#endif

// The diagnostic backend touches no external load. It logs every change and
// mirrors the last command on the nanoESP32-C6 on-board RGB LED.
#define ZD_OUTPUT_BACKEND ZD_OUTPUT_BACKEND_DIAGNOSTIC

// Lights return to their last saved state after a normal power cycle.
#define ZD_RESTORE_LIGHTS ZD_RESTORE_LAST
