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
from widgets import *
from widgets import _lbl, _sep, _section, _slider, _val, _row, _spinbox
from physics import OBJECTS, trajectory_stats


class ControlPanel(QWidget):
    launch_requested = pyqtSignal(dict)
    compare_requested = pyqtSignal(dict)
    clear_requested = pyqtSignal()
    wall_mode_toggled = pyqtSignal(bool)
    clear_walls_req = pyqtSignal()
    speed_changed = pyqtSignal(float)
    zoom_reset_req = pyqtSignal()
    launch_pos_changed = pyqtSignal(float, float)
    target_pos_changed = pyqtSignal(float, float)
    aim_requested = pyqtSignal(dict)
    scatter_requested = pyqtSignal(dict)
    coach_requested = pyqtSignal(dict)
    scene_changed = pyqtSignal()
    session_clear_requested = pyqtSignal()
    save_requested = pyqtSignal()
    load_requested = pyqtSignal()

    def __init__(self):
        super().__init__()

        self.setFixedWidth(252)
        self.setStyleSheet('background:#0f0f0f;')

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet('''
            QScrollArea{border:none;background:#0f0f0f;}
            QScrollBar:vertical{background:#0f0f0f;width:4px;border:none;}
            QScrollBar::handle:vertical{background:#2e0000;border-radius:2px;min-height:18px;}
            QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}
        ''')
        inner = QWidget()
        inner.setStyleSheet('background:#0f0f0f;')
        L = QVBoxLayout(inner)
        L.setContentsMargins(10, 10, 10, 14)
        L.setSpacing(3)

        self._build(L)

        scroll.setWidget(inner)
        outer.addWidget(scroll)

    def _coord_row(self, label_x, label_y, spin_x, spin_y):
        r = QHBoxLayout()
        r.setSpacing(4)
        r.setContentsMargins(0, 0, 0, 0)
        lx = QLabel(label_x)
        lx.setFixedWidth(12)
        lx.setStyleSheet('color:#555555;font-family:Courier New;font-size:8px;')
        ly = QLabel(label_y)
        ly.setFixedWidth(12)
        ly.setStyleSheet('color:#555555;font-family:Courier New;font-size:8px;')
        r.addWidget(lx)
        r.addWidget(spin_x)
        r.addSpacing(6)
        r.addWidget(ly)
        r.addWidget(spin_y)

        return r

    def _build(self, L):
        logo = QLabel('BULLSEYE')
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setFixedHeight(30)
        logo.setStyleSheet(
            'color:#bb1111;font-family:Courier New;font-size:17px;'
            'font-weight:bold;letter-spacing:5px;'
        )
        L.addWidget(logo)
        sub = _lbl('THROWING TRAINER v3.1', 7, '#2e2e2e', letter_spacing=1)
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        L.addWidget(sub)
        L.addSpacing(4)
        L.addWidget(_sep())

        L.addWidget(_section('PROJECTILE'))

        self.combo = StyledCombo()

        for name in OBJECTS:
            self.combo.addItem(f'''[{OBJECTS[name]['icon']}] {name}''')

        self.combo.currentIndexChanged.connect(self._on_obj)

        L.addWidget(self.combo)

        self.lbl_info = _lbl('', 8, '#3e3e3e')
        self.lbl_info.setWordWrap(True)

        L.addWidget(self.lbl_info)

        L.addWidget(_section('RELEASE SPEED'))

        self.val_v = _val('10.0 m/s', 62)
        self.sld_v = _slider(5, 200, 100, self._on_speed_v0)

        L.addLayout(_row(self.sld_v, self.val_v))
        L.addWidget(_lbl('how fast the object leaves your hand', 7, '#333333'))

        L.addWidget(_section('ELEVATION'))

        self.val_a = _val('35.0\u00b0')
        self.sld_a = _slider(0, 900, 350, lambda v: self.val_a.setText(f'{v / 10:.1f}\u00b0'))

        L.addLayout(_row(self.sld_a, self.val_a))

        L.addWidget(_section('AZIMUTH'))

        self.val_az = _val('+0.0\u00b0')
        self.sld_az = _slider(-300, 300, 0, lambda v: self.val_az.setText(f'{v / 10:+.1f}\u00b0'))

        L.addLayout(_row(self.sld_az, self.val_az))
        L.addWidget(_lbl('+ aims to the right of the launch\u2192target line', 7, '#333333'))

        L.addWidget(_section('FLIP / BACKSPIN (rpm)'))

        self.val_s = _val('0')
        self.sld_s = _slider(-3000, 3000, 0, lambda v: self.val_s.setText(f'{v:+d}'))

        L.addLayout(_row(self.sld_s, self.val_s))
        L.addWidget(_lbl('+ backspin (lift) \u00b7 \u2212 forward flip (knife, axe)', 7, '#333333'))

        L.addWidget(_section('SIDE SPIN (rpm)'))

        self.val_sy = _val('0')
        self.sld_sy = _slider(-3000, 3000, 0, lambda v: self.val_sy.setText(f'{v:+d}'))

        L.addLayout(_row(self.sld_sy, self.val_sy))
        L.addWidget(_lbl('+ curves left \u00b7 \u2212 curves right', 7, '#333333'))

        L.addWidget(_section('BLADE ANGLE AT RELEASE'))

        self.val_phi = _val('0\u00b0')
        self.sld_phi = _slider(-180, 180, 0, lambda v: self.val_phi.setText(f'{v}\u00b0'))

        L.addLayout(_row(self.sld_phi, self.val_phi))
        L.addWidget(_lbl('0 = tip forward \u00b7 knife / axe only', 7, '#333333'))

        L.addWidget(_section('MAX BOUNCES'))

        self.val_b = _val('3')
        self.sld_b = _slider(0, 10, 3, lambda v: self.val_b.setText(str(v)))

        L.addLayout(_row(self.sld_b, self.val_b))

        L.addSpacing(4)
        L.addWidget(_sep())

        L.addWidget(_section('LAUNCH POINT'))

        self.spn_lx = _spinbox(0, 50, 2.0)
        self.spn_ly = _spinbox(0, 20, 1.5)
        self.spn_lz = _spinbox(-10, 10, 0.0)
        self.spn_lx.valueChanged.connect(self._on_launch_coord)
        self.spn_ly.valueChanged.connect(self._on_launch_coord)
        self.spn_lz.valueChanged.connect(lambda _v: self.scene_changed.emit())

        L.addLayout(self._coord_row('X', 'Y', self.spn_lx, self.spn_ly))
        L.addLayout(self._coord_row('Z', '', self.spn_lz, QLabel('')))
        L.addWidget(_lbl('drag \u25cb green handle on canvas \u00b7 Z + right', 7, '#333333'))

        L.addWidget(_section('TARGET BOARD'))

        self.spn_tx = _spinbox(0, 50, 6.0)
        self.spn_ty = _spinbox(0, 20, 1.5)
        self.spn_tz = _spinbox(-10, 10, 0.0)
        self.spn_rad = _spinbox(2, 100, 17.0)
        self.spn_tx.valueChanged.connect(self._on_target_coord)
        self.spn_ty.valueChanged.connect(self._on_target_coord)
        self.spn_tz.valueChanged.connect(lambda _v: self.scene_changed.emit())
        self.spn_rad.valueChanged.connect(lambda _v: self.scene_changed.emit())

        L.addLayout(self._coord_row('X', 'Y', self.spn_tx, self.spn_ty))
        L.addLayout(self._coord_row('Z', 'R', self.spn_tz, self.spn_rad))
        L.addWidget(_lbl('R = board radius in cm \u00b7 10 rings', 7, '#333333'))

        L.addSpacing(4)
        L.addWidget(_sep())

        L.addWidget(_section('PLAYBACK SPEED'))

        self.val_spd = _val('1.00x')
        self.sld_spd = _slider(5, 500, 100, self._on_speed)

        L.addLayout(_row(self.sld_spd, self.val_spd))
        L.addWidget(_lbl('<1.0 slow-mo | 1.0 real | >1.0 fast', 7, '#333333'))

        L.addSpacing(4)
        L.addWidget(_sep())

        L.addWidget(_section('VIEW'))
        row_z = QHBoxLayout()
        row_z.setSpacing(4)
        row_z.setContentsMargins(0, 0, 0, 0)

        self.btn_zoom_reset = GhostButton('\u2715 RESET ZOOM')
        self.btn_zoom_reset.clicked.connect(self.zoom_reset_req)

        row_z.addWidget(self.btn_zoom_reset)

        L.addLayout(row_z)
        L.addWidget(_lbl('scroll wheel = zoom | MMB drag = pan', 7, '#333333'))

        L.addSpacing(4)
        L.addWidget(_sep())
        L.addSpacing(2)

        self.btn_throw = RedButton('\u25b6 THROW', 38)
        self.btn_throw.clicked.connect(lambda: self.launch_requested.emit(self._params()))

        L.addWidget(self.btn_throw)
        L.addSpacing(2)

        self.btn_aim = QPushButton('\u25ce AUTO-AIM')
        self.btn_aim.setFixedHeight(34)
        self.btn_aim.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_aim.setStyleSheet('''
            QPushButton{
                background:#2a1e00;color:#e8a020;border:1px solid #6a4800;
                border-radius:2px;font-family:Courier New;font-size:10px;
                font-weight:bold;letter-spacing:2px;}
            QPushButton:hover{background:#3a2a00;border-color:#aa7000;color:#ffcc44;}
            QPushButton:pressed{background:#1a1200;}
        ''')
        self.btn_aim.clicked.connect(lambda: self.aim_requested.emit(self._params()))

        L.addWidget(self.btn_aim)

        self.lbl_aim = QLabel('')
        self.lbl_aim.setWordWrap(True)
        self.lbl_aim.setStyleSheet(
            'color:#7a6000;font-family:Courier New;font-size:8px;'
            'padding:2px 0;line-height:140%;'
        )

        L.addWidget(self.lbl_aim)

        L.addSpacing(2)

        self.btn_compare = GhostButton('+ ADD COMPARISON')
        self.btn_compare.clicked.connect(lambda: self.compare_requested.emit(self._params()))

        L.addWidget(self.btn_compare)

        self.btn_clear = GhostButton('\u2715 CLEAR TRAJECTORIES')
        self.btn_clear.clicked.connect(self.clear_requested)

        L.addWidget(self.btn_clear)

        L.addSpacing(3)
        L.addWidget(_sep())

        L.addWidget(_section('OBSTACLES'))

        self.btn_wall = GhostButton('\u25a0 PLACE WALL')
        self.btn_wall.setCheckable(True)
        self.btn_wall.clicked.connect(
            lambda checked: self.wall_mode_toggled.emit(checked))

        L.addWidget(self.btn_wall)

        self.btn_clrwall = GhostButton('\u2715 REMOVE ALL WALLS')
        self.btn_clrwall.clicked.connect(self.clear_walls_req)

        L.addWidget(self.btn_clrwall)

        L.addSpacing(3)
        L.addWidget(_sep())

        L.addWidget(_section('SESSION'))

        self.lbl_session = QLabel('no throws yet')
        self.lbl_session.setWordWrap(True)
        self.lbl_session.setStyleSheet(
            'color:#6e8e6e;font-family:Courier New;font-size:9px;padding:2px 0;')

        L.addWidget(self.lbl_session)

        self.btn_sess_clear = GhostButton('\u2715 CLEAR SESSION')
        self.btn_sess_clear.clicked.connect(self.session_clear_requested)

        L.addWidget(self.btn_sess_clear)

        row = QHBoxLayout()
        row.setSpacing(4)
        self.btn_save = GhostButton('SAVE')
        self.btn_load = GhostButton('LOAD')
        self.btn_save.clicked.connect(self.save_requested)
        self.btn_load.clicked.connect(self.load_requested)
        row.addWidget(self.btn_save)
        row.addWidget(self.btn_load)

        L.addLayout(row)
        L.addSpacing(3)
        L.addWidget(_sep())

        L.addWidget(_section('YOUR CONSISTENCY'))
        L.addWidget(_lbl('typical error of your own throw (1\u03c3):', 7, '#333333'))

        self.spn_sv = _spinbox(0, 5, 0.4)
        self.spn_sel = _spinbox(0, 5, 0.6)
        self.spn_saz = _spinbox(0, 5, 0.6)

        L.addLayout(self._coord_row('v', '\u2191', self.spn_sv, self.spn_sel))
        L.addLayout(self._coord_row('\u2192', '', self.spn_saz, QLabel('')))
        L.addWidget(_lbl('v = speed m/s \u00b7 \u2191 elevation\u00b0 \u00b7 \u2192 azimuth\u00b0', 7, '#333333'))

        self.btn_scatter = GhostButton('\u2237 SIMULATE 200 THROWS')
        self.btn_scatter.clicked.connect(lambda: self.scatter_requested.emit(self._params()))

        L.addWidget(self.btn_scatter)

        self.lbl_scatter = QLabel('')
        self.lbl_scatter.setWordWrap(True)
        self.lbl_scatter.setStyleSheet(
            'color:#aa8844;font-family:Courier New;font-size:8px;padding:2px 0;')

        L.addWidget(self.lbl_scatter)
        L.addSpacing(3)
        L.addWidget(_sep())

        L.addWidget(_section('COACH'))
        L.addWidget(_lbl('where did your last throw hit? (cm from centre)', 7, '#333333'))

        self.spn_er = _spinbox(-300, 300, 0.0)
        self.spn_eu = _spinbox(-300, 300, 0.0)

        L.addLayout(self._coord_row('\u2192', '\u2191', self.spn_er, self.spn_eu))
        L.addWidget(_lbl('\u2192 right (+) / left (\u2212) \u00b7 \u2191 high (+) / low (\u2212)', 7, '#333333'))

        self.btn_coach = GhostButton('\u2316 HOW DO I FIX IT?')
        self.btn_coach.clicked.connect(lambda: self.coach_requested.emit(self._params()))

        L.addWidget(self.btn_coach)

        self.lbl_coach = QLabel('')
        self.lbl_coach.setWordWrap(True)
        self.lbl_coach.setStyleSheet(
            'color:#44cc88;font-family:Courier New;font-size:8px;padding:2px 0;')

        L.addWidget(self.lbl_coach)

        self.btn_apply = GhostButton('\u2713 APPLY CORRECTION')
        self.btn_apply.setVisible(False)
        self.btn_apply.clicked.connect(self._apply_coach)

        L.addWidget(self.btn_apply)
        self._coach_result = None

        L.addSpacing(3)
        L.addWidget(_sep())

        L.addWidget(_section('LAST THROW'))

        self.lbl_stats = QLabel('Range: \u2014\nPeak: \u2014\nTime: \u2014')
        self.lbl_stats.setStyleSheet(
            'color:#6e2222;font-family:Courier New;font-size:9px;'
            'line-height:150%;padding:2px 0;'
        )

        L.addWidget(self.lbl_stats)

        L.addSpacing(6)
        L.addStretch()

        self._on_obj(0)

    def _current(self):
        name = list(OBJECTS.keys())[self.combo.currentIndex()]

        return name, OBJECTS[name]

    def _on_obj(self, idx):
        name, obj = self._current()

        self.lbl_info.setText(
            f'''mass {obj['mass']*1000:.1f}g Cd {obj['cd']} e {obj['restitution']}'''
        )

        vmax = int(round(obj['v0_max'] * 10))
        cur = self.sld_v.value()

        self.sld_v.blockSignals(True)
        self.sld_v.setRange(5, vmax)
        self.sld_v.setValue(min(cur, vmax) if cur != 100 else min(100, vmax))
        self.sld_v.blockSignals(False)
        self._on_speed_v0(self.sld_v.value())
        self.sld_phi.setEnabled(obj.get('stick') == 'rotating')

    def _on_speed_v0(self, raw):
        self.val_v.setText(f'{raw / 10.0:.1f} m/s')

    def _on_speed(self, raw):
        spd = raw / 100.0

        self.val_spd.setText(f'{spd:.2f}x')
        self.speed_changed.emit(spd)

    def _on_launch_coord(self):
        self.launch_pos_changed.emit(self.spn_lx.value(), self.spn_ly.value())

    def _on_target_coord(self):
        self.target_pos_changed.emit(self.spn_tx.value(), self.spn_ty.value())

    def _params(self):
        name, obj = self._current()

        return {
            'name': name, 'obj': obj,
            'v0': self.sld_v.value() / 10.0,
            'angle': self.sld_a.value() / 10.0,
            'az': self.sld_az.value() / 10.0,
            'spin': self.sld_s.value(),
            'spin_y': self.sld_sy.value(),
            'phi0': float(self.sld_phi.value()),
            'bounces': self.sld_b.value(),
            'launch_x': self.spn_lx.value(),
            'launch_y': self.spn_ly.value(),
            'launch_z': self.spn_lz.value(),
            'target_x': self.spn_tx.value(),
            'target_y': self.spn_ty.value(),
            'target_z': self.spn_tz.value(),
            'board_r': self.spn_rad.value() / 100.0,
            'sig_v': self.spn_sv.value(),
            'sig_el': self.spn_sel.value(),
            'sig_az': self.spn_saz.value(),
            'err_right': self.spn_er.value() / 100.0,
            'err_up': self.spn_eu.value() / 100.0,
        }

    def get_state(self):
        p = self._params()
        p.pop('obj')

        return p

    def set_state(self, d):
        names = list(OBJECTS.keys())

        if d.get('name') in names:
            self.combo.setCurrentIndex(names.index(d['name']))

        def put(w, key, scale=1.0):
            if key in d:
                w.setValue(int(round(d[key] * scale)) if isinstance(w, QSlider) else d[key])

        put(self.sld_v, 'v0', 10)
        put(self.sld_a, 'angle', 10)
        put(self.sld_az, 'az', 10)
        put(self.sld_s, 'spin')
        put(self.sld_sy, 'spin_y')
        put(self.sld_phi, 'phi0')
        put(self.sld_b, 'bounces')

        for key, w in (('launch_x', self.spn_lx), ('launch_y', self.spn_ly),
            ('launch_z', self.spn_lz), ('target_x', self.spn_tx),
            ('target_y', self.spn_ty), ('target_z', self.spn_tz),
            ('sig_v', self.spn_sv), ('sig_el', self.spn_sel),
            ('sig_az', self.spn_saz)):
            if key in d:
                w.setValue(d[key])

        if 'board_r' in d:
            self.spn_rad.setValue(d['board_r'] * 100.0)

    def sync_launch(self, wx, wy):
        self.spn_lx.blockSignals(True)
        self.spn_ly.blockSignals(True)
        self.spn_lx.setValue(round(wx, 2))
        self.spn_ly.setValue(round(wy, 2))
        self.spn_lx.blockSignals(False)
        self.spn_ly.blockSignals(False)

    def sync_target(self, wx, wy):
        self.spn_tx.blockSignals(True)
        self.spn_ty.blockSignals(True)
        self.spn_tx.setValue(round(wx, 2))
        self.spn_ty.setValue(round(wy, 2))
        self.spn_tx.blockSignals(False)
        self.spn_ty.blockSignals(False)

    AIM_STYLE = ('color:{c};font-family:Courier New;font-size:8px;'
        'padding:2px 0;line-height:140%;')

    def set_aim_busy(self, busy):
        if busy:
            self.btn_aim.setText('\u2715 CANCEL 0%')
            self.lbl_aim.setStyleSheet(self.AIM_STYLE.format(c='#7a6000'))
            self.lbl_aim.setText('searching...')
        else:
            self.btn_aim.setText('\u25ce AUTO-AIM')

    def set_aim_progress(self, pct):
        self.btn_aim.setText(f'\u2715 CANCEL {pct}%')

    def apply_aim_result(self, result, cancelled=False):
        if cancelled:
            self.lbl_aim.setStyleSheet(self.AIM_STYLE.format(c='#666666'))
            self.lbl_aim.setText('cancelled')

            return

        if result is None:
            self.lbl_aim.setStyleSheet(self.AIM_STYLE.format(c='#882222'))
            self.lbl_aim.setText('\u274c No solution found.\nTry moving points closer.')

            return

        self.sld_a.setValue(max(0, min(900, int(round(result['el'] * 10)))))
        self.sld_az.setValue(max(-300, min(300, int(round(result['az'] * 10)))))
        self.sld_v.setValue(max(self.sld_v.minimum(),
            min(self.sld_v.maximum(),
                int(round(result['v0'] * 10)))))

        miss = result['miss']
        ok = miss < 0.05

        mark = '\u2713' if ok else '\u25b3'
        self.lbl_aim.setStyleSheet(self.AIM_STYLE.format(c='#448844' if ok else '#886600'))
        self.lbl_aim.setText(
            f'''{mark} elev {result['el']:.1f}\u00b0 '''
            f'''az {result['az']:+.1f}\u00b0\n'''
            f''' speed {result['v0']:.1f} m/s'''
            f'''{' (kept)' if result.get('speed_kept') else ' (changed)'}'''
            f' miss {miss*100:.1f} cm'
        )

    def update_stats(self, pts, name, extra=''):
        if not pts:
            return

        rng, peak, tt = trajectory_stats(pts)

        self.lbl_stats.setText(
            f'Object: {name}\nRange: {rng:.1f} m\n'
            f'Peak: {peak:.1f} m\nTime: {tt:.2f} s' + (('\n' + extra) if extra else '')
        )

    def set_session(self, text):
        self.lbl_session.setText(text)

    def set_scatter_busy(self, busy):
        self.btn_scatter.setText('\u2715 CANCEL 0%' if busy
            else '\u2237 SIMULATE 200 THROWS')

        if busy:
            self.lbl_scatter.setText('simulating...')

    def set_scatter_progress(self, pct):
        self.btn_scatter.setText(f'\u2715 CANCEL {pct}%')

    def show_scatter(self, text):
        self.lbl_scatter.setText(text)

    def show_coach(self, text, result):
        self.lbl_coach.setText(text)
        self._coach_result = result
        self.btn_apply.setVisible(result is not None)

    def _apply_coach(self):
        r = self._coach_result

        if not r:
            return

        self.sld_a.setValue(max(0, min(900, int(round(r['new_el'] * 10)))))
        self.sld_az.setValue(max(-300, min(300, int(round(r['new_az'] * 10)))))
        self.spn_er.setValue(0.0)
        self.spn_eu.setValue(0.0)
        self.btn_apply.setVisible(False)
        self.lbl_coach.setText('applied \u2014 throw again and enter the new miss')
