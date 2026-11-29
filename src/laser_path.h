#ifndef LASER_PATH_H
#define LASER_PATH_H

#include <Arduino.h>

// ============================================================
// Flags for each LaserPoint
// ============================================================
#define LP_LASER_ON       0x01   // Laser diode is ON for this point
#define LP_STROKE_START   0x02   // First point of a new stroke (laser off during travel to here)
#define LP_CORNER         0x04   // Sharp corner — pause briefly for servo settling

// ============================================================
// A single point in a laser path
//   x, y: position in 1/10000 normalized units (int16_t range: -32768 to 32767)
//   flags: combination of LP_* flags above
// ============================================================
typedef struct {
    int16_t x;
    int16_t y;
    uint8_t flags;
} LaserPoint;

// ============================================================
// A complete laser path (e.g., one letter or shape)
//   name: human-readable label
//   points: pointer to PROGMEM array of LaserPoint
//   num_points: number of points in the array
//   half_width, half_height: bounding box extents (normalized units)
// ============================================================
typedef struct {
    const char* name;
    const LaserPoint* points;
    uint16_t num_points;
    int16_t half_width;
    int16_t half_height;
} LaserPath;

#endif // LASER_PATH_H
