import math
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSlider, QComboBox, QFrame, QSizePolicy,
    QScrollArea, QDoubleSpinBox
)
from PyQt6.QtCore import Qt, QTimer, QPointF, pyqtSignal, QThread
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont,
    QRadialGradient, QCursor
)
from theme import *
from physics import DT


class Viewport:
    MARGIN = 44

    def __init__(self, world_w, world_h, cw, ch):
        self.world_w = world_w
        self.world_h = world_h
        self.vx0 = 0.0
        self.vy0 = 0.0
        self.vw = float(world_w)
        self.vh = float(world_h)
        self._cw = cw
        self._ch = ch
        self._update()

    def _update(self):
        m = self.MARGIN
        self.sx = (self._cw - 2 * m) / self.vw
        self.sy = (self._ch - 2 * m) / self.vh

    def resize(self, cw, ch):
        self._cw, self._ch = cw, ch
        self._update()

    def to_canvas(self, wx, wy):
        m = self.MARGIN
        cx = m + (wx - self.vx0) * self.sx
        cy = self._ch - m - (wy - self.vy0) * self.sy

        return cx, cy

    def to_world(self, cx, cy):
        m = self.MARGIN
        wx = self.vx0 + (cx - m) / self.sx
        wy = self.vy0 + (self._ch - m - cy) / self.sy

        return wx, wy

    def zoom_at(self, cx, cy, factor):
        wx, wy = self.to_world(cx, cy)
        self.vw = max(1.0, min(self.world_w * 4, self.vw * factor))
        self.vh = max(0.5, min(self.world_h * 4, self.vh * factor))
        self._update()
        m = self.MARGIN
        self.vx0 = wx - (cx - m) / self.sx
        self.vy0 = wy - (self._ch - m - cy) / self.sy
        self._clamp()

    def reset_zoom(self):
        self.vx0 = 0.0
        self.vy0 = 0.0
        self.vw = float(self.world_w)
        self.vh = float(self.world_h)
        self._update()

    def pan(self, dcx, dcy):
        self.vx0 -= dcx / self.sx
        self.vy0 += dcy / self.sy
        self._clamp()

    def _clamp(self):
        pad_x = self.vw * 0.5
        pad_y = self.vh * 0.5

        self.vx0 = max(-pad_x, min(self.world_w + pad_x - self.vw, self.vx0))
        self.vy0 = max(-pad_y, min(self.world_h + pad_y - self.vh, self.vy0))

    def visible_rect(self):
        return self.vx0, self.vy0, self.vx0 + self.vw, self.vy0 + self.vh

    def zoom_level(self):
        return self.world_w / self.vw


class BallisticsCanvas(QWidget):
    wall_placed = pyqtSignal()
    launch_moved = pyqtSignal(float, float)
    target_moved = pyqtSignal(float, float)

    FRAME_MS = 16

    _NONE = 0
    _LAUNCH = 1
    _TARGET = 2
    _WALL = 3
    _PAN = 4

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.world_w = 50.0
        self.world_h = 20.0
        self.vp = Viewport(self.world_w, self.world_h, 800, 500)

        self.walls = []
        self.placing_wall = False
        self._wall_start = None
        self._mouse_pos = None

        self.trajectories = []
        self.playback_speed = 1.0

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

        self.launch_x = 2.0
        self.launch_y = 1.0
        self.target_x = 45.0
        self.target_y = 1.5
        self.board_r = 0.17

        self._drag_what = self._NONE
        self._pan_origin = None

    def set_playback_speed(self, spd):
        self.playback_speed = max(0.05, float(spd))

    def _steps_per_frame(self):
        return max(1, int((self.FRAME_MS / 1000.0) / DT * self.playback_speed))

    def _tick(self):
        n = self._steps_per_frame()

        any_active = False

        for tr in self.trajectories:
            if tr['visible'] < len(tr['points']):
                tr['visible'] = min(tr['visible'] + n, len(tr['points']))

                any_active = True

        self.update()

        if not any_active:
            self._timer.stop()

    def set_placing_wall(self, on):
        self.placing_wall = on
        self.setCursor(Qt.CursorShape.CrossCursor if on
            else Qt.CursorShape.ArrowCursor)

    def clear_walls(self):
        self.walls = []
        self.update()

    def clear_trajectories(self):
        self.trajectories = []
        self._timer.stop()
        self.update()

    def launch(self, data):
        if len(self.trajectories) >= 2:
            self.trajectories = []

        self.trajectories.append({
            'points': data['points'],
            'color': data['color'],
            'label': data['label'],
            'visible': 0
        })

        self._timer.start(self.FRAME_MS)

    def set_launch_pos(self, wx, wy):
        self.launch_x = max(0.0, min(self.world_w, wx))
        self.launch_y = max(0.0, min(self.world_h, wy))
        self.update()

    def set_board_radius(self, r):
        self.board_r = max(0.0, r)
        self.update()

    def set_target_pos(self, wx, wy):
        self.target_x = max(0.0, min(self.world_w, wx))
        self.target_y = max(0.0, min(self.world_h, wy))
        self.update()

    def _hit(self, cx, cy, wx, wy):
        hx, hy = self.vp.to_canvas(wx, wy)

        return math.sqrt((cx - hx) ** 2 + (cy - hy) ** 2) <= HANDLE_R + 4

    def mousePressEvent(self, ev):
        cx, cy = ev.position().x(), ev.position().y()
        btn = ev.button()

        if btn == Qt.MouseButton.MiddleButton:
            self._drag_what = self._PAN
            self._pan_origin = (cx, cy)
            self.setCursor(Qt.CursorShape.SizeAllCursor)

            return

        if self.placing_wall and btn == Qt.MouseButton.RightButton:
            self.set_placing_wall(False)

            return

        if self.placing_wall and btn == Qt.MouseButton.LeftButton:
            self._drag_what = self._WALL
            self._wall_start = self.vp.to_world(cx, cy)

            return

        if btn == Qt.MouseButton.LeftButton:
            if self._hit(cx, cy, self.launch_x, self.launch_y):
                self._drag_what = self._LAUNCH
                self.setCursor(Qt.CursorShape.ClosedHandCursor)

                return

            if self._hit(cx, cy, self.target_x, self.target_y):
                self._drag_what = self._TARGET
                self.setCursor(Qt.CursorShape.ClosedHandCursor)

                return

    def mouseReleaseEvent(self, ev):
        cx, cy = ev.position().x(), ev.position().y()
        btn = ev.button()

        if btn == Qt.MouseButton.MiddleButton and self._drag_what == self._PAN:
            self._drag_what = self._NONE
            self._pan_origin = None
            self.setCursor(Qt.CursorShape.ArrowCursor)

            return

        if self._drag_what == self._WALL and btn == Qt.MouseButton.LeftButton:
            if self._wall_start:
                wx2, wy2 = self.vp.to_world(cx, cy)
                wx1, wy1 = self._wall_start

                x, y = min(wx1, wx2), min(wy1, wy2)
                w, h = abs(wx2 - wx1), abs(wy2 - wy1)

                if w > 0.05 and h > 0.05:
                    self.walls.append((x, y, w, h))
                    self.wall_placed.emit()

                self._wall_start = None
                self.update()

            self._drag_what = self._NONE

            return

        if btn == Qt.MouseButton.LeftButton:
            if self._drag_what in (self._LAUNCH, self._TARGET):
                self._drag_what = self._NONE
                self.setCursor(Qt.CursorShape.ArrowCursor)

    def mouseMoveEvent(self, ev):
        cx, cy = ev.position().x(), ev.position().y()

        self._mouse_pos = (cx, cy)

        if self._drag_what == self._PAN and self._pan_origin:
            ox, oy = self._pan_origin

            self.vp.pan(cx - ox, cy - oy)
            self._pan_origin = (cx, cy)
            self.update()

            return

        if self._drag_what == self._LAUNCH:
            wx, wy = self.vp.to_world(cx, cy)

            self.launch_x = max(0.0, min(self.world_w, wx))
            self.launch_y = max(0.0, min(self.world_h, wy))
            self.launch_moved.emit(self.launch_x, self.launch_y)
            self.update()

            return

        if self._drag_what == self._TARGET:
            wx, wy = self.vp.to_world(cx, cy)

            self.target_x = max(0.0, min(self.world_w, wx))
            self.target_y = max(0.0, min(self.world_h, wy))
            self.target_moved.emit(self.target_x, self.target_y)
            self.update()

            return

        if not self.placing_wall and self._drag_what == self._NONE:
            if (self._hit(cx, cy, self.launch_x, self.launch_y) or
                self._hit(cx, cy, self.target_x, self.target_y)):
                self.setCursor(Qt.CursorShape.OpenHandCursor)

            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)

        if self.placing_wall:
            self.update()

    def wheelEvent(self, ev):
        delta = ev.angleDelta().y()
        factor = 0.85 if delta > 0 else (1.0 / 0.85)

        cx = ev.position().x()
        cy = ev.position().y()

        self.vp.zoom_at(cx, cy, factor)
        self.update()

    def reset_zoom(self):
        self.vp.reset_zoom()
        self.update()

    def resizeEvent(self, _ev):
        self.vp.resize(self.width(), self.height())

        self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)

        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        self._bg(p)
        self._grid(p)
        self._floor(p)
        self._walls_draw(p)
        self._trajs(p)
        self._launch_handle(p)
        self._target_handle(p)
        self._legend(p)
        self._wall_preview(p)
        self._ruler(p)
        self._zoom_badge(p)

        p.end()

    def _bg(self, p):
        p.fillRect(self.rect(), C_BG)
        gr = QRadialGradient(self.width() / 2, self.height() / 2,
            max(self.width(), self.height()) * 0.7)
        gr.setColorAt(0, QColor(0, 0, 0, 0))
        gr.setColorAt(1, QColor(0, 0, 0, 100))
        p.fillRect(self.rect(), QBrush(gr))

    def _grid(self, p):
        vx0, vy0, vx1, vy1 = self.vp.visible_rect()
        zoom = self.vp.zoom_level()

        if zoom >= 8:
            step = 0.5

        elif zoom >= 3:
            step = 1.0

        elif zoom >= 1.5:
            step = 2.0

        else:
            step = 5.0

        p.setPen(QPen(C_GRID_FINE if step <= 1.0 else C_GRID, 1))
        x = math.floor(vx0 / step) * step

        while x <= vx1 + step:
            cx1, cy1 = self.vp.to_canvas(x, vy0)
            cx2, cy2 = self.vp.to_canvas(x, vy1)

            p.drawLine(int(cx1), int(cy1), int(cx2), int(cy2))

            x += step

        y = math.floor(vy0 / step) * step

        while y <= vy1 + step:
            cx1, cy1 = self.vp.to_canvas(vx0, y)
            cx2, cy2 = self.vp.to_canvas(vx1, y)

            p.drawLine(int(cx1), int(cy1), int(cx2), int(cy2))

            y += step

    def _floor(self, p):
        vx0, _, vx1, _ = self.vp.visible_rect()
        cx1, cy1 = self.vp.to_canvas(vx0, 0)
        cx2, cy2 = self.vp.to_canvas(vx1, 0)
        p.setPen(QPen(C_RED_DIM, 2))
        p.drawLine(int(cx1), int(cy1), int(cx2), int(cy2))
        p.setPen(QPen(QColor('#1e0000'), 1))
        x = math.floor(vx0)

        while x <= vx1 + 2:
            fx, fy = self.vp.to_canvas(x, 0)
            p.drawLine(int(fx), int(fy), int(fx + 6), int(fy + 6))
            x += 2

    def _walls_draw(self, p):
        for (wx, wy, ww, wh) in self.walls:
            cx, cy = self.vp.to_canvas(wx, wy + wh)
            cw = ww * self.vp.sx
            ch = wh * self.vp.sy

            if cw < 1 or ch < 1:
                continue

            p.fillRect(int(cx), int(cy), int(cw), int(ch), QBrush(C_WALL))
            p.setPen(QPen(C_WALL_EDGE, 1))
            p.drawRect(int(cx), int(cy), int(cw), int(ch))
            p.setPen(QPen(QColor('#2e2e2e'), 1))

            for di in range(0, int(cw + ch), 10):
                x0 = int(cx + di)
                y0 = int(cy)
                x1 = int(cx)
                y1 = int(cy + di)
                p.drawLine(max(int(cx), x0), y0, x1, max(int(cy), y1))

    def _launch_handle(self, p):
        cx, cy = self.vp.to_canvas(self.launch_x, self.launch_y)

        col = C_LAUNCH

        p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 80), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), HANDLE_R + 5, HANDLE_R + 5)
        p.setBrush(QBrush(QColor(col.red(), col.green(), col.blue(), 40)))
        p.setPen(QPen(col, 2))
        p.drawEllipse(QPointF(cx, cy), HANDLE_R, HANDLE_R)
        p.setPen(QPen(col, 1))
        p.drawLine(int(cx - HANDLE_R - 4), int(cy), int(cx + HANDLE_R + 4), int(cy))
        p.drawLine(int(cx), int(cy - HANDLE_R - 4), int(cx), int(cy + HANDLE_R + 4))
        p.setFont(QFont('Courier New', 7))
        p.setPen(QPen(col, 1))
        p.drawText(int(cx) + HANDLE_R + 4, int(cy) - 4,
            f'LAUNCH {self.launch_x:.1f},{self.launch_y:.1f}m')

    def _target_handle(self, p):
        tx, ty = self.vp.to_canvas(self.target_x, self.target_y)

        if self.board_r > 0:
            _, top = self.vp.to_canvas(self.target_x, self.target_y + self.board_r)
            _, bot = self.vp.to_canvas(self.target_x, self.target_y - self.board_r)
            p.setPen(QPen(QColor('#ff5555'), 3))
            p.drawLine(int(tx), int(top), int(tx), int(bot))

        for r, col in [
            (28, QColor(70, 0, 0, 50)),
            (20, QColor(130, 0, 0, 70)),
            (12, QColor(190, 10, 10, 90)),
            (6, C_RED_HOT)
        ]:
            p.setPen(QPen(col, 1))
            p.setBrush(QBrush(QColor(col.red(), col.green(), col.blue(), 25)))
            p.drawEllipse(QPointF(tx, ty), r, r)

        p.setPen(QPen(C_RED, 1, Qt.PenStyle.DashLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(int(tx - 36), int(ty), int(tx + 36), int(ty))
        p.drawLine(int(tx), int(ty - 36), int(tx), int(ty + 36))
        p.setPen(QPen(QColor('#cc1a1a88'), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(tx, ty), HANDLE_R, HANDLE_R)
        p.setFont(QFont('Courier New', 7))
        p.setPen(QPen(C_RED, 1))
        p.drawText(int(tx) + HANDLE_R + 4, int(ty) - 4,
            f'TARGET {self.target_x:.1f},{self.target_y:.1f}m')

    def _trajs(self, p):
        for traj in self.trajectories:
            pts = traj['points']
            col = traj['color']
            vis = traj['visible']

            if vis < 2:
                continue

            p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 30), 6))

            px_, py_ = None, None

            for i in range(vis):
                cx, cy = self.vp.to_canvas(pts[i][0], pts[i][1])

                if px_ is not None:
                    p.drawLine(int(px_), int(py_), int(cx), int(cy))

                px_, py_ = cx, cy

            p.setPen(QPen(col, 2))

            px_, py_ = None, None

            for i in range(vis):
                cx, cy = self.vp.to_canvas(pts[i][0], pts[i][1])

                if px_ is not None:
                    p.drawLine(int(px_), int(py_), int(cx), int(cy))

                px_, py_ = cx, cy

            for i in range(vis):
                ev = pts[i][3]

                if ev in ('bounce', 'hit_wall'):
                    cx, cy = self.vp.to_canvas(pts[i][0], pts[i][1])

                    rc = C_RICOCHET if ev == 'bounce' else C_HIT

                    p.setPen(QPen(rc, 2))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawEllipse(QPointF(cx, cy), 5, 5)
                    p.setPen(QPen(rc, 1))
                    p.drawEllipse(QPointF(cx, cy), 9, 9)

            if vis > 0:
                cx, cy = self.vp.to_canvas(pts[vis-1][0], pts[vis-1][1])

                p.setBrush(QBrush(col))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(cx, cy), 4, 4)

    def _legend(self, p):
        p.setFont(QFont('Courier New', 8))

        fy = 14

        for traj in self.trajectories:
            if traj['visible'] < 2:
                continue

            col = traj['color']

            p.setPen(QPen(col, 2))
            p.drawLine(12, fy + 5, 36, fy + 5)
            p.setPen(QPen(C_TEXT, 1))
            p.drawText(42, fy + 9, traj['label'])
            fy += 18

    def _wall_preview(self, p):
        if not (self.placing_wall and self._wall_start and self._mouse_pos):
            return

        cx1, cy1 = self.vp.to_canvas(*self._wall_start)
        cx2, cy2 = self._mouse_pos

        p.setPen(QPen(QColor('#ffffff44'), 1, Qt.PenStyle.DashLine))
        p.setBrush(QBrush(QColor('#ffffff0d')))

        x = min(int(cx1), int(cx2))
        y = min(int(cy1), int(cy2))

        p.drawRect(x, y, abs(int(cx2) - int(cx1)), abs(int(cy2) - int(cy1)))

    def _ruler(self, p):
        zoom = self.vp.zoom_level()

        if zoom >= 8:
            step = 0.5

        elif zoom >= 3:
            step = 1.0

        elif zoom >= 1.5:
            step = 2.0

        else:
            step = 5.0

        vx0, vy0, vx1, vy1 = self.vp.visible_rect()

        p.setFont(QFont('Courier New', 7))
        p.setPen(QPen(C_TEXT_DIM, 1))
        x = math.ceil(vx0 / step) * step

        while x <= vx1:
            cx, cy = self.vp.to_canvas(x, 0)
            label = f'{x:.0f}m' if step >= 1 else f'{x:.1f}m'
            p.drawText(int(cx) - 8, int(cy) + 14, label)

            x += step

        y = math.ceil(vy0 / step) * step

        while y <= vy1:
            cx, cy = self.vp.to_canvas(0, y)
            label = f'{y:.0f}m' if step >= 1 else f'{y:.1f}m'
            p.drawText(4, int(cy) + 4, label)

            y += step

    def _zoom_badge(self, p):
        zoom = self.vp.zoom_level()

        txt = f'x{zoom:.1f} {self.vp.vw:.1f}m wide'

        p.setFont(QFont('Courier New', 8))
        p.setPen(QPen(QColor('#333333'), 1))
        p.drawText(self.width() - 120, self.height() - 8, txt)
