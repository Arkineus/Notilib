"""Petits éléments partagés par les écrans : couleurs, pastilles, fil de recherche."""
from __future__ import annotations

from PySide6.QtCore import QObject, QThread, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QFrame, QLabel

from ..moteur.recherche import chercher
from . import modele as M

COULEURS = {
    M.VERT: '#2e7d32', M.ORANGE: '#ef8a00', M.ROUGE: '#c62828',
    M.VALIDE: '#1565c0', M.A_REVOIR: '#7b1fa2',
}
LEGENDE = {
    M.VERT: 'Rien à signaler', M.ORANGE: 'Point à vérifier', M.ROUGE: 'Notice incomplète ou introuvable',
    M.VALIDE: 'Validée', M.A_REVOIR: 'À revoir plus tard',
}

_icones = {}


def pastille(voyant, taille=12):
    """Rond de couleur (coche pour une notice validée)."""
    cle = (voyant, taille)
    if cle not in _icones:
        pm = QPixmap(taille, taille)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor(COULEURS[voyant]))
        p.setPen(Qt.NoPen)
        p.drawEllipse(1, 1, taille - 2, taille - 2)
        if voyant == M.VALIDE:
            p.setPen(QColor('white'))
            p.drawText(pm.rect(), Qt.AlignCenter, '✓')
        p.end()
        _icones[cle] = QIcon(pm)
    return _icones[cle]


def titre_ecran(texte):
    l = QLabel(texte)
    l.setObjectName('titreEcran')
    return l


def principal(bouton, grand=False):
    """Bouton mis en avant (couleur d'accent)."""
    bouton.setProperty('role', 'principal')
    if grand:
        bouton.setMinimumHeight(44)
    return bouton


def carte(*widgets, marges=14):
    """Encadré contenant les widgets ou layouts donnés."""
    from PySide6.QtWidgets import QVBoxLayout, QLayout
    f = QFrame()
    f.setFrameShape(QFrame.StyledPanel)
    f.setObjectName('carte')
    lay = QVBoxLayout(f)
    lay.setContentsMargins(marges, marges, marges, marges)
    for w in widgets:
        lay.addLayout(w) if isinstance(w, QLayout) else lay.addWidget(w)
    return f


def aide(texte):
    l = QLabel(texte)
    l.setWordWrap(True)
    l.setObjectName('aide')
    return l


def separateur():
    f = QFrame()
    f.setFrameShape(QFrame.HLine)
    f.setStyleSheet('color: palette(midlight);')
    return f


class _Travailleur(QObject):
    progres = Signal(int, int, str)
    fini = Signal(int, str)

    def __init__(self, chantier):
        super().__init__()
        self.chantier = chantier
        self._stop = False

    def arreter(self):
        self._stop = True

    def lancer(self):
        try:
            fait, erreur = chercher(self.chantier, progres=lambda f, t, i: self.progres.emit(f, t, i),
                                    arreter=lambda: self._stop)
        except Exception as e:  # une erreur imprévue ne doit pas faire planter le logiciel
            fait, erreur = 0, 'Erreur pendant la recherche : %s' % e
        finally:
            self.chantier.fermer()   # connexion SQLite propre à ce fil
        self.fini.emit(fait, erreur)


class Recherche(QObject):
    """Lance `moteur.recherche.chercher` dans un fil séparé pour ne pas figer la fenêtre."""
    progres = Signal(int, int, str)   # fait, total, isbn
    fini = Signal(int, str)           # nombre traité, message d'erreur

    def __init__(self, parent=None):
        super().__init__(parent)
        self._fil = None
        self._trav = None

    @property
    def en_cours(self):
        return self._fil is not None and self._fil.isRunning()

    def demarrer(self, chantier):
        if self.en_cours:
            return
        self._fil = QThread()
        self._trav = _Travailleur(chantier)
        self._trav.moveToThread(self._fil)
        self._fil.started.connect(self._trav.lancer)
        self._trav.progres.connect(self.progres)
        self._trav.fini.connect(self._termine)
        self._fil.start()

    def _termine(self, fait, erreur):
        self._fil.quit()
        self._fil.wait()
        self._fil = None
        self.fini.emit(fait, erreur)

    def pause(self):
        if self._trav:
            self._trav.arreter()

    def attendre(self):
        if self._fil is not None:
            self.pause()
            self._fil.quit()
            self._fil.wait(15000)
