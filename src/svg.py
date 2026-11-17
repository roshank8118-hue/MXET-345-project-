import sys
import time
import serial
from svgpathtools import svg2paths
import numpy as np

PORT = '/dev/cu.usbserial-220'
BAUD = 9600

def stream_svg(svg_filename):
    print(f'Connecting to arudino on {PORT}...')
    ser = serial.Serial(PORT,BAUD, timeout= 1)
    time.sleep(2)

    while True:
        line= ser.read().decode().strip()
        if "READY" in line:
             break

    print(f"Loading {svg_filename}...")
    paths, attributes = svg2paths(svg_filename)
    for path in paths:
        # Sample 50 points along each vector curve
        num_samples = 50
        for i in range(num_samples + 1):
            t = i / float(num_samples)
            point = path.point(t)
            
            x = point.real
            y = point.imag
            diode = 1 # Laser ON while drawing curve
            # Send coordinate to Arduino: "X,Y,Diode\n"
            msg = f"{x:.2f},{y:.2f},{diode}\n"
            ser.write(msg.encode())
        # Turn laser off between disconnected paths
        ser.readline()
    print("Drawing sent")
    ser.close()
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python send_svg.py <filename.svg>")
    else:
        stream_svg(sys.argv[1])