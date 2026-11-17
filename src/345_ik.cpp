#include <math.h>
#include <345_ik.h>
float distance;
float point_y_wall;
float point_x_wall;


Servoangles xy_angle(float point_x_wall,float point_y_wall, float distance){
    Servoangles result;

    result.angle_x = atan(point_x_wall/distance)*(180.0/(float)M_PI); //assuming that 0degrees for both servos and d is at the samepoint
    result.angle_y = atan(point_y_wall/distance)*(180.0/(float)M_PI);

    return result;
}

