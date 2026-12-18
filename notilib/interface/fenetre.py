"""Fenêtre principale : accueil (chantiers), puis navigation entre les quatre écrans."""
from __future__ import annotations

import os

from PySide6.QtCore import QSettings, QSize, QStandardPaths, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QPushButton, QStackedWidget, QVBoxLayout,
                               QWidget)

from .. import __version__
from ..moteur.chantier import EXTENSION, Chantier
from ..moteur.reglages import Reglages
from .commun import Recherche, aide, principal
from .ecran_export import EcranExport
from .ecran_reglages import EcranReglages
from .ecran_saisie import EcranSaisie
from .ecran_validation import EcranValidation
from .modele import Modele

NOM = 'Notilib'
ACCROCHE = 'Des ISBN aux notices BCDI'
SITE = 'https://github.com/Arkineus/Notilib'


def dossier_config():
    d = QStandardPaths.writableLocation(QStandardPaths.AppConfigLocation)
    os.makedirs(d, exist_ok=True)
    return d


def dossier_chantiers():
    d = os.path.join(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation), NOM)
    os.makedirs(d, exist_ok=True)
    return d


class Accueil(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.setObjectName('ecran')
        t = QLabel(NOM)
        t.setObjectName('titreAppli')
        sous = QLabel('Transformez une liste d\'ISBN en notices pour BCDI, d\'après les catalogues '
                      'de la BnF, du Sudoc, d\'Open Library et de Google Books, en suivant le manuel de cotation de votre CDI.')
        sous.setWordWrap(True)
        sous.setObjectName('doux'); f = sous.font(); f.setPointSize(12); sous.setFont(f)
        b_nouveau = principal(QPushButton('Nouveau chantier'), grand=True)
        b_nouveau.setMinimumWidth(200)
        b_nouveau.clicked.connect(fenetre.nouveau)
        b_ouvrir = QPushButton('Ouvrir un chantier…')
        b_ouvrir.setMinimumHeight(44)
        b_ouvrir.clicked.connect(fenetre.ouvrir)
        self.recents = QListWidget()
        self.recents.setObjectName('recents')
        self.recents.itemActivated.connect(lambda it: fenetre.ouvrir(it.data(Qt.UserRole)))
        self.recents.setMaximumWidth(560)
        col = QVBoxLayout()
        col.addStretch()
        col.addWidget(t); col.addWidget(sous); col.addSpacing(18)
        h = QHBoxLayout(); h.addWidget(b_nouveau); h.addWidget(b_ouvrir); h.addStretch()
        col.addLayout(h)
        col.addSpacing(18)
        self.l_recents = QLabel('<b>Reprendre un chantier</b> (double-clic)')
        col.addWidget(self.l_recents)
        col.addWidget(self.recents)
        col.addStretch()
        pied = QLabel('Version %s · Sylvain Bérard, 2026 · Licence libre (GNU GPL v3)' % __version__)
        pied.setObjectName('doux')
        col.addWidget(pied)
        bloc = QWidget(); bloc.setLayout(col); bloc.setMaximumWidth(640)
        lay = QHBoxLayout(self)
        lay.addStretch(); lay.addWidget(bloc, 3); lay.addStretch()

    def remplir(self, chemins):
        self.recents.clear()
        for c in chemins:
            it = QListWidgetItem('%s\n%s' % (os.path.splitext(os.path.basename(c))[0], os.path.dirname(c)))
            it.setData(Qt.UserRole, c)
            self.recents.addItem(it)
        self.recents.setVisible(bool(chemins))
        self.l_recents.setVisible(bool(chemins))


class Fenetre(QMainWindow):
    ECRANS = ['Saisie des ISBN', 'Validation des notices', 'Export vers BCDI', 'Réglages']

    def __init__(self):
        super().__init__()
        self.setWindowTitle('%s %s' % (NOM, __version__))
        self.resize(QSize(1180, 780))
        self.reglages_poste = os.path.join(dossier_config(), 'reglages.json')
        self.modele = None
        self.recherche = Recherche(self)

        self.accueil = Accueil(self)
        self.nav = QListWidget()
        self.nav.setObjectName('nav')
        for i, e in enumerate(self.ECRANS):
            self.nav.addItem(QListWidgetItem(('%d   %s' % (i + 1, e)) if i < 3 else '⚙   ' + e))
        barre = QWidget()
        barre.setObjectName('barreLaterale')
        barre.setAttribute(Qt.WA_StyledBackground, True)
        barre.setFixedWidth(240)
        lb = QVBoxLayout(barre)
        lb.setContentsMargins(0, 22, 0, 16)
        n = QLabel(NOM); n.setObjectName('nomAppli')
        a = QLabel('%s\nversion %s' % (ACCROCHE, __version__)); a.setObjectName('sousTitreAppli')
        for w in (n, a):
            w.setContentsMargins(22, 0, 16, 0)
        lb.addWidget(n); lb.addWidget(a)
        lb.addSpacing(22)
        lb.addWidget(self.nav, 1)
        self.l_chantier = QLabel(); self.l_chantier.setObjectName('nomChantier')
        self.l_compteurs = QLabel(); self.l_compteurs.setObjectName('compteurs')
        for w in (self.l_chantier, self.l_compteurs):
            w.setContentsMargins(22, 0, 16, 0); w.setWordWrap(True)
            lb.addWidget(w)
        self.saisie = EcranSaisie()
        self.validation = EcranValidation()
        self.export = EcranExport()
        self.reglages = EcranReglages()
        self.pile = QStackedWidget()
        for w in (self.saisie, self.validation, self.export, self.reglages):
            self.pile.addWidget(w)
        self.nav.currentRowChanged.connect(self._aller)
        travail = QWidget()
        h = QHBoxLayout(travail); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(0)
        h.addWidget(barre); h.addWidget(self.pile, 1)
        self.racine = QStackedWidget()
        self.racine.addWidget(self.accueil)
        self.racine.addWidget(travail)
        self.setCentralWidget(self.racine)

        self.saisie.lancer_recherche.connect(self._lancer_recherche)
        self.saisie.pause_recherche.connect(self.recherche.pause)
        self.saisie.livres_changes.connect(self._livres_changes)
        self.validation.etats_changes.connect(self._maj_statut)
        self.validation.livres_changes.connect(self._livres_retires)
        self.reglages.reglages_changes.connect(self._reglages_changes)
        self.reglages.apparence_changee.connect(self._apparence)
        self.recherche.progres.connect(self._progres)
        self.recherche.fini.connect(self._recherche_finie)

        self._menus()
        self.accueil.remplir(self._recents())
        self.statusBar()

    # -------------------------------------------------------------- menus
    def _menus(self):
        m = self.menuBar().addMenu('&Fichier')
        for lib, raccourci, action in (('&Nouveau chantier…', QKeySequence.New, self.nouveau),
                                       ('&Ouvrir un chantier…', QKeySequence.Open, self.ouvrir),
                                       ('&Fermer le chantier', QKeySequence.Close, self.fermer)):
            a = QAction(lib, self); a.setShortcut(raccourci); a.triggered.connect(lambda _=False, f=action: f())
            m.addAction(a)
        m.addSeparator()
        a = QAction('&Quitter', self); a.setShortcut(QKeySequence.Quit); a.triggered.connect(self.close)
        m.addAction(a)
        m = self.menuBar().addMenu('&Aide')
        a = QAction('À &propos', self); a.triggered.connect(self._a_propos); m.addAction(a)

    def _a_propos(self):
        QMessageBox.about(self, 'À propos', (
            '<b>%s</b> version %s<br><br>Sylvain Bérard, 2026. Licence libre (GNU GPL v3).<br><br>'
            'Logiciel pour les professeurs documentalistes.<br>Notices issues de la BnF et du Sudoc '
            '(Licence ouverte Etalab), d\'Open Library et de Google Books.<br>'
            '<a href="%s">%s</a>') % (NOM, __version__, SITE, SITE))

    # -------------------------------------------------------------- chantiers
    def _recents(self):
        v = QSettings().value('recents', []) or []
        if isinstance(v, str):
            v = [v]
        return [c for c in v if os.path.exists(c)][:8]

    def _ajouter_recent(self, chemin):
        r = [chemin] + [c for c in self._recents() if os.path.normcase(c) != os.path.normcase(chemin)]
        QSettings().setValue('recents', r[:8])

    def nouveau(self):
        chemin, _ = QFileDialog.getSaveFileName(self, 'Nouveau chantier',
                                                os.path.join(dossier_chantiers(), 'Mon chantier' + EXTENSION),
                                                'Chantier (*%s)' % EXTENSION)
        if not chemin:
            return
        if not chemin.endswith(EXTENSION):
            chemin += EXTENSION
        if os.path.exists(chemin):
            QMessageBox.warning(self, 'Nouveau chantier', 'Ce chantier existe déjà : ouvrez-le plutôt.')
            return
        ch = Chantier(chemin)
        ch.definir_meta('nom', os.path.splitext(os.path.basename(chemin))[0])
        ch.figer_reglages(Reglages.charger(self.reglages_poste))
        self._ouvrir_chantier(ch)

    def ouvrir(self, chemin=None):
        if not chemin:
            chemin, _ = QFileDialog.getOpenFileName(self, 'Ouvrir un chantier', dossier_chantiers(),
                                                    'Chantier (*%s)' % EXTENSION)
        if not chemin:
            return
        try:
            ch = Chantier(chemin)
            ch.compter()
        except Exception as e:
            QMessageBox.warning(self, 'Ouvrir', 'Ce fichier n\'est pas un chantier lisible :\n%s' % e)
            return
        self._ouvrir_chantier(ch)

    def _ouvrir_chantier(self, ch):
        self.fermer()
        rg = ch.reglages(Reglages.charger(self.reglages_poste))
        self.modele = Modele(ch, rg)
        self._ajouter_recent(ch.chemin)
        self.setWindowTitle('%s — %s %s' % (ch.nom, NOM, __version__))
        for e in (self.saisie, self.validation, self.export):
            e.charger(self.modele)
        self.reglages.afficher(rg)
        self.racine.setCurrentIndex(1)
        a_valider = self.modele.isbns and not ch.isbns(recherche='a_faire')
        self.nav.setCurrentRow(1 if a_valider else 0)
        self._maj_statut()

    def fermer(self):
        if self.modele is None:
            return
        self.validation._tout_enregistrer()
        self.recherche.attendre()
        self.modele.chantier.fermer()
        self.modele = None
        self.setWindowTitle('%s %s' % (NOM, __version__))
        self.statusBar().clearMessage()
        self.accueil.remplir(self._recents())
        self.racine.setCurrentIndex(0)

    def closeEvent(self, e):
        self.fermer()
        super().closeEvent(e)

    # -------------------------------------------------------------- navigation
    def _aller(self, i):
        if self.modele is None:
            return
        if self.pile.currentWidget() is self.validation:
            self.validation._tout_enregistrer()
        self.pile.setCurrentIndex(i)
        if i == 1:
            self.validation.remplir_liste()
        elif i == 2:
            self.export.rafraichir()

    def _maj_statut(self):
        if not self.modele:
            return
        c = self.modele.chantier.compter()
        self.l_chantier.setText('Chantier : ' + self.modele.chantier.nom)
        self.l_compteurs.setText('%d livres · %d cherchés · %d validés' % (
            c['total'], c['recherches_faites'], c['validee']))

    def _livres_changes(self):
        self._maj_statut()

    def _livres_retires(self):
        """Des livres ont été retirés depuis l'écran de validation."""
        self.saisie.rafraichir()
        self._maj_statut()

    # -------------------------------------------------------------- recherche
    def _lancer_recherche(self):
        self.saisie.recherche_demarree()
        self.recherche.demarrer(self.modele.chantier)

    def _progres(self, fait, total, isbn):
        if not self.modele:
            return
        self.modele.ajouter_reponses(isbn)
        self.saisie.recherche_progres(fait, total, isbn)
        if self.pile.currentWidget() is self.validation:
            self.validation._maj_ligne(isbn)
        if fait % 10 == 0 or fait == total:
            self._maj_statut()

    def _recherche_finie(self, fait, erreur):
        if not self.modele:
            return
        self.modele.rafraichir()   # indices de séries calculés sur tout le lot
        self.saisie.recherche_finie(fait, erreur)
        if self.pile.currentWidget() is self.validation:
            self.validation.remplir_liste()
        self._maj_statut()
        if not erreur and not self.modele.chantier.isbns(recherche='a_faire'):
            self.statusBar().showMessage('Recherche terminée : passez à la validation des notices.', 8000)

    # -------------------------------------------------------------- réglages
    def _apparence(self, apparence):
        from PySide6.QtWidgets import QApplication
        from . import theme
        theme.appliquer(QApplication.instance(), apparence)
        if self.modele:
            self.validation._afficher()

    def _reglages_changes(self, rg):
        rg.enregistrer(self.reglages_poste)
        if self.modele:
            self.validation._tout_enregistrer()
            self.modele.chantier.figer_reglages(rg)
            self.modele.reglages = rg
            self.modele.rafraichir()
            self.validation.remplir_liste()
