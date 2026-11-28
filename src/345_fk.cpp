#include <math.h>
#include <345_fk.h>

// x servo angle y servo angle  distance
float x,y,d; 

points angles_points(float x, float y, float d){
    points  results;

    results.point_x =  tan(x)* d;
    results.point_y =  tan(y)* d;

    return results;
    
}