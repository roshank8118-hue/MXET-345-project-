#include <math.h>
#include "numerical.h"

// ============================================================
// 1. Linear Interpolation (LERP)
//    t=0 returns a, t=1 returns b, t=0.5 returns midpoint.
// ============================================================
float lerp(float a, float b, float t) {
    return a + t * (b - a);
}

// ============================================================
// 2. Exponential Moving Average (EMA) Filter

//
//    Formula: filtered = alpha * new + (1 - alpha) * previous
// ============================================================
float ema_filter(float previous, float new_reading, float alpha) {
    return alpha * new_reading + (1.0f - alpha) * previous;
}

// ============================================================
// 3. Trapezoidal Numerical Integration

//
//    Use case: Estimate total SVG path arc length from sampled points.
// ============================================================
float trapezoidal_integrate(float y[], int n, float dx) {
    if (n < 2) return 0.0f;

    float sum = 0.5f * (y[0] + y[n - 1]);  // Half-weight endpoints
    for (int i = 1; i < n - 1; i++) {
        sum += y[i];
    }
    return sum * dx;
}

// ============================================================
// 4. Euclidean Distance between two 2D points

float euclidean_dist(float x1, float y1, float x2, float y2) {
    float dx = x2 - x1;
    float dy = y2 - y1;
    return sqrt(dx * dx + dy * dy);
}

float newton_raphson_angle(float initial_guess, float target_pos, float distance, float tol, int max_iter) {
    float theta = initial_guess * (float)M_PI / 180.0f;  // Convert to radians

    for (int i = 0; i < max_iter; i++) {
        float cos_theta = cos(theta);

        // Avoid division by zero at ±90°
        if (fabs(cos_theta) < 1e-6f) break;

        // f(theta) = d * tan(theta) - target
        float f_val = distance * tan(theta) - target_pos;

        // f'(theta) = d / cos^2(theta)
        float f_deriv = distance / (cos_theta * cos_theta);

        // Newton-Raphson update
        float delta = f_val / f_deriv;
        theta = theta - delta;

        // Check convergence (delta in degrees)
        if (fabs(delta) * 180.0f / (float)M_PI < tol) {
            break;
        }
    }

    return theta * 180.0f / (float)M_PI;  // Return in degrees
}
