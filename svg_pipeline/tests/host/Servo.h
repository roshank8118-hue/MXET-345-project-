#pragma once
#include "Arduino.h"
struct Servo {
  int pin = -1;
  void attach(int p) { pin = p; }
  void writeMicroseconds(int us) { fprintf(g_log, "S %lu %d %d\n", g_ms, pin, us); }
};
