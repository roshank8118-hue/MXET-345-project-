#ifndef NUMERICAL_H
#define NUMERICAL_H

// --- Linear Interpolation (LERP) ---
// Returns a value between a and b at parameter t (0.0 to 1.0)
float lerp(float a, float b, float t);

// --- Exponential Moving Average (EMA) Filter ---
// Smooths noisy sensor readings (e.g., sonar)
// previous: last filtered value, new_reading: raw sensor value
// alpha: smoothing factor (0.0 = ignore new data, 1.0 = no filtering)
float ema_filter(float previous, float new_reading, float alpha);

// --- Trapezoidal Integration ---
// Estimates the integral (area under curve) of N samples stored in y[]
// with uniform spacing dx between each sample
float trapezoidal_integrate(float y[], int n, float dx);

// --- Euclidean Distance ---
// Distance between two 2D points
float euclidean_dist(float x1, float y1, float x2, float y2);

// --- Newton-Raphson for IK angle refinement ---
// Given a target wall coordinate and distance, refine the servo angle
// beyond the simple atan() approximation to account for mounting offsets
// initial_guess: starting angle in degrees (from basic atan IK)
// target_pos: desired wall position (cm)
// distance: wall distance (cm)
// tol: convergence tolerance (degrees)
// max_iter: maximum iterations
float newton_raphson_angle(float initial_guess, float target_pos, float distance, float tol, int max_iter);

#endif
