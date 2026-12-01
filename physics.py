import math

WORLD_D = 20.0

G = 9.81
RHO_AIR = 1.225
DT = 0.002
MAX_T = 10.0
FRICTION_MU = 0.40
EPS = 0.01

OBJECTS = {
    'Playing Card': {
        'mass': 0.00178, 'cd': 0.05, 'area': 0.00581, 'cl': 0.60,
        'restitution': 0.20, 'color': '#ff3333', 'icon': 'CARD', 'v0_max': 28.0,
    },
    'Coin (nickel)': {
        'mass': 0.0050, 'cd': 0.47, 'area': 0.000314, 'cl': 0.45,
        'restitution': 0.60, 'color': '#ffd700', 'icon': 'COIN', 'v0_max': 18.0,
    },
    'Bottle Cap': {
        'mass': 0.0018, 'cd': 0.60, 'area': 0.000855, 'cl': 0.55,
        'restitution': 0.35, 'color': '#aaaaff', 'icon': 'CAP', 'v0_max': 22.0,
    },
    'Throwing Knife': {
        'mass': 0.200, 'cd': 0.10, 'area': 0.00040, 'cl': 0.25,
        'restitution': 0.65, 'color': '#cccccc', 'icon': 'KNIFE', 'v0_max': 22.0,
        'stick': 'rotating', 'stick_tol': 18.0, 'stick_vmin': 5.0,
    },
    'Shuriken': {
        'mass': 0.050, 'cd': 0.45, 'area': 0.00126, 'cl': 0.50,
        'restitution': 0.55, 'color': '#aaddff', 'icon': 'SHURK', 'v0_max': 25.0,
    },
    'Dart': {
        'mass': 0.0200, 'cd': 0.35, 'area': 0.00008, 'cl': 0.10,
        'restitution': 0.10, 'color': '#66ee99', 'icon': 'DART', 'v0_max': 18.0,
        'stick': 'pointing', 'stick_tol': 35.0, 'stick_vmin': 3.0,
    },
    'Throwing Axe': {
        'mass': 0.600, 'cd': 0.80, 'area': 0.0120, 'cl': 0.20,
        'restitution': 0.10, 'color': '#ff9966', 'icon': 'AXE', 'v0_max': 20.0,
        'stick': 'rotating', 'stick_tol': 20.0, 'stick_vmin': 5.0,
    },
}


def seg_box(x0, y0, x1, y1, wall):
    wx, wy, ww, wh = wall
    te, tx_, axis = 0.0, 1.0, None

    for ax, (p, d, lo, hi) in enumerate((
        (x0, x1 - x0, wx, wx + ww),
        (y0, y1 - y0, wy, wy + wh))):
        if abs(d) < 1e-12:
            if p < lo or p > hi:
                return None

            continue

        t1, t2 = (lo - p) / d, (hi - p) / d

        if t1 > t2:
            t1, t2 = t2, t1

        if t1 > te:
            te, axis = t1, ax

        tx_ = min(tx_, t2)

        if te > tx_:
            return None

    return te, axis


def seg_point_dist(ax, ay, bx, by, px, py):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy

    if l2 < 1e-18:
        return math.hypot(px - ax, py - ay)

    u = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))

    return math.hypot(px - (ax + u * dx), py - (ay + u * dy))


def miss_distance(pts, tx, ty):
    if len(pts) == 1:
        return math.hypot(pts[0][0] - tx, pts[0][1] - ty)

    return min(
        seg_point_dist(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], tx, ty)
        for i in range(len(pts) - 1)
    )


def _slide(vt, vn, rest):
    cut = FRICTION_MU * (1.0 + rest) * vn

    return math.copysign(max(0.0, abs(vt) - cut), vt)


def _contact(v, axis, into_sign, rest):
    vn = abs(v[axis])
    ta = [i for i in range(3) if i != axis]
    vt = math.hypot(v[ta[0]], v[ta[1]])

    if vt > 1e-12:
        sc = max(0.0, vt - FRICTION_MU * (1.0 + rest) * vn) / vt

        for i in ta:
            v[i] *= sc

    v[axis] = -into_sign * vn * rest


def seg_point_dist3(a, b, p):
    d = [b[i] - a[i] for i in range(3)]
    l2 = d[0] * d[0] + d[1] * d[1] + d[2] * d[2]

    if l2 < 1e-18:
        return math.dist(a, p)

    u = sum((p[i] - a[i]) * d[i] for i in range(3)) / l2
    u = max(0.0, min(1.0, u))

    return math.dist([a[i] + u * d[i] for i in range(3)], p)


class Flight:
    __slots__ = ('pts', 'plane')

    def __init__(self, pts, plane):
        self.pts = pts
        self.plane = plane


def side_points(flight):
    out = []

    for x, y, _z, t, ev, _phi in flight.pts:
        out.append((x, y, t, 'hit_wall' if ev == 'board' else ev))

    return out


def simulate3d(obj, v0, el_deg, az_deg, spin, launch, walls, world,
    max_bounces, dt=DT, target=None, board_r=0.0, phi0=0.0,
    stop_at_plane=False):
    W, H, D = world
    hd = D / 2.0
    m, cd, area, cl = obj['mass'], obj['cd'], obj['area'], obj['cl']
    rest = obj['restitution']
    mode = obj.get('stick')
    r_eq = math.sqrt(area / math.pi)
    conv = 2.0 * math.pi / 60.0
    w0x, w0y, w0z = (spin[0] * conv, spin[1] * conv, spin[2] * conv)
    el, az = math.radians(el_deg), math.radians(az_deg)
    ce = math.cos(el)
    v = [v0 * ce * math.cos(az), v0 * math.sin(el), v0 * ce * math.sin(az)]
    p = [float(launch[0]), float(launch[1]), float(launch[2])]
    t, bounces, scale = 0.0, 0, 1.0
    plane = None

    def pitch(vel):
        return math.degrees(math.atan2(vel[1], math.hypot(vel[0], vel[2])))

    phi = phi0 if mode == 'rotating' else pitch(v)
    pts = [(p[0], p[1], p[2], t, None, phi)]
    max_steps = int(MAX_T / dt) + 1000
    step = 0

    while t < MAX_T and bounces <= max_bounces and step < max_steps:
        step += 1
        vx, vy, vz = v
        speed = math.sqrt(vx * vx + vy * vy + vz * vz)

        if speed < 0.005:
            break

        dec = math.exp(-0.04 * t) * scale
        wx, wy, wz = w0x * dec, w0y * dec, w0z * dec
        fd = 0.5 * RHO_AIR * cd * area * speed / m
        wm = math.sqrt(wx * wx + wy * wy + wz * wz)

        if wm > 1e-9:
            spin_ratio = wm * r_eq / speed
            km = (0.5 * RHO_AIR * area * cl * spin_ratio / (1.0 + spin_ratio)
                * speed / (m * wm))
        else:
            km = 0.0

        ax = -fd * vx + km * (wy * vz - wz * vy)
        ay = -G - fd * vy + km * (wz * vx - wx * vz)
        az_ = -fd * vz + km * (wx * vy - wy * vx)

        n = [p[0] + vx * dt + 0.5 * ax * dt * dt,
            p[1] + vy * dt + 0.5 * ay * dt * dt,
            p[2] + vz * dt + 0.5 * az_ * dt * dt]
        nv = [vx + ax * dt, vy + ay * dt, vz + az_ * dt]
        nphi = (phi + math.degrees(wz) * dt) if mode == 'rotating' else pitch(nv)

        coll = None

        for axis, lo, hi in ((0, 0.0, W), (1, 0.0, H), (2, -hd, hd)):
            a, b = p[axis], n[axis]

            if b <= lo:
                f = (a - lo) / (a - b) if a > b else 0.0

                if coll is None or f < coll[0]:
                    coll = (f, 'world', (axis, -1))

            if b >= hi:
                f = (hi - a) / (b - a) if b > a else 0.0

                if coll is None or f < coll[0]:
                    coll = (f, 'world', (axis, +1))

        for wall in walls:
            r = seg_box(p[0], p[1], n[0], n[1], wall)

            if r is not None and (coll is None or r[0] < coll[0]):
                coll = (r[0], 'wall', (r[1], wall))

        if target is not None and plane is None and p[0] < target[0] <= n[0]:
            f = (target[0] - p[0]) / (n[0] - p[0])

            if coll is None or f <= coll[0]:
                yh = p[1] + (n[1] - p[1]) * f
                zh = p[2] + (n[2] - p[2]) * f
                dy, dz = yh - target[1], zh - target[2]
                dist = math.hypot(dy, dz)
                vh = [vx + (nv[i] - v[i]) * f for i, vx in enumerate(v)]
                plane = {
                    'y': yh, 'z': zh, 't': t + dt * f,
                    'speed': math.sqrt(sum(c * c for c in vh)),
                    'vx': vh[0], 'vy': vh[1], 'vz': vh[2],
                    'phi': phi + (nphi - phi) * f,
                    'dy': dy, 'dz': dz, 'dist': dist,
                    'on_board': board_r > 0.0 and dist <= board_r,
                }

                if plane['on_board'] or stop_at_plane:
                    pts.append((target[0], yh, zh, plane['t'],
                        'board' if plane['on_board'] else None,
                        plane['phi']))

                    break

        if coll is not None:
            f, kind, data = coll
            c = [p[i] + (n[i] - p[i]) * f for i in range(3)]
            tc = t + dt * f
            vel = nv[:]
            event = 'bounce'

            if kind == 'world':
                axis, sgn = data

                if axis == 1 and sgn < 0:
                    if bounces >= max_bounces:
                        pts.append((c[0], 0.0, c[2], tc, 'stop', nphi))

                        break

                    scale *= 0.7

                _contact(vel, axis, sgn, rest)

                c[axis] = (0.0, 0.0, 0.0)[axis] if sgn < 0 else (W, H, hd)[axis]

                if axis == 2 and sgn < 0:
                    c[2] = -hd
            else:
                axis, wall = data
                wx0, wy0, ww, wh = wall
                event = 'hit_wall'

                if axis is None:
                    dl, dr = abs(c[0] - wx0), abs(c[0] - (wx0 + ww))
                    db, dtp = abs(c[1] - wy0), abs(c[1] - (wy0 + wh))
                    axis = 0 if min(dl, dr) <= min(db, dtp) else 1

                lo = wall[axis]
                size = wall[2 + axis]
                near_low = p[axis] < lo + size * 0.5
                _contact(vel, axis, +1 if near_low else -1, rest)
                c[axis] = (lo - EPS) if near_low else (lo + size + EPS)

            bounces += 1
            t = tc
            p, v, phi = c, vel, nphi
            pts.append((p[0], p[1], p[2], t, event, phi))

            continue

        p, v, phi = n, nv, nphi
        t += dt
        pts.append((p[0], p[1], p[2], t, None, phi))

    return Flight(pts, plane)


def simulate(obj, v0, angle_deg, spin_rpm, launch_x, launch_y,
    walls, world_w, world_h, max_bounces, dt=DT):
    fl = simulate3d(obj, v0, angle_deg, 0.0, (0.0, 0.0, spin_rpm),
        (launch_x, launch_y, 0.0), walls,
        (world_w, world_h, WORLD_D), max_bounces, dt=dt)

    return side_points(fl)


def trajectory_stats(pts):
    x0, z0 = pts[0][0], pts[0][2]
    rng = max(math.hypot(p[0] - x0, p[2] - z0) for p in pts)

    return (rng, max(p[1] for p in pts), pts[-1][3])


def miss_of(flight, target):
    if flight.plane is not None:
        return flight.plane['dist']

    pts = flight.pts

    if len(pts) == 1:
        return math.dist(pts[0][:3], target)

    return min(seg_point_dist3(pts[i][:3], pts[i + 1][:3], target)
        for i in range(len(pts) - 1))


class Cancelled(Exception):
    pass


def auto_aim(obj, launch, target, spin, phi0, walls, world, max_bounces,
    board_r, progress=None, cancel=None, v_fixed=None):
    SEARCH_DT = 0.004
    lx, ly, lz = launch
    tx, ty, tz = target
    v_max = obj['v0_max']
    horiz = math.hypot(tx - lx, tz - lz)
    dist = math.hypot(horiz, ty - ly)
    az0 = math.degrees(math.atan2(tz - lz, tx - lx))
    hint = math.degrees(math.atan2(max(ty - ly, 0.0), max(horiz, 0.001)))
    hint = max(0.0, min(80.0, hint))
    lateral = abs(spin[1]) > 1 or abs(spin[0]) > 1 or abs(tz - lz) > 1e-6

    best = {'miss': float('inf'), 'v0': v_max * 0.5, 'el': hint, 'az': az0}
    done, total = [0], [1]

    def try_(v0, el, az):
        if cancel and cancel():
            raise Cancelled()

        fl = simulate3d(obj, v0, el, az, spin, launch, walls, world,
            max_bounces, dt=SEARCH_DT, target=target,
            phi0=phi0, stop_at_plane=True)
        m = miss_of(fl, target)

        if m < best['miss']:
            best.update(miss=m, v0=v0, el=el, az=az)

        done[0] += 1

        if progress and done[0] % 50 == 0:
            progress(min(99, int(100 * done[0] / total[0])))

    def lin(lo, hi, n):
        return [lo + (hi - lo) * i / (n - 1) for i in range(n)]

    speeds = ([v_fixed] if v_fixed else
        [0.5 * (v_max / 0.5) ** (i / 19) for i in range(20)])
    extras = [hint - 20, hint - 10, hint, hint + 10, hint + 20, 2, 5, 10, 30, 45]
    els = sorted(set([float(a) for a in range(0, 86, 5)] +
        [max(0.0, min(87.0, a)) for a in extras]))
    total[0] = len(speeds) * len(els) + 25 * 41 + 11 * 21 * (7 if lateral else 1)

    for v0 in speeds:
        for el in els:
            try_(v0, el, az0)

    if best['miss'] > dist * 3 + 10:
        return None

    bv, be = best['v0'], best['el']

    for v0 in ([v_fixed] if v_fixed else lin(max(0.2, bv * 0.6), min(v_max, bv * 1.7), 25)):
        for el in lin(max(0.0, be - 15.0), min(87.0, be + 15.0), 41):
            try_(v0, el, az0)

    if best['miss'] > 0.01:
        bv, be = best['v0'], best['el']
        azs = lin(az0 - 3.0, az0 + 3.0, 7) if lateral else [az0]

        for az in azs:
            for v0 in ([v_fixed] if v_fixed else lin(max(0.1, bv * 0.9), min(v_max, bv * 1.1), 11)):
                for el in lin(max(0.0, be - 3.0), min(87.0, be + 3.0), 21):
                    try_(v0, el, az)

    fl = simulate3d(obj, best['v0'], best['el'], best['az'], spin, launch,
        walls, world, max_bounces, target=target,
        board_r=board_r, phi0=phi0)

    if progress:
        progress(100)

    return {'v0': best['v0'], 'el': best['el'], 'az': best['az'],
        'miss': miss_of(fl, target), 'flight': fl}


def auto_aim_keep_speed(*args, v_pref, **kw):
    r = auto_aim(*args, v_fixed=v_pref, **kw)

    if r is not None and r['miss'] <= 0.05:
        r['speed_kept'] = True

        return r

    r2 = auto_aim(*args, **kw)

    if r2 is not None:
        r2['speed_kept'] = False

    return r2
