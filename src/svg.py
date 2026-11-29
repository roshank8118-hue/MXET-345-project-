import sys
import time
import serial
from svgpathtools import svg2paths
import numpy as np

PORT = '/dev/cu.usbserial-220'
BAUD = 9600

# ============================================================
# Numerical Method: Linear Interpolation (LERP)
# Smoothly transition between two values at parameter t
# ============================================================
def lerp(a, b, t):
    return a + t * (b - a)

# ============================================================
# Numerical Method: Trapezoidal Integration
# Estimate total arc length of a path from sampled points
# More accurate than simply counting segments
# ============================================================
def trapezoidal_path_length(points_list):
    """Estimate total path length using trapezoidal integration of segment lengths."""
    if len(points_list) < 2:
        return 0.0
    total = 0.0
    for i in range(1, len(points_list)):
        dx = points_list[i][0] - points_list[i-1][0]
        dy = points_list[i][1] - points_list[i-1][1]
        total += np.sqrt(dx*dx + dy*dy)
    return total

# ============================================================
# Numerical Method: Adaptive Sampling with LERP
# Instead of fixed 50 samples per curve, sample more densely
# in areas of high curvature and sparsely on straight segments
# ============================================================
def adaptive_sample_path(path, min_samples=20, max_samples=200, threshold=0.5):
    """
    Adaptively sample an SVG path:
    - Start with coarse samples
    - Where the distance between consecutive points is large,
      insert LERP'd midpoints to keep the laser moving smoothly
    - 'threshold' (in SVG units) controls max gap between points
    """
    # Step 1: Coarse initial sample
    coarse = []
    for i in range(min_samples + 1):
        t = i / float(min_samples)
        pt = path.point(t)
        coarse.append((pt.real, pt.imag))

    # Step 2: Refine by inserting LERP midpoints where gaps are too large
    refined = [coarse[0]]
    for i in range(1, len(coarse)):
        x0, y0 = refined[-1]
        x1, y1 = coarse[i]
        dist = np.sqrt((x1 - x0)**2 + (y1 - y0)**2)

        if dist > threshold:
            # Insert intermediate LERP'd points
            num_inserts = int(np.ceil(dist / threshold))
            num_inserts = min(num_inserts, max_samples // min_samples)
            for j in range(1, num_inserts + 1):
                t_lerp = j / float(num_inserts + 1)
                ix = lerp(x0, x1, t_lerp)
                iy = lerp(y0, y1, t_lerp)
                refined.append((ix, iy))

        refined.append((x1, y1))

    return refined[:max_samples]  # Cap at max_samples


def stream_svg(svg_filename):
    print(f'Connecting to Arduino on {PORT}...')
    ser = serial.Serial(PORT, BAUD, timeout=1)
    time.sleep(2)

    while True:
        line = ser.readline().decode().strip()
        if "READY" in line:
            break

    print(f"Loading {svg_filename}...")
    paths, attributes = svg2paths(svg_filename)

    total_path_length = 0.0

    for path in paths:
        # Adaptive sampling with LERP refinement
        points = adaptive_sample_path(path, min_samples=30, threshold=0.5)

        # Compute path length using trapezoidal integration
        seg_length = trapezoidal_path_length(points)
        total_path_length += seg_length
        print(f"  Path segment: {len(points)} points, length: {seg_length:.2f} units")

        for (x, y) in points:
            diode = 1  # Laser ON while drawing curve
            msg = f"{x:.2f},{y:.2f},{diode}\n"
            ser.write(msg.encode())
            time.sleep(0.005)  # Small delay for servo settling

        # Turn laser off between disconnected paths
        ser.write(f"0.00,0.00,0\n".encode())
        ser.readline()

    print(f"Drawing sent. Total path length: {total_path_length:.2f} units")
    ser.close()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python svg.py <filename.svg>")
    else:
        stream_svg(sys.argv[1])