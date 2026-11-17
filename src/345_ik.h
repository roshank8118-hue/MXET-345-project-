#ifndef _345_IK_H_
#define _345_IK_H_
typedef struct{
    float angle_x;
    float angle_y;
} Servoangles;

Servoangles xy_angles(float x,float y,float d);


#endif
