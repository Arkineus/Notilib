"""Habillage visuel.

Le logiciel garde l'aspect standard « Fusion » de Qt (celui de la première version), en
sombre par défaut ; on peut choisir clair ou « comme Windows » dans les Réglages. Seuls
quelques éléments sont habillés :

- la barre latérale bleu nuit et sa navigation (étapes numérotées, roue crantée) ;
- les couleurs des champs de notice, reprises de BCDI : bleu pour la description
  bibliographique, jaune pour l'analyse documentaire ;
- le bleu des champs modifiés à la main (propriété dynamique `modifie`).
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPalette

BARRE = '#18233d'
BARRE_TEXTE = '#c9d2e3'
ACCENT = '#2f6fed'
APPARENCES = (('sombre', 'Sombre'), ('clair', 'Clair'), ('systeme', 'Comme Windows'))

# couleurs qui dépendent du mode clair ou sombre
CLAIR = {
    'desc': '#dcecfa', 'analyse': '#fff7cf', 'modifie': '#1546c8', 'texte_champ': '#111111',
    'remarques_fond': '#fff3dc', 'remarques_texte': '#6b4a00', 'remarques_bord': '#f0c77d',
    'doux': '#5f6b7a', 'titre': BARRE,
}
SOMBRE = {
    'desc': '#1f3550', 'analyse': '#40391c', 'modifie': '#8fbaff', 'texte_champ': '#f0f0f0',
    'remarques_fond': '#3d3017', 'remarques_texte': '#ffd88f', 'remarques_bord': '#7a5a1c',
    'doux': '#a9b3c1', 'titre': '#e8edf6',
}


def _palette_sombre():
    p = QPalette()
    fond, base, texte = QColor('#2b2d31'), QColor('#1f2023'), QColor('#e6e6e6')
    p.setColor(QPalette.Window, fond)
    p.setColor(QPalette.WindowText, texte)
    p.setColor(QPalette.Base, base)
    p.setColor(QPalette.AlternateBase, QColor('#26282c'))
    p.setColor(QPalette.ToolTipBase, QColor('#3a3d42'))
    p.setColor(QPalette.ToolTipText, texte)
    p.setColor(QPalette.PlaceholderText, QColor('#8b9099'))
    p.setColor(QPalette.Text, texte)
    p.setColor(QPalette.Button, QColor('#35373c'))
    p.setColor(QPalette.ButtonText, texte)
    p.setColor(QPalette.BrightText, QColor('#ff6b6b'))
    p.setColor(QPalette.Light, QColor('#45484e'))
    p.setColor(QPalette.Midlight, QColor('#3c3f44'))
    p.setColor(QPalette.Mid, QColor('#2f3135'))
    p.setColor(QPalette.Dark, QColor('#18191b'))
    p.setColor(QPalette.Shadow, QColor('#000000'))
    p.setColor(QPalette.Highlight, QColor(ACCENT))
    p.setColor(QPalette.HighlightedText, QColor('white'))
    p.setColor(QPalette.Link, QColor('#8fbaff'))
    p.setColor(QPalette.LinkVisited, QColor('#b59cff'))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor('#7d828a'))
    p.setColor(QPalette.Disabled, QPalette.Base, QColor('#26282c'))
    p.setColor(QPalette.Disabled, QPalette.Button, QColor('#2e3034'))
    return p


def _est_sombre(app):
    return app.palette().color(QPalette.Window).lightness() < 128


def couleurs(app=None):
    app = app or QGuiApplication.instance()
    return SOMBRE if app is not None and _est_sombre(app) else CLAIR


def feuille(c):
    return f"""
QWidget#barreLaterale {{ background: {BARRE}; }}
QWidget#barreLaterale QLabel {{ color: white; }}
QLabel#nomAppli {{ font-size: 17pt; font-weight: 700; color: white; }}
QLabel#sousTitreAppli, QLabel#compteurs {{ color: {BARRE_TEXTE}; }}
QLabel#nomChantier {{ color: white; font-weight: 600; }}
QListWidget#nav {{ background: transparent; border: none; outline: 0; font-size: 11pt; }}
QListWidget#nav::item {{ color: {BARRE_TEXTE}; padding: 10px 14px; margin: 1px 10px; border-radius: 6px; }}
QListWidget#nav::item:hover {{ background: rgba(255,255,255,0.08); color: white; }}
QListWidget#nav::item:selected {{ background: {ACCENT}; color: white; }}

QLabel#titreEcran {{ font-size: 16pt; font-weight: 700; }}
QLabel#titreAppli {{ font-size: 30pt; font-weight: 800; color: {c['titre']}; }}
QLabel#aide, QLabel#doux {{ color: {c['doux']}; }}
QLabel#remarques {{ background: {c['remarques_fond']}; color: {c['remarques_texte']};
    border: 1px solid {c['remarques_bord']}; border-radius: 6px; padding: 8px; }}
QLabel#apercu {{ border: 1px solid palette(mid); border-radius: 6px; padding: 8px; }}
QPushButton[role="principal"] {{ font-weight: 700; }}
QLineEdit#scan {{ font-size: 14pt; padding: 6px; }}

/* champs de notice, couleurs de BCDI */
QWidget[onglet="desc"] QLineEdit, QWidget[onglet="desc"] QPlainTextEdit, QWidget[onglet="desc"] QComboBox {{
    background: {c['desc']}; color: {c['texte_champ']}; }}
QWidget[onglet="analyse"] QLineEdit, QWidget[onglet="analyse"] QPlainTextEdit, QWidget[onglet="analyse"] QComboBox {{
    background: {c['analyse']}; color: {c['texte_champ']}; }}
QLineEdit:read-only {{ font-style: italic; }}
QLineEdit[modifie="true"], QPlainTextEdit[modifie="true"], QComboBox[modifie="true"] {{
    color: {c['modifie']}; font-weight: 700; }}
QLabel[modifie="true"] {{ color: {c['modifie']}; font-weight: 700; }}
"""


def appliquer(app, apparence='sombre'):
    """Applique l'aspect choisi : 'sombre', 'clair' ou 'systeme'."""
    app.setStyle('Fusion')
    f = QFont('Segoe UI', 10)
    f.setStyleHint(QFont.SansSerif)
    app.setFont(f)
    hints = app.styleHints()
    if apparence == 'sombre':
        app.setPalette(_palette_sombre())
    else:
        if hasattr(hints, 'setColorScheme'):
            hints.setColorScheme(Qt.ColorScheme.Light if apparence == 'clair' else Qt.ColorScheme.Unknown)
        app.setPalette(app.style().standardPalette())
    app.setStyleSheet(feuille(couleurs(app)))


def repolir(w):
    """À appeler après avoir changé une propriété dynamique utilisée par la feuille de style."""
    w.style().unpolish(w)
    w.style().polish(w)
