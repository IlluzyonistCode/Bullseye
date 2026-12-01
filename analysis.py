import math
import random

from physics import simulate3d, Cancelled

SEARCH_DT = 0.004


def ring_score(dist, board_r, rings=10):
    if board_r <= 0.0 or dist > board_r:
        return 0

    return max(1, rings - int(dist / board_r * rings))


def _wrap(a):
    return (a + 180.0) % 360.0 - 180.0


def stick_check(obj, plane):
    mode = obj.get('stick')

    if mode is None or plane is None or not plane['on_board']:
        return None

    if mode == 'rotating':
        err = _wrap(plane['phi'])
    else:
        err = math.degrees(math.acos(max(-1.0, min(1.0,
            plane['vx'] / max(plane['speed'], 1e-9)))))

    ok_angle = abs(err) <= obj['stick_tol']
    ok_speed = plane['speed'] >= obj['stick_vmin']
    reason = 'ok' if (ok_angle and ok_speed) else (
        'angle' if not ok_angle else 'speed')

    return {'stuck': ok_angle and ok_speed, 'err': err,
        'speed': plane['speed'], 'reason': reason}


def rotation_hint(obj, plane, spin_z_rpm):
    if obj.get('stick') != 'rotating' or plane is None:
        return None

    w_deg = math.degrees(spin_z_rpm * 2.0 * math.pi / 60.0) * math.exp(-0.04 * plane['t'])

    if abs(w_deg) < 30.0:
        return None

    err = _wrap(plane['phi'])
    dt = -err / w_deg

    return (dt * plane['vx'], abs(360.0 / w_deg) * plane['vx'])


class Ctx:

    def __init__(self, obj, spin, launch, target, phi0, walls, world,
        max_bounces, board_r):
        self.obj, self.spin, self.launch, self.target = obj, spin, launch, target
        self.phi0, self.walls, self.world = phi0, list(walls), world
        self.max_bounces, self.board_r = max_bounces, board_r

    def plane(self, v0, el, az, dt=SEARCH_DT):
        fl = simulate3d(self.obj, v0, el, az, self.spin, self.launch,
            self.walls, self.world, self.max_bounces, dt=dt,
            target=self.target, board_r=self.board_r,
            phi0=self.phi0, stop_at_plane=True)

        return fl.plane


def coach(ctx, v0, el, az, err_up, err_right):
    base = ctx.plane(v0, el, az)

    if base is None:
        return None

    d = 0.25
    pe = ctx.plane(v0, el + d, az)
    pa = ctx.plane(v0, el, az + d)
    pv = ctx.plane(v0 + 0.1, el, az)

    if pe is None or pa is None:
        return None

    j11, j21 = (pe['dy'] - base['dy']) / d, (pe['dz'] - base['dz']) / d
    j12, j22 = (pa['dy'] - base['dy']) / d, (pa['dz'] - base['dz']) / d
    det = j11 * j22 - j12 * j21

    if abs(det) < 1e-9:
        d_el = -err_up / j11 if abs(j11) > 1e-9 else 0.0
        d_az = -err_right / j22 if abs(j22) > 1e-9 else 0.0
    else:
        d_el = (-err_up * j22 + err_right * j12) / det
        d_az = (-j11 * err_right + j21 * err_up) / det

    d_v = None

    if pv is not None:
        dydv = (pv['dy'] - base['dy']) / 0.1

        if abs(dydv) > 1e-6:
            d_v = -err_up / dydv

    return {'d_el': d_el, 'd_az': d_az, 'd_v': d_v,
        'new_el': el + d_el, 'new_az': az + d_az,
        'new_v': (v0 + d_v) if d_v is not None else None,
        'v0': v0, 'el': el, 'az': az}


def _spread(shots):
    if len(shots) < 2:
        return 0.0

    my = sum(s[1] for s in shots) / len(shots)
    mz = sum(s[0] for s in shots) / len(shots)
    var = sum((s[1] - my) ** 2 + (s[0] - mz) ** 2 for s in shots) / len(shots)

    return math.sqrt(var)


def scatter(ctx, v0, el, az, sig_v, sig_el, sig_az, n=200,
    progress=None, cancel=None):
    rng = random.Random(7)
    n2 = 60
    total = n + 3 * n2
    done = [0]

    def one(dv, de, da):
        if cancel and cancel():
            raise Cancelled()

        pl = ctx.plane(max(0.1, v0 + dv), el + de, az + da)
        done[0] += 1

        if progress and done[0] % 20 == 0:
            progress(min(99, int(100 * done[0] / total)))

        return pl

    shots, scores, on_board = [], [], 0

    for _ in range(n):
        pl = one(rng.gauss(0, sig_v), rng.gauss(0, sig_el), rng.gauss(0, sig_az))

        if pl is None:
            scores.append(0)

            continue

        sc = ring_score(pl['dist'], ctx.board_r)
        shots.append((pl['dz'], pl['dy'], sc))
        scores.append(sc)
        on_board += sc > 0

    parts = {}

    for key, args in (('speed', (1, 0, 0)), ('elevation', (0, 1, 0)),
        ('azimuth', (0, 0, 1))):
        sig = (sig_v * args[0], sig_el * args[1], sig_az * args[2])
        sub = []

        for _ in range(n2):
            pl = one(rng.gauss(0, sig[0]) if sig[0] else 0.0,
                rng.gauss(0, sig[1]) if sig[1] else 0.0,
                rng.gauss(0, sig[2]) if sig[2] else 0.0)

            if pl is not None:
                sub.append((pl['dz'], pl['dy']))

        parts[key] = _spread(sub) * 100.0

    if progress:
        progress(100)

    return {
        'shots': shots, 'n': n,
        'mean_score': sum(scores) / max(1, len(scores)),
        'p_board': on_board / n,
        'p_bull': sum(1 for s in scores if s == 10) / n,
        'p_inner': sum(1 for s in scores if s >= 8) / n,
        'spread_cm': _spread([(s[0], s[1]) for s in shots]) * 100.0,
        'parts_cm': parts,
    }
