#include <Arduino.h>
#include <Servo.h>
#include <345_ik.cpp>
#include <

// pin wiring 
int Servo1_pin=9;
int Servo2_pin= 10;
int diode_pin = 3;

// angle - pwm def
const int Min_micros= 544; // 0 degree // -90 for us 
const int mac_micros = 2400; // 180 degree 90 degree for us 
// current angle def 
float current_angle= 0.0;
const float STEP_size= 0.2; //change in angle can be change to control resolution

// put function declarations here:


Servo servox;
Servo servoy;

void setangle(Servo &s, float c){
  float angle = constrain(c,-90.0,90.0);
  float physical_angle = angle+90.0;
  int pwm = Min_micros+(int) (physical_angle*(mac_micros-Min_micros)/180);
  s.writeMicroseconds(pwm);
}



void setup() {
  Serial.begin(9600);
  servox.attach(Servo1_pin);
  servoy.attach(Servo2_pin);
  pinMode(diode_pin,OUTPUT);


  // centering
  setangle(servox, 0.0);
  setangle(servoy,0.0);
  Serial.println("ready");

}

void loop() {

  if(Serial.available() > 0){
    input = Serial.read();

  }
  xy_angle()
 
}


