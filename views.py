import math

from PyQt6.QtWidgets import QWidget, QSizePolicy
from PyQt6.QtCore import Qt, QPointF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QPolygonF

from theme import C_BG, C_GRID, C_TEXT_DIM, C_WALL, C_WALL_EDGE, C_RED


class _Base(QWidget):
    TITLE = ''

    def __init__(self):
        super().__init__()

        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(120, 90)

        self.world = (50.0, 20.0, 20.0)
        self.walls = []
        self.launch = (2.0, 1.0, 0.0)
        self.target = (45.0, 1.5, 0.0)
        self.board_r = 0.2
        self.flights = []

    def set_scene(self, world, walls, launch, target, board_r):
        self.world, self.walls = world, list(walls)
        self.launch, self.target, self.board_r = launch, target, board_r
        self._scene_changed()
        self.update()

    def set_flights(self, flights):
        self.flights = list(flights)
        self.update()

    def _scene_changed(self):
        pass

    def _frame(self, p):
        p.fillRect(self.rect(), C_BG)
        p.setPen(QPen(QColor('#1c0000'), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(0, 0, self.width() - 1, self.height() - 1)
        p.setFont(QFont('Courier New', 7))
        p.setPen(QPen(C_TEXT_DIM, 1))
        p.drawText(6, 12, self.TITLE)


class TargetView(_Base):
    TITLE = 'TARGET VIEW (thrower\'s eye)'

    def __init__(self):
        super().__init__()

        self.hits = []
        self.cloud = []
        self.coach = None

    def set_hits(self, hits):
        self.hits = list(hits)
        self.update()

    def set_cloud(self, cloud):
        self.cloud = list(cloud)
        self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._frame(p)

        R = max(self.board_r, 0.01)
        ext = R * 1.5
        pool = [(h['dz'], h['dy']) for h in self.hits[-30:]] + self.cloud

        if pool:
            ext = max(ext, 1.1 * max(max(abs(a), abs(b)) for a, b in pool))

        side = min(self.width() - 16, self.height() - 26)
        cx, cy = self.width() / 2, 18 + (self.height() - 18) / 2
        sc = side / 2.0 / ext

        def S(dz, dy):
            return QPointF(cx + dz * sc, cy - dy * sc)

        for k in range(10, 0, -1):
            rr = R * k / 10.0 * sc
            col = QColor('#2a0808') if k % 2 else QColor('#160404')

            if k == 1:
                col = QColor('#cc1a1a')

            p.setPen(QPen(QColor('#4a1a1a'), 1))
            p.setBrush(QBrush(col if k != 1 else QColor('#aa1111')))
            p.drawEllipse(S(0, 0), rr, rr)

        p.setPen(QPen(QColor('#552222'), 1, Qt.PenStyle.DashLine))
        p.drawLine(S(-ext, 0), S(ext, 0))
        p.drawLine(S(0, -ext), S(0, ext))

        p.setFont(QFont('Courier New', 6))
        p.setPen(QPen(QColor('#774444'), 1))

        for k in (2, 4, 6, 8):
            p.drawText(S(0, R * k / 10.0) + QPointF(3, -2), str(10 - k))

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(255, 200, 60, 70)))

        for dz, dy in self.cloud:
            p.drawEllipse(S(dz, dy), 2.2, 2.2)

        if self.coach is not None:
            p.setPen(QPen(QColor('#44cc88'), 1, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            q = S(*self.coach)
            p.drawEllipse(q, 7, 7)

        n = len(self.hits)

        for i, h in enumerate(self.hits):
            last = (i == n - 1)
            col = QColor('#ffee66') if last else QColor('#66ddff')

            p.setPen(QPen(QColor('#000000'), 1))
            p.setBrush(QBrush(col))
            p.drawEllipse(S(h['dz'], h['dy']), 4.5 if last else 3.2, 4.5 if last else 3.2)

        p.setFont(QFont('Courier New', 7))
        p.setPen(QPen(C_TEXT_DIM, 1))
        p.drawText(6, self.height() - 6,
            f'board \u00d8{R*200:.0f} cm view \u00b1{ext*100:.0f} cm +z = right')
        p.end()


class TopView(_Base):
    TITLE = 'TOP VIEW (x forward, z right)'

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._frame(p)

        W, _H, D = self.world
        mx, my = 10, 22
        sc = min((self.width() - 2 * mx) / W, (self.height() - my - 8) / D)
        ox = mx
        oy = my + (self.height() - my - 8) / 2

        def S(x, z):
            return QPointF(ox + x * sc, oy + z * sc)

        p.setPen(QPen(C_GRID, 1))
        p.setBrush(QBrush(QColor('#0d0d0d')))
        p.drawRect(int(ox), int(oy - D / 2 * sc), int(W * sc), int(D * sc))

        p.setPen(QPen(QColor('#161616'), 1))

        for gx in range(0, int(W) + 1, 5):
            p.drawLine(S(gx, -D / 2), S(gx, D / 2))

        p.setPen(QPen(C_WALL_EDGE, 1))
        p.setBrush(QBrush(C_WALL))

        for wx, _wy, ww, _wh in self.walls:
            p.drawRect(int(ox + wx * sc), int(oy - D / 2 * sc), max(2, int(ww * sc)), int(D * sc))

        tx, _ty, tz = self.target
        p.setPen(QPen(C_RED, 3))
        p.drawLine(S(tx, tz - self.board_r), S(tx, tz + self.board_r))

        for fl in self.flights:
            col = fl['color']
            p.setPen(QPen(col, 2))

            pts = fl['pts']

            for a, b in zip(pts, pts[1:]):
                p.drawLine(S(a[0], a[2]), S(b[0], b[2]))

        lx, _ly, lz = self.launch
        p.setPen(QPen(QColor('#44ff88'), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(S(lx, lz), 5, 5)
        p.end()


class View3D(_Base):
    TITLE = '3D VIEW drag = orbit, wheel = zoom, double-click = next camera'

    def __init__(self):
        super().__init__()

        self.yaw, self.pitch, self.dist = 0.6, 0.35, 20.0
        self.center = (25.0, 1.5, 0.0)
        self._preset = 0
        self._manual = False
        self._drag = None

    def apply_preset(self, i):
        self._preset = i % 3
        lx, ly, lz = self.launch
        tx, ty, tz = self.target
        sep = max(2.0, math.hypot(tx - lx, tz - lz))

        if self._preset == 0:
            self.center = ((lx + tx) / 2, max(ly, ty) / 2 + 0.5, (lz + tz) / 2)
            self.yaw, self.pitch, self.dist = 0.7, 0.35, sep * 1.3 + 3
        elif self._preset == 1:
            self.center = ((lx + tx) / 2, max(ly, ty), (lz + tz) / 2)
            self.yaw, self.pitch, self.dist = math.atan2(tz - lz, tx - lx) * 0.0, 0.12, sep * 0.75 + 3
        else:
            self.center = (tx, ty, tz)
            self.yaw, self.pitch, self.dist = 0.55, 0.18, max(0.9, self.board_r * 7)

        self._manual = False
        self.update()

    def _scene_changed(self):
        if not self._manual:
            self.apply_preset(self._preset)

    def mouseDoubleClickEvent(self, _ev):
        self.apply_preset(self._preset + 1)

    def mousePressEvent(self, ev):
        self._drag = ev.position()

    def mouseReleaseEvent(self, _ev):
        self._drag = None

    def mouseMoveEvent(self, ev):
        if self._drag is None:
            return

        d = ev.position() - self._drag
        self._drag = ev.position()
        self.yaw += d.x() * 0.01
        self.pitch = max(-0.2, min(1.5, self.pitch + d.y() * 0.01))
        self._manual = True
        self.update()

    def wheelEvent(self, ev):
        self.dist = max(0.5, min(400.0, self.dist * (0.9 if ev.angleDelta().y() > 0 else 1.1)))
        self._manual = True
        self.update()

    def _proj(self, x, y, z):
        px, py, pz = x - self.center[0], y - self.center[1], z - self.center[2]
        cyw, syw = math.cos(self.yaw), math.sin(self.yaw)
        d = px * cyw + pz * syw
        u = -px * syw + pz * cyw
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        up = py * cp + d * sp
        dep = d * cp - py * sp + self.dist

        if dep < 0.15:
            return None

        f = min(self.width(), self.height()) * 1.1 / dep

        return QPointF(self.width() / 2 + u * f, self.height() / 2 + 6 - up * f)

    def _line(self, p, a, b):
        pa, pb = self._proj(*a), self._proj(*b)

        if pa is not None and pb is not None:
            p.drawLine(pa, pb)

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._frame(p)

        W, _H, D = self.world

        p.setPen(QPen(QColor('#1a1a1a'), 1))

        for gx in range(0, int(W) + 1, 5):
            self._line(p, (gx, 0, -D / 2), (gx, 0, D / 2))

        for gz in range(-int(D / 2), int(D / 2) + 1, 5):
            self._line(p, (0, 0, gz), (W, 0, gz))

        p.setPen(QPen(C_WALL_EDGE, 1))

        for wx, wy, ww, wh in self.walls:
            for z in (-D / 2, D / 2):
                for a, b in (((wx, wy), (wx + ww, wy)), ((wx + ww, wy), (wx + ww, wy + wh)),
                    ((wx + ww, wy + wh), (wx, wy + wh)), ((wx, wy + wh), (wx, wy))):
                    self._line(p, (a[0], a[1], z), (b[0], b[1], z))

            for cx_, cy_ in ((wx, wy), (wx + ww, wy), (wx + ww, wy + wh), (wx, wy + wh)):
                self._line(p, (cx_, cy_, -D / 2), (cx_, cy_, D / 2))

        tx, ty, tz = self.target
        R = self.board_r

        for k in range(10, 0, -1):
            rr = R * k / 10.0
            poly = QPolygonF()

            for i in range(36):
                a = 2 * math.pi * i / 36
                q = self._proj(tx, ty + rr * math.sin(a), tz + rr * math.cos(a))

                if q is not None:
                    poly.append(q)

            p.setPen(QPen(QColor('#552222'), 1))
            p.setBrush(QBrush(QColor('#aa1111') if k == 1 else
                (QColor('#2a0808') if k % 2 else QColor('#160404'))))
            p.drawPolygon(poly)

        lx, ly, lz = self.launch
        p.setPen(QPen(QColor('#44ff88'), 1))
        self._line(p, (lx, 0, lz), (lx, ly, lz))
        q = self._proj(lx, ly, lz)

        if q is not None:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(q, 4, 4)

        for fl in self.flights:
            col = fl['color']
            pts = fl['pts']

            p.setPen(QPen(col, 2))

            for a, b in zip(pts, pts[1:]):
                self._line(p, a[:3], b[:3])

            for pt in pts:
                if pt[4] in ('bounce', 'hit_wall', 'board'):
                    q = self._proj(*pt[:3])

                    if q is not None:
                        p.setPen(QPen(col, 1))
                        p.setBrush(QBrush(col) if pt[4] == 'board' else Qt.BrushStyle.NoBrush)
                        p.drawEllipse(q, 3.5, 3.5)

        p.end()
