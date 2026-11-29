"""Replays the firmware's servo/laser log through the ideal forward model and
compares where the dot lands with where svg_to_path.py says it should be."""
import math, subprocess, sys, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
import svg_to_path as s2p

MIN_US, MAX_US = 544, 2400
def us_to_deg(us): return (us - MIN_US) * 180.0 / (MAX_US - MIN_US) - 90.0

def forward(pan_deg, tilt_deg, D):
    phi, th = math.radians(pan_deg), math.radians(tilt_deg)
    return D * math.tan(phi) / math.cos(2 * th), D * math.tan(2 * th)

def run(letter, D, H):
    log = "log_%s.txt" % letter
    out = subprocess.run(["./harness", "L %s\nD %g\nH %g\nG\n" % (letter, D, H), log],
                         capture_output=True, text=True).stdout
    pan = tilt = None; laser = 0; hits = []; t_end = 0
    events = [l.split() for l in open(log)]
    # group: each point = laser write then pan write then tilt write
    for ev in events:
        kind, t, pin, val = ev[0], int(ev[1]), int(ev[2]), int(ev[3])
        t_end = t
        if kind == "L": laser = val
        elif pin == 9: pan = us_to_deg(val)
        elif pin == 10:
            tilt = us_to_deg(val)
            hits.append((forward(pan, tilt, D), laser, t))
    hits = hits[1:-1]  # drop setup centering and final return-to-centre
    want = s2p.svg_to_laser_path(os.path.join(ROOT, "svg", letter + ".svg")).scaled(H)
    assert len(hits) == len(want), (len(hits), len(want))
    err = max(math.hypot(h[0][0] - w[0], h[0][1] - w[1]) for h, w in zip(hits, want))
    beam_ok = all(bool(h[1]) == bool(w[2] & s2p.LASER_ON) for h, w in zip(hits, want))
    return err, beam_ok, t_end / 1000.0, out.strip().splitlines()[-1]

ok = True
for D, H in [(610, 200), (610, 400), (1500, 600), (3000, 1000)]:
    for c in "MXET":
        err, beam_ok, secs, last = run(c, D, H)
        ok &= beam_ok and err < 0.005 * D
        print("D=%5d H=%5d %s  max dot error %.2f mm  beam flags %s  draw time %.1f s  [%s]"
              % (D, H, c, err, "OK" if beam_ok else "MISMATCH", secs, last))
print("ALL OK" if ok else "FAILURES")
