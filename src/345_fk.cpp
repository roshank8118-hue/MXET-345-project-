#include <math.h>
#include "345_fk.h"

// ============================================================
// Forward Kinematics: Servo angles (deg) -> Wall position (cm)
//
// Formula:  position = d * tan(angle_in_radians)
//
// BUG FIX: Original code passed degrees directly to tan(),
//          but tan() expects radians. This caused incorrect
//          wall positions (e.g., tan(30) != tan(30°)).
// ============================================================

points angles_points(float angle_x, float angle_y, float d) {
    points results;

    // Convert degrees to radians before computing tan()
    float rad_x = angle_x * (float)M_PI / 180.0f;
    float rad_y = angle_y * (float)M_PI / 180.0f;

    results.point_x = tan(rad_x) * d;
    results.point_y = tan(rad_y) * d;

    return results;
}