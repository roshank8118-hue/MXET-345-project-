// Minimal host-side Arduino mock - only what laser_letters_demo uses.
#pragma once
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cctype>
#include <cstdint>
#include <string>
#include <strings.h>
#include <algorithm>
using std::min; using std::max;
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define F(x) x
template <class T, class L, class H> T constrain(T v, L lo, H hi) { return v < lo ? (T)lo : (v > hi ? (T)hi : v); }
extern FILE *g_log;
extern unsigned long g_ms;
inline void delay(unsigned long ms) { g_ms += ms; }
inline void digitalWrite(int pin, int v) { fprintf(g_log, "L %lu %d %d\n", g_ms, pin, v); }
inline void pinMode(int, int) {}
struct MockSerial {
  std::string in; size_t pos = 0;
  void begin(long) {}
  int available() { return (int)(in.size() - pos); }
  int read() { return pos < in.size() ? in[pos++] : -1; }
  void print(const char *s) { printf("%s", s); }
  void print(int v) { printf("%d", v); }
  void print(unsigned v) { printf("%u", v); }
  void print(double v, int d = 2) { printf("%.*f", d, v); }
  void println(const char *s = "") { printf("%s\n", s); }
  void println(double v, int d = 2) { printf("%.*f\n", d, v); }
};
extern MockSerial Serial;
