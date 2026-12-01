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


def _lbl(text, size=9, color='#888888', bold=False, letter_spacing=0):
    w = QLabel(text)
    w.setStyleSheet(
        f'color:{color};font-family:Courier New;font-size:{size}px;'
        f'''font-weight:{'bold' if bold else 'normal'};'''
        f'letter-spacing:{letter_spacing}px;'
    )

    return w

def _sep():
    f = QFrame()
    f.setFrameShape(QFrame.Shape.HLine)
    f.setFixedHeight(1)
    f.setStyleSheet('background:#250000;border:none;')

    return f

def _section(text):
    w = QLabel(text)
    w.setFixedHeight(22)
    w.setStyleSheet(
        'color:#773333;font-family:Courier New;font-size:8px;'
        'font-weight:bold;letter-spacing:2px;padding-top:6px;'
    )

    return w

def _slider(lo, hi, val, cb):
    s = QSlider(Qt.Orientation.Horizontal)
    s.setRange(lo, hi)
    s.setValue(val)
    s.setFixedHeight(18)
    s.setStyleSheet('''
        QSlider::groove:horizontal{height:3px;background:#200000;border-radius:1px;}
        QSlider::handle:horizontal{background:#cc1a1a;border:1px solid #993333;
            width:13px;height:13px;margin:-5px 0;border-radius:6px;}
        QSlider::sub-page:horizontal{background:#6a0000;border-radius:1px;}
    ''')
    s.valueChanged.connect(cb)

    return s

def _val(text, width=52):
    w = QLabel(text)
    w.setFixedWidth(width)
    w.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    w.setStyleSheet(
        'color:#dd2222;font-family:Courier New;font-size:10px;font-weight:bold;'
    )

    return w

def _row(slider, val_lbl):
    r = QHBoxLayout()
    r.setSpacing(6)
    r.setContentsMargins(0, 0, 0, 0)
    r.addWidget(slider)
    r.addWidget(val_lbl)

    return r

def _spinbox(lo, hi, val, decimals=1, step=0.1):
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setValue(val)
    s.setDecimals(decimals)
    s.setSingleStep(step)
    s.setFixedHeight(22)
    s.setStyleSheet('''
        QDoubleSpinBox{
            background:#131313;color:#dd2222;border:1px solid #280000;
            border-radius:2px;font-family:Courier New;font-size:9px;
            padding:0 3px;}
        QDoubleSpinBox::up-button,QDoubleSpinBox::down-button{
            width:14px;background:#1a0000;border:none;}
    ''')

    return s


class RedButton(QPushButton):
    def __init__(self, text, h=38):
        super().__init__(text)

        self.setFixedHeight(h)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setStyleSheet('''
            QPushButton{background:#aa1111;color:#ffffff;border:1px solid #660000;
                border-radius:2px;font-family:Courier New;font-size:11px;
                font-weight:bold;letter-spacing:2px;}
            QPushButton:hover{background:#cc2222;border-color:#993333;}
            QPushButton:pressed{background:#881111;}
        ''')


class GhostButton(QPushButton):
    def __init__(self, text, h=26):
        super().__init__(text)

        self.setFixedHeight(h)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setStyleSheet('''
            QPushButton{background:transparent;color:#666666;border:1px solid #282828;
                border-radius:2px;font-family:Courier New;font-size:9px;
                letter-spacing:1px;padding:0 6px;}
            QPushButton:hover{background:#180808;color:#aaaaaa;border-color:#442222;}
            QPushButton:checked{background:#1a0808;color:#cc4444;border-color:#551111;}
        ''')


class StyledCombo(QComboBox):
    def __init__(self):
        super().__init__()

        self.setFixedHeight(26)
        self.setStyleSheet('''
            QComboBox{background:#131313;color:#cccccc;border:1px solid #280000;
                border-radius:2px;font-family:Courier New;font-size:9px;padding:0 6px;}
            QComboBox::drop-down{border:none;width:18px;}
            QComboBox QAbstractItemView{background:#131313;color:#cccccc;
                border:1px solid #280000;selection-background-color:#330000;
                font-family:Courier New;font-size:9px;}
        ''')
