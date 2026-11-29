// Runs the real demo sketch on the host with scripted serial input.
#include "Arduino.h"
FILE *g_log; unsigned long g_ms = 0; MockSerial Serial;
#include "../../arduino/laser_letters_demo/src/main.cpp"
int main(int argc, char **argv) {
  g_log = fopen(argc > 2 ? argv[2] : "servo_log.txt", "w");
  Serial.in = argc > 1 ? argv[1] : "?\n";
  setup();
  while (Serial.available()) loop();
  fclose(g_log);
  return 0;
}
