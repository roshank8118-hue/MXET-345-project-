#include <math.h>
#include "345_ik.h"
#include "numerical.h"

// ============================================================
// Inverse Kinematics: Wall position (x, y) -> Servo angles
//
// Basic method:   theta = atan(pos / distance)
// Enhanced:       Newton-Raphson refines the basic estimate
//                 for better accuracy at large angles where
//                 the linear atan() approximation diverges.
// ============================================================

Servoangles xy_angle(float point_x_wall, float point_y_wall, float distance) {
    Servoangles result;

    // Step 1: Initial estimate using basic inverse trig
    float guess_x = atan(point_x_wall / distance) * (180.0f / (float)M_PI);
    float guess_y = atan(point_y_wall / distance) * (180.0f / (float)M_PI);

    // Step 2: Refine with Newton-Raphson (tolerance 0.01 deg, max 5 iterations)
    result.angle_x = newton_raphson_angle(guess_x, point_x_wall, distance, 0.01f, 5);
    result.angle_y = newton_raphson_angle(guess_y, point_y_wall, distance, 0.01f, 5);

    return result;
}

