#ifndef _345_IK_H_
#define _345_IK_H_
typedef struct{
    float angle_x;
    float angle_y;
} Servoangles;

Servoangles xy_angle(float point_x_wall, float point_y_wall, float distance);


#endif
