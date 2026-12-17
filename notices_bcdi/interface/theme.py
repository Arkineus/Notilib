"""Habillage visuel : couleurs, typographie et feuille de style Qt.

Les écrans marquent leurs éléments avec `setObjectName` ou `setProperty` :
- bouton principal : propriété `role="principal"` ;
- carte blanche : QFrame `carte` ou QGroupBox (toutes les QGroupBox sont des cartes) ;
- barre latérale : `barreLaterale`, liste de navigation `nav`.
"""
import os
import tempfile

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPalette, QPixmap, QPolygonF

ACCENT = '#2f6fed'
ACCENT_FONCE = '#2459c7'
ACCENT_CLAIR = '#e8efff'
FOND = '#f4f6fa'
CARTE = '#ffffff'
BORD = '#dfe3ea'
TEXTE = '#1d2433'
TEXTE_DOUX = '#5f6b7a'
BARRE = '#18233d'
BARRE_TEXTE = '#c9d2e3'

QSS = f"""
* {{ color: {TEXTE}; }}
QMainWindow, QStackedWidget > QWidget#ecran {{ background: {FOND}; }}
QWidget#ecran {{ background: {FOND}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}

/* barre latérale */
QWidget#barreLaterale {{ background: {BARRE}; }}
QWidget#barreLaterale QLabel {{ color: white; }}
QLabel#nomAppli {{ font-size: 17pt; font-weight: 700; color: white; }}
QLabel#sousTitreAppli {{ color: {BARRE_TEXTE}; }}
QLabel#nomChantier {{ color: white; font-weight: 600; }}
QLabel#compteurs {{ color: {BARRE_TEXTE}; }}
QListWidget#nav {{ background: transparent; border: none; outline: 0; font-size: 11pt; }}
QListWidget#nav::item {{ color: {BARRE_TEXTE}; padding: 11px 14px; margin: 2px 10px; border-radius: 8px; }}
QListWidget#nav::item:hover {{ background: rgba(255,255,255,0.07); color: white; }}
QListWidget#nav::item:selected {{ background: {ACCENT}; color: white; }}

/* titres d'écran */
QLabel#titreEcran {{ font-size: 18pt; font-weight: 700; }}
QLabel#aide {{ color: {TEXTE_DOUX}; }}

/* cartes */
QGroupBox, QFrame#carte {{
    background: {CARTE}; border: 1px solid {BORD}; border-radius: 12px;
    margin-top: 14px; padding: 14px 14px 12px 14px;
}}
QGroupBox::title {{
    subcontrol-origin: margin; subcontrol-position: top left; left: 14px; top: 0px;
    padding: 0 4px; font-weight: 700; color: {TEXTE};
}}

/* champs */
QLineEdit, QPlainTextEdit, QSpinBox, QComboBox {{
    background: white; border: 1px solid {BORD}; border-radius: 7px; padding: 6px 8px;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus {{ border: 1px solid {ACCENT}; }}
QLineEdit:disabled, QComboBox:disabled {{ background: {FOND}; color: {TEXTE_DOUX}; }}
QLineEdit#scan {{ font-size: 14pt; padding: 10px 12px; border: 2px solid {ACCENT}; border-radius: 10px; }}
QComboBox QAbstractItemView {{ background: white; border: 1px solid {BORD}; selection-background-color: {ACCENT_CLAIR};
    selection-color: {TEXTE}; }}

/* boutons */
QPushButton {{
    background: white; border: 1px solid {BORD}; border-radius: 8px; padding: 7px 14px; font-weight: 600;
}}
QPushButton:hover {{ background: {ACCENT_CLAIR}; border-color: {ACCENT}; }}
QPushButton:pressed {{ background: #d6e2ff; }}
QPushButton:disabled {{ color: #a3acb9; background: {FOND}; }}
QPushButton[role="principal"] {{ background: {ACCENT}; color: white; border: 1px solid {ACCENT}; }}
QPushButton[role="principal"]:hover {{ background: {ACCENT_FONCE}; }}
QPushButton[role="principal"]:disabled {{ background: #9db8f3; border-color: #9db8f3; color: white; }}
QPushButton[role="grand"] {{ padding: 14px 22px; font-size: 11pt; }}

/* listes et tableaux */
QListWidget#livres {{ background: white; border: 1px solid {BORD}; border-radius: 10px; padding: 4px; outline: 0; }}
QListWidget#livres::item {{ padding: 7px 6px; border-radius: 6px; }}
QListWidget#livres::item:hover {{ background: {FOND}; }}
QListWidget#livres::item:selected {{ background: {ACCENT_CLAIR}; color: {TEXTE}; }}
QListWidget#recents {{ background: white; border: 1px solid {BORD}; border-radius: 10px; padding: 4px; }}
QListWidget#recents::item {{ padding: 9px; border-radius: 6px; }}
QListWidget#recents::item:hover {{ background: {ACCENT_CLAIR}; }}
QTableWidget {{ background: white; border: 1px solid {BORD}; border-radius: 10px; gridline-color: #eef1f5; }}
QHeaderView::section {{ background: {FOND}; border: none; border-bottom: 1px solid {BORD}; padding: 7px; font-weight: 600; }}

QProgressBar {{ background: #e9edf3; border: none; border-radius: 7px; height: 14px; text-align: center; color: {TEXTE}; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 7px; }}

QLabel#remarques {{ background: #fff6e6; color: #6b4a00; border: 1px solid #f3cf8e; border-radius: 10px; padding: 10px; }}
QLabel#enteteNotice {{ font-size: 10pt; }}
QStatusBar {{ background: white; border-top: 1px solid {BORD}; color: {TEXTE_DOUX}; }}
QSplitter::handle {{ background: transparent; width: 10px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: #c8cfda; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QMenuBar {{ background: white; border-bottom: 1px solid {BORD}; }}
QToolTip {{ background: {TEXTE}; color: white; border: none; padding: 6px; }}
"""


def _fleche():
    """Petite flèche des listes déroulantes (Qt n'en dessine plus dès qu'on les habille)."""
    chemin = os.path.join(tempfile.gettempdir(), 'notices_bcdi_fleche.png')
    if not os.path.exists(chemin):
        pm = QPixmap(20, 20)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(TEXTE_DOUX))
        p.drawPolygon(QPolygonF([QPointF(5, 8), QPointF(15, 8), QPointF(10, 14)]))
        p.end()
        pm.save(chemin)
    return chemin.replace(os.sep, '/')


def appliquer(app):
    app.setStyle('Fusion')
    f = QFont('Segoe UI', 10)
    f.setStyleHint(QFont.SansSerif)
    app.setFont(f)
    pal = app.palette()
    pal.setColor(QPalette.Window, QColor(FOND))
    pal.setColor(QPalette.Base, QColor('white'))
    pal.setColor(QPalette.AlternateBase, QColor(FOND))
    pal.setColor(QPalette.Highlight, QColor(ACCENT))
    pal.setColor(QPalette.Link, QColor(ACCENT))
    pal.setColor(QPalette.Text, QColor(TEXTE))
    pal.setColor(QPalette.WindowText, QColor(TEXTE))
    app.setPalette(pal)
    app.setStyleSheet(QSS + '''
QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: center right; width: 26px; border: none; }
QComboBox::down-arrow { image: url(%s); width: 14px; height: 14px; }
''' % _fleche())
