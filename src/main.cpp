#include <Arduino.h>
#include <Servo.h>
#include "345_ik.h"
#include "345_fk.h"
#include "numerical.h"
#include "laser_path.h"
#include "path_T.h"

// ============================================================
// Pin Wiring
// ============================================================
const int Servo1_pin = 9;
const int Servo2_pin = 10;
const int diode_pin  = 3;
const int trig_pin   = 5;   // HC-SR04 Trigger
const int echo_pin   = 6;   // HC-SR04 Echo

// ============================================================
// Servo PWM Calibration
// ============================================================
const int Min_micros = 544;   // -90 degrees
const int mac_micros = 2400;  // +90 degrees

// ============================================================
// State Variables
// ============================================================
float current_anglex = 0.0;
float current_angley = 0.0;
const float STEP_size = 2.0;

// EMA-filtered sonar distance (numerical method: Exponential Moving Average)
float filtered_distance = 100.0;  // Default fallback distance (cm)
const float EMA_ALPHA = 0.3;      // Smoothing factor (0.3 = moderate smoothing)

// Laser toggle state for manual aiming
bool laser_on = false;

Servo servox;
Servo servoy;

// ============================================================
// Servo Angle -> PWM Microseconds (with LERP concept)
// Maps angle from [-90, 90] to [Min_micros, mac_micros]
// This is effectively a linear interpolation (LERP):
//   pwm = lerp(Min_micros, mac_micros, (angle+90)/180)
// ============================================================
void setangle(Servo &s, float c) {
  float angle = constrain(c, -90.0, 90.0);
  float t = (angle + 90.0) / 180.0;              // Normalize to 0.0 - 1.0
  int pwm = (int)lerp((float)Min_micros, (float)mac_micros, t);
  s.writeMicroseconds(pwm);
}

// ============================================================
// HC-SR04 Sonar Distance Reading (raw, unfiltered)
// ============================================================
float getSonarDistanceRaw() {
  digitalWrite(trig_pin, LOW);
  delayMicroseconds(2);
  digitalWrite(trig_pin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trig_pin, LOW);

  long duration = pulseIn(echo_pin, HIGH, 30000);
  if (duration == 0) return -1.0;
  return (duration * 0.0343 / 2.0);
}

// ============================================================
// Numerical Method: EMA-Filtered Sonar Reading
// Smooths out noisy ultrasonic measurements over time.
// Each call blends the new reading with the running average.
// ============================================================
float getSonarDistanceFiltered() {
  float raw = getSonarDistanceRaw();
  if (raw > 2.0 && raw < 400.0) {  // Valid HC-SR04 range
    filtered_distance = ema_filter(filtered_distance, raw, EMA_ALPHA);
  }
  // If invalid reading, keep the previous filtered value
  return filtered_distance;
}

// ============================================================
// Print current state to Serial Monitor
// Uses Forward Kinematics to show wall position
// ============================================================
void printStatus() {
  points wall_pos = angles_points(current_anglex, current_angley, filtered_distance);

  Serial.println("----------------------------------------");
  Serial.print("Angles  -> X: "); Serial.print(current_anglex, 2);
  Serial.print("  Y: "); Serial.println(current_angley, 2);
  Serial.print("Wall Pos-> X: "); Serial.print(wall_pos.point_x, 2);
  Serial.print(" cm  Y: "); Serial.print(wall_pos.point_y, 2);
  Serial.println(" cm");
  Serial.print("Distance (EMA filtered): "); Serial.print(filtered_distance, 1);
  Serial.println(" cm");
  Serial.println("----------------------------------------");
}

// ============================================================
// Draw a LaserPath from PROGMEM
//
// Reads each LaserPoint from flash, converts the normalized
// coordinates (1/10000 units) to real wall positions (cm),
// runs IK (with Newton-Raphson) to get servo angles, and
// moves the servos point by point.
//
// Scale factor: maps the path's bounding box to a physical
// drawing size on the wall (DRAW_SIZE_CM).
// ============================================================
void drawLaserPath(const LaserPath &path) {
  const float DRAW_SIZE_CM = 20.0;  // Max width/height of the drawing on the wall (cm)

  // Scale uniformly using the larger bounding-box half-extent so it fits in a square box
  int16_t max_half = max(path.half_width, path.half_height);
  if (max_half <= 0) return;
  float scale = DRAW_SIZE_CM / (2.0 * (float)max_half);

  Serial.print("Drawing '");
  Serial.print(path.name);
  Serial.print("' - ");
  Serial.print(path.num_points);
  Serial.print(" points, scale: ");
  Serial.print(scale, 4);
  Serial.println(" cm/unit");

  for (uint16_t i = 0; i < path.num_points; i++) {
    // Read point from PROGMEM
    LaserPoint pt;
    memcpy_P(&pt, &path.points[i], sizeof(LaserPoint));

    // Convert normalized coords to wall position in cm
    float wall_x = (float)pt.x * scale;
    float wall_y = (float)pt.y * scale;

    // IK: wall position -> servo angles (Newton-Raphson enhanced)
    Servoangles angles = xy_angle(wall_x, wall_y, filtered_distance);

    // Handle stroke start: turn laser OFF, move to position, then turn ON
    if (pt.flags & LP_STROKE_START) {
      digitalWrite(diode_pin, LOW);
      delay(20);  // Brief pause with laser off before moving

      setangle(servox, angles.angle_x);
      setangle(servoy, angles.angle_y);
      current_anglex = angles.angle_x;
      current_angley = angles.angle_y;

      delay(150);  // Let SG90 finish travel before turning laser on
      digitalWrite(diode_pin, HIGH);
    } else {
      // Normal drawing point
      digitalWrite(diode_pin, (pt.flags & LP_LASER_ON) ? HIGH : LOW);

      setangle(servox, angles.angle_x);
      setangle(servoy, angles.angle_y);
      current_anglex = angles.angle_x;
      current_angley = angles.angle_y;
    }

    // Pause at corners for servo settling
    if (pt.flags & LP_CORNER) {
      delay(40);
    } else {
      delay(20);  // Normal inter-point delay for smooth SG90 tracking
    }
  }

  // Done — turn laser off and return to center
  digitalWrite(diode_pin, LOW);
  current_anglex = 0.0;
  current_angley = 0.0;
  setangle(servox, current_anglex);
  setangle(servoy, current_angley);

  Serial.println("Drawing complete.");
  printStatus();
}

void setup() {
  Serial.begin(9600);

  // Attach servos and immediately set to center
  servox.attach(Servo1_pin);
  setangle(servox, current_anglex);
  servoy.attach(Servo2_pin);
  setangle(servoy, current_angley);

  pinMode(diode_pin, OUTPUT);
  pinMode(trig_pin, OUTPUT);
  pinMode(echo_pin, INPUT);

  // Take initial distance reading
  delay(100);
  float d = getSonarDistanceRaw();
  if (d > 2.0 && d < 400.0) filtered_distance = d;

  Serial.println("READY");
  Serial.println("Commands: [W/A/S/D]=jog [C]=center [L]=laser [P]=print [T]=draw T");
  printStatus();
}

unsigned long last_sonar_ms = 0;

void loop() {
  // Periodically update filtered sonar distance (EMA) every 250ms
  if (millis() - last_sonar_ms >= 250) {
    last_sonar_ms = millis();
    getSonarDistanceFiltered();
  }

  if (Serial.available() > 0) {
    char input = Serial.read();

    if (input == 'a' || input == 'A') {
      current_anglex += STEP_size;
    } else if (input == 'd' || input == 'D') {
      current_anglex -= STEP_size;
    } else if (input == 'w' || input == 'W') {
      current_angley += STEP_size;
    } else if (input == 's' || input == 'S') {
      current_angley -= STEP_size;
    } else if (input == 'c' || input == 'C') {
      current_anglex = 0.0;
      current_angley = 0.0;
    } else if (input == 'l' || input == 'L') {
      laser_on = !laser_on;
      digitalWrite(diode_pin, laser_on ? HIGH : LOW);
      Serial.print("Laser: "); Serial.println(laser_on ? "ON" : "OFF");
      return;
    } else if (input == 'p' || input == 'P') {
      printStatus();
      return;
    } else if (input == 't' || input == 'T') {
      drawLaserPath(PATH_T);
      laser_on = false;
      return;
    } else {
      return;
    }

    current_anglex = constrain(current_anglex, -90.0, 90.0);
    current_angley = constrain(current_angley, -90.0, 90.0);

    setangle(servox, current_anglex);
    setangle(servoy, current_angley);
    printStatus();
  }
}


