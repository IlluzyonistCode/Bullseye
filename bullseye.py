import json
import sys
import threading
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
from PyQt6.QtWidgets import QFileDialog
from physics import (simulate3d, side_points, auto_aim_keep_speed, Cancelled,
    WORLD_D)
from analysis import (Ctx, ring_score, stick_check, rotation_hint,
    coach, scatter)
from views import View3D, TopView, TargetView
from canvas import BallisticsCanvas
from panel import ControlPanel


class TitleBar(QWidget):
    def __init__(self, win):
        super().__init__(win)

        self._win = win
        self._drag = None
        self.setFixedHeight(36)
        self.setStyleSheet('background:#090909;border-bottom:1px solid #250000;')

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 4, 0)
        lay.setSpacing(0)
        dot = QLabel('\u25ce')
        dot.setFixedWidth(20)
        dot.setStyleSheet('color:#771111;font-size:11px;padding-right:6px;')
        lay.addWidget(dot)
        title = QLabel('BULLSEYE \u00b7 THROWING TRAINER')
        title.setStyleSheet(
            'color:#771111;font-family:Courier New;font-size:10px;'
            'font-weight:bold;letter-spacing:3px;'
        )
        lay.addWidget(title)
        lay.addStretch()

        for sym, slot in [('\u2014', win.showMinimized),
            ('\u25a1', self._toggle_max),
            ('\u2715', win.close)]:
            b = QPushButton(sym)
            b.setFixedSize(28, 28)
            b.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            b.setStyleSheet('''
                QPushButton{background:transparent;color:#3e3e3e;
                    border:none;font-size:11px;font-family:Courier New;}
                QPushButton:hover{background:#220000;color:#dd2222;}
            ''')
            b.clicked.connect(slot)
            lay.addWidget(b)

    def _toggle_max(self):
        w = self._win

        w.showNormal() if w.isMaximized() else w.showMaximized()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._drag = ev.globalPosition().toPoint() - self._win.frameGeometry().topLeft()

    def mouseMoveEvent(self, ev):
        if self._drag and ev.buttons() == Qt.MouseButton.LeftButton:
            self._win.move(ev.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, _ev):
        self._drag = None


class Worker(QThread):
    progress = pyqtSignal(int)
    finished_with = pyqtSignal(object, bool)

    def __init__(self, fn, parent=None):
        super().__init__(parent)

        self._fn = fn
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def run(self):
        try:
            self.finished_with.emit(self._fn(self.progress.emit, self._cancel.is_set), False)
        except Cancelled:
            self.finished_with.emit(None, True)
        except Exception as exc:
            self.finished_with.emit(exc, False)


class BullseyeApp(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle('Bullseye')
        self.setMinimumSize(1000, 640)
        self.resize(1360, 820)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setStyleSheet('QWidget{background:#0a0a0a;color:#cccccc;}')

        self._worker = None
        self._kind = None
        self.session = []
        self.flights = []

        self._build()
        self._sync_scene()

    def _build(self):
        root = QWidget()

        self.setCentralWidget(root)

        vlay = QVBoxLayout(root)
        vlay.setContentsMargins(0, 0, 0, 0)
        vlay.setSpacing(0)
        vlay.addWidget(TitleBar(self))

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self.panel = ControlPanel()
        pn = self.panel
        pn.launch_requested.connect(self._launch)
        pn.compare_requested.connect(self._compare)
        pn.clear_requested.connect(self._clear)
        pn.wall_mode_toggled.connect(self._wall_mode)
        pn.clear_walls_req.connect(self._clear_walls)
        pn.speed_changed.connect(self._set_speed)
        pn.zoom_reset_req.connect(self._zoom_reset)
        pn.launch_pos_changed.connect(self._panel_launch_moved)
        pn.target_pos_changed.connect(self._panel_target_moved)
        pn.aim_requested.connect(self._auto_aim)
        pn.scatter_requested.connect(self._scatter)
        pn.coach_requested.connect(self._coach)
        pn.scene_changed.connect(self._sync_scene)
        pn.session_clear_requested.connect(self._session_clear)
        pn.save_requested.connect(self._save)
        pn.load_requested.connect(self._load)

        div = QFrame()
        div.setFixedWidth(1)
        div.setStyleSheet('background:#280000;')

        self.canvas = BallisticsCanvas()
        self.canvas.wall_placed.connect(lambda: self.panel.btn_wall.setChecked(False))
        self.canvas.wall_placed.connect(self._sync_scene)
        self.canvas.launch_moved.connect(self.panel.sync_launch)
        self.canvas.target_moved.connect(self.panel.sync_target)
        self.canvas.launch_moved.connect(lambda *_: self._sync_scene())
        self.canvas.target_moved.connect(lambda *_: self._sync_scene())

        self.view3d = View3D()
        self.topview = TopView()
        self.targetview = TargetView()

        views = QHBoxLayout()
        views.setContentsMargins(0, 0, 0, 0)
        views.setSpacing(1)
        views.addWidget(self.view3d, 3)
        views.addWidget(self.topview, 3)
        views.addWidget(self.targetview, 2)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(1)
        right.addWidget(self.canvas, 5)
        right.addLayout(views, 3)

        body.addWidget(self.panel)
        body.addWidget(div)
        body.addLayout(right, 1)
        vlay.addLayout(body, 1)

        status = QLabel(
            ' side view: scroll = zoom, MMB = pan, drag handles | '
            '3D view: drag = orbit, wheel = zoom, double-click = camera | '
            'PLACE WALL: LMB drag = draw, RMB = cancel'
        )
        status.setFixedHeight(18)
        status.setStyleSheet(
            'background:#080808;color:#272727;font-family:Courier New;'
            'font-size:7px;border-top:1px solid #1a0000;padding-left:6px;'
        )
        vlay.addWidget(status)

    def _world(self):
        return (self.canvas.world_w, self.canvas.world_h, WORLD_D)

    def _sync_scene(self):
        p = self.panel._params()
        launch = (p['launch_x'], p['launch_y'], p['launch_z'])
        target = (p['target_x'], p['target_y'], p['target_z'])

        self.canvas.set_launch_pos(launch[0], launch[1])
        self.canvas.set_target_pos(target[0], target[1])
        self.canvas.set_board_radius(p['board_r'])

        for v in (self.view3d, self.topview, self.targetview):
            v.set_scene(self._world(), self.canvas.walls, launch, target, p['board_r'])

    def _ctx(self, p):
        return Ctx(p['obj'], (0.0, p['spin_y'], p['spin']),
            (p['launch_x'], p['launch_y'], p['launch_z']),
            (p['target_x'], p['target_y'], p['target_z']),
            p['phi0'], self.canvas.walls, self._world(),
            p['bounces'], p['board_r'])

    def _simulate(self, p):
        c = self._ctx(p)

        return simulate3d(p['obj'], p['v0'], p['angle'], p['az'], c.spin,
            c.launch, c.walls, c.world, p['bounces'],
            target=c.target, board_r=c.board_r, phi0=p['phi0'])

    def _label_for(self, p, suffix=''):
        extra = ''

        if abs(p['spin']) > 50:
            extra += f''' flip{p['spin']:+d}'''

        if abs(p['spin_y']) > 50:
            extra += f''' side{p['spin_y']:+d}'''

        return (f'''{p['name']} {p['v0']:.1f} m/s el{p['angle']:.1f} '''
            f'''az{p['az']:+.1f}{extra}{suffix}''')

    def _show(self, fl, color, label, replace=True):
        if replace:
            self.canvas.clear_trajectories()
            self.flights = []

        self.canvas.launch({'points': side_points(fl), 'color': color, 'label': label})
        self.flights = (self.flights + [{'pts': fl.pts, 'color': color, 'label': label}])[-2:]
        self.view3d.set_flights(self.flights)
        self.topview.set_flights(self.flights)

    def _describe(self, p, fl):
        pl = fl.plane
        obj = p['obj']

        if pl is None:
            return 'Board: not reached', None

        sc = ring_score(pl['dist'], p['board_r'])
        lines = []

        if sc:
            lines.append(f'''Board: ring {sc} ({pl['dist'] * 100:.1f} cm off)''')
        else:
            lines.append(
                f'''MISS: {abs(pl['dz']) * 100:.0f} cm {'right' if pl['dz'] > 0 else 'left'}, '''
                f'''{abs(pl['dy']) * 100:.0f} cm {'high' if pl['dy'] > 0 else 'low'}''')

        st = stick_check(obj, pl)

        if st is not None:
            if st['stuck']:
                lines.append(f'''Stick: YES (angle {st['err']:+.0f}\u00b0)''')
            elif st['reason'] == 'speed':
                lines.append(f'''Stick: NO, too slow ({st['speed']:.1f} m/s)''')
            else:
                lines.append(f'''Stick: NO, {abs(st['err']):.0f}\u00b0 off''')

        if st is not None and not st['stuck'] and st['reason'] == 'angle':
            h = rotation_hint(obj, pl, p['spin'])

            if h is not None:
                d, per = h
                lines.append(f'''Hint: step {'back' if d > 0 else 'closer'} ~{abs(d):.2f} m '''
                    f'(1 turn = {per:.2f} m)')

        entry = {'dz': pl['dz'], 'dy': pl['dy'], 'score': sc}

        return '\n'.join(lines), entry

    def _session_text(self):
        if not self.session:
            return 'no throws yet'

        sc = [e['score'] for e in self.session]

        return (f'{len(sc)} throws \u00b7 total {sum(sc)} \u00b7 avg {sum(sc) / len(sc):.1f} '
            f'\u00b7 best {max(sc)}\nlast: ' + ' '.join(str(x) for x in sc[-8:]))

    def _refresh_session(self):
        self.panel.set_session(self._session_text())
        self.targetview.set_hits(self.session[-30:])

    def _launch(self, p):
        fl = self._simulate(p)

        self._show(fl, QColor(p['obj']['color']), self._label_for(p))

        extra, entry = self._describe(p, fl)

        if entry is not None:
            self.session.append(entry)
            self._refresh_session()

        self.panel.update_stats(fl.pts, p['name'], extra)

    def _compare(self, p):
        fl = self._simulate(p)

        self._show(fl, C_TRAJ_2, self._label_for(p, ' [B]'), replace=False)

    def _busy_or_cancel(self, kind):
        if self._worker is None:
            return False

        if self._kind == kind:
            self._worker.cancel()

        return True

    def _start(self, kind, fn, on_progress, on_done):
        w = Worker(fn, self)

        w.progress.connect(on_progress)
        w.finished_with.connect(on_done)
        w.finished.connect(w.deleteLater)

        self._worker, self._kind = w, kind
        w.start()

    def _job_done(self, res):
        self._worker = None
        self._kind = None

        if isinstance(res, Exception):
            print(f'[BULLSEYE] background job failed: {res!r}', file=sys.stderr)

            return None

        return res

    def _auto_aim(self, p):
        if self._busy_or_cancel('aim'):
            return

        c = self._ctx(p)
        self.panel.set_aim_busy(True)

        self._start(
            'aim',
            lambda prog, can: auto_aim_keep_speed(
                c.obj, c.launch, c.target, c.spin, c.phi0, c.walls, c.world,
                c.max_bounces, c.board_r, v_pref=p['v0'], progress=prog, cancel=can),
            self.panel.set_aim_progress,
            lambda res, cancelled: self._aim_done(p, res, cancelled))

    def _aim_done(self, p, result, cancelled):
        result = self._job_done(result)
        self.panel.set_aim_busy(False)
        self.panel.apply_aim_result(result, cancelled)

        if not result:
            return

        fl = result['flight']

        self._show(fl, QColor('#ffcc44'),
            f'''AUTO {p['name']} {result['v0']:.1f} m/s '''
            f'''el{result['el']:.1f} az{result['az']:+.1f}''')

        extra, _ = self._describe(self.panel._params(), fl)
        self.panel.update_stats(fl.pts, p['name'], extra)

    def _scatter(self, p):
        if self._busy_or_cancel('scatter'):
            return

        c = self._ctx(p)
        self.panel.set_scatter_busy(True)

        self._start(
            'scatter',
            lambda prog, can: scatter(c, p['v0'], p['angle'], p['az'], p['sig_v'],
                p['sig_el'], p['sig_az'], 200,
                progress=prog, cancel=can),
            self.panel.set_scatter_progress,
            self._scatter_done)

    def _scatter_done(self, res, cancelled):
        res = self._job_done(res)
        self.panel.set_scatter_busy(False)

        if cancelled or res is None:
            self.panel.show_scatter('cancelled' if cancelled else 'simulation failed')

            return

        self.targetview.set_cloud([(dz, dy) for dz, dy, _ in res['shots']])
        parts = res['parts_cm']
        worst = max(parts, key=parts.get)

        self.panel.show_scatter(
            f'''avg score {res['mean_score']:.1f} \u00b7 on board {res['p_board'] * 100:.0f}%\n'''
            f'''bullseye {res['p_bull'] * 100:.1f}% \u00b7 ring 8+ {res['p_inner'] * 100:.0f}%\n'''
            f'''spread {res['spread_cm']:.1f} cm\n'''
            f'''by source: speed {parts['speed']:.1f}, elev {parts['elevation']:.1f}, '''
            f'''azim {parts['azimuth']:.1f} cm\n'''
            f'\u2192 practise {worst} first')

    def _coach(self, p):
        c = self._ctx(p)
        res = coach(c, p['v0'], p['angle'], p['az'], p['err_up'], p['err_right'])

        self.targetview.coach = (p['err_right'], p['err_up'])
        self.targetview.update()

        if res is None:
            self.panel.show_coach('this throw never reaches the board plane', None)

            return

        if abs(p['err_up']) < 1e-4 and abs(p['err_right']) < 1e-4:
            self.panel.show_coach('enter where you hit first', None)

            return

        lines = [
            f'''elevation {res['d_el']:+.2f}\u00b0 ({'higher' if res['d_el'] > 0 else 'lower'})''',
            f'''azimuth {res['d_az']:+.2f}\u00b0 ({'more right' if res['d_az'] > 0 else 'more left'})''',
        ]

        if res['d_v'] is not None and abs(p['err_up']) > 1e-4:
            lines.append(f'''or height via speed: {res['d_v']:+.2f} m/s''')

        self.panel.show_coach('\n'.join(lines), res)

    def _session_clear(self):
        self.session = []
        self.targetview.set_cloud([])
        self.targetview.coach = None
        self._refresh_session()

    def _save(self):
        path, _ = QFileDialog.getSaveFileName(self, 'Save scenario', 'scenario.json',
            'JSON (*.json)')

        if not path:
            return

        data = {'version': 1, 'params': self.panel.get_state(),
            'walls': [list(w) for w in self.canvas.walls],
            'session': self.session}

        with open(path, 'w', encoding='utf-8') as fh:
            json.dump(data, fh, indent=2)

    def _load(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Load scenario', '', 'JSON (*.json)')

        if not path:
            return

        try:
            with open(path, encoding='utf-8') as fh:
                data = json.load(fh)

            self.panel.set_state(data['params'])
            self.canvas.walls = [tuple(w) for w in data.get('walls', [])]
            self.session = list(data.get('session', []))
        except (OSError, ValueError, KeyError) as exc:
            print(f'[BULLSEYE] cannot load {path}: {exc}', file=sys.stderr)

            return

        self.canvas.update()
        self._sync_scene()
        self._refresh_session()

    def closeEvent(self, ev):
        if self._worker is not None:
            self._worker.cancel()
            self._worker.wait(3000)

        super().closeEvent(ev)

    def _clear(self):
        self.canvas.clear_trajectories()
        self.flights = []
        self.view3d.set_flights([])
        self.topview.set_flights([])
        self.panel.lbl_stats.setText('Range: \u2014\nPeak: \u2014\nTime: \u2014')

    def _wall_mode(self, on):
        self.canvas.set_placing_wall(on)

    def _clear_walls(self):
        self.canvas.clear_walls()
        self.panel.btn_wall.setChecked(False)
        self.canvas.set_placing_wall(False)
        self._sync_scene()

    def _set_speed(self, spd):
        self.canvas.set_playback_speed(spd)

    def _zoom_reset(self):
        self.canvas.reset_zoom()

    def _panel_launch_moved(self, wx, wy):
        self.canvas.set_launch_pos(wx, wy)
        self._sync_scene()

    def _panel_target_moved(self, wx, wy):
        self.canvas.set_target_pos(wx, wy)
        self._sync_scene()


def main():
    try:
        app = QApplication.instance() or QApplication(sys.argv)
        app.setApplicationName('Bullseye')
        win = BullseyeApp()
        win.show()
        sys.exit(app.exec())
    except Exception as exc:
        print(f'[BULLSEYE] startup error: {exc}', file=sys.stderr)
        print('Ensure PyQt6 is installed: pip install PyQt6', file=sys.stderr)

        sys.exit(1)


if __name__ == '__main__':
    main()
