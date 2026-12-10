import re
import time

import ocean

# hash3 must match upstream's JS Math.imul hash bit-for-bit (values computed in node)
assert ocean.hash3(1, 2, 3) == 0.6394013063982129
assert ocean.hash3(-5, 7, 4294967295) == 0.6236475051846355

cols, rows = 160, 45
W, H = cols * ocean.CW, rows * ocean.CH
for name, cls in ocean.CREATURES.items():
    c = cls()
    for _ in range(60 * 120):  # two simulated minutes
        c.step(ocean.STEP, ocean.size(W, H, c))
        assert abs(c.x - c.cx) < W / 3 and abs(c.y - c.cy) < H / 3, f"camera lost the {name}"
    seen, prev = set(), (c.vx, c.vy)
    for _ in range(60 * 600):  # ten more minutes: it should face many ways, and never jolt
        c.step(ocean.STEP, ocean.size(W, H, c))
        seen.add(int((c.heading % ocean.TAU) / ocean.TAU * 8))
        aim = 0 if isinstance(c, ocean.Side) else -ocean.math.pi / 2  # side-on: course is a pitch
        assert abs(ocean.angle_diff(aim, c.course)) <= c.reach + 1e-9, f"{name} left its range"
        jolt = ocean.math.hypot(c.vx - prev[0], c.vy - prev[1]) / ocean.size(W, H, c)
        assert jolt < 0.01, f"{name} jolted: speed changed {jolt:.3f} body sizes in one step"
        prev = (c.vx, c.vy)
    want = 4 if c.reach < 3 else 6
    assert len(seen) >= want, f"{name} only faced {len(seen)} of 8 compass sectors"
    worst = 0
    assert c.colour in ocean.COLOURS
    for style in ocean.STYLES:
        for bg in ocean.BACKGROUNDS:
            t0 = time.perf_counter()
            out = ocean.frame(c, cols, rows, style, None, bg, name)
            worst = max(worst, (time.perf_counter() - t0) * 1000)
            text = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", out)
            assert sum(ch != " " for ch in text) > 400, f"{name}/{style}/{bg} looks empty"
            assert "\x1b[48;2;%d;%d;%dm" % ocean.BACKGROUNDS[bg] in out, f"{bg} background not used"
    for bg in ("paper", "black"):  # every creature colour gives a different picture
        outs = {ocean.frame(c, cols, rows, "glyph", colour, bg, name) for colour in ocean.COLOURS}
        assert len(outs) == len(ocean.COLOURS), f"{name}: some colours look identical on {bg}"
    ocean.frame(c, 20, 5, "lit", "teal", "night")  # tiny terminal: must not crash
    print(f"{name:9} worst {worst:5.1f}ms/frame")

c = ocean.Manta()
c.t = 5.0  # mid-crossing: the school is on screen
g = ocean.Grid(cols, rows)
ocean.draw_school(g, W, H, 50, c.t)
assert sum(g.lit) > 100, "school of fish missing"
print("ok")
