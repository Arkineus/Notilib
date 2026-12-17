"""Écran 1 : saisie des ISBN (douchette, collage, fichier) et recherche des notices."""
from __future__ import annotations

import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QFileDialog, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QProgressBar,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
                               QGroupBox)

from .commun import aide, principal, titre_ecran


class EcranSaisie(QWidget):
    lancer_recherche = Signal()
    pause_recherche = Signal()
    livres_changes = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('ecran')
        self.modele = None
        self._debut = None

        self.scan = QLineEdit()
        self.scan.setPlaceholderText('Scannez le code-barres ou tapez un ISBN, puis Entrée')
        self.scan.returnPressed.connect(self._scan)
        self.scan.setObjectName('scan')

        self.liste = QPlainTextEdit()
        self.liste.setPlaceholderText('…ou collez ici une liste (un ISBN par ligne)')
        self.liste.setMaximumHeight(110)
        b_liste = QPushButton('Ajouter la liste')
        b_liste.clicked.connect(self._ajouter_liste)
        b_fichier = QPushButton('Ouvrir un fichier…')
        b_fichier.clicked.connect(self._ouvrir_fichier)
        self.retour = QLabel()
        self.retour.setWordWrap(True)
        self.retour.setTextInteractionFlags(Qt.TextSelectableByMouse)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(['ISBN', 'Recherche', 'Résultat'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        b_retirer = QPushButton('Retirer la sélection')
        b_retirer.clicked.connect(self._retirer)
        self.compte = QLabel()
        self.compte.setMinimumWidth(260)

        # Recherche
        self.b_chercher = QPushButton('Chercher les notices')
        principal(self.b_chercher, grand=True)
        self.b_chercher.setMinimumWidth(200)
        self.b_chercher.clicked.connect(self._clic_chercher)
        self.barre = QProgressBar()
        self.barre.setTextVisible(True)
        self.etat = QLabel()

        g_saisie = QGroupBox('1. Ajouter des livres')
        ls = QVBoxLayout(g_saisie)
        ls.addWidget(self.scan)
        ls.addWidget(self.liste)
        h = QHBoxLayout(); h.addWidget(b_liste); h.addWidget(b_fichier); h.addStretch()
        ls.addLayout(h)
        ls.addWidget(self.retour)

        g_rech = QGroupBox('2. Chercher les notices à la BnF et au Sudoc')
        lr = QVBoxLayout(g_rech)
        lr.addWidget(aide('Environ 3 secondes par livre : la BnF limite le nombre de demandes. '
                          'Vous pouvez commencer à valider les premiers livres pendant la recherche, '
                          'faire une pause et reprendre plus tard.'))
        h = QHBoxLayout(); h.addWidget(self.b_chercher); h.addWidget(self.barre, 1)
        lr.addLayout(h)
        lr.addWidget(self.etat)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(12)
        lay.addWidget(titre_ecran('Saisie des ISBN'))
        lay.addWidget(g_saisie)
        lay.addWidget(g_rech)
        h = QHBoxLayout(); h.addWidget(self.compte); h.addStretch(); h.addWidget(b_retirer)
        lay.addLayout(h)
        lay.addWidget(self.table, 1)

    # -------------------------------------------------------------- données
    def charger(self, modele):
        self.modele = modele
        self.retour.clear()
        self.rafraichir()

    def rafraichir(self):
        if not self.modele:
            return
        ch = self.modele.chantier
        isbns = ch.isbns()
        faits = set(ch.isbns(recherche='faite'))
        self.table.setRowCount(len(isbns))
        for r, isbn in enumerate(isbns):
            res = ''
            if isbn in faits:
                src = self.modele.sources_disponibles(isbn)
                res = ' et '.join(src) if src else 'Introuvable'
            for c, v in enumerate((isbn, 'Faite' if isbn in faits else 'À faire', res)):
                self.table.setItem(r, c, QTableWidgetItem(v))
        n = len(isbns)
        self.compte.setText('%d livre%s dans ce chantier' % (n, 's' if n > 1 else ''))
        self.barre.setMaximum(max(n, 1))
        self.barre.setValue(len(faits))
        self.barre.setFormat('%d sur %d' % (len(faits), n))
        reste = n - len(faits)
        if not self._debut:
            self.etat.setText('Recherche terminée.' if n and not reste else
                              ('%d livre%s à chercher.' % (reste, 's' if reste > 1 else '')) if reste else '')
            self.b_chercher.setEnabled(reste > 0)

    def _ajout(self, texte):
        ajoutes, rejets, doublons = self.modele.chantier.ajouter(texte)
        msg = []
        if ajoutes:
            msg.append('%d ISBN ajouté%s.' % (len(ajoutes), 's' if len(ajoutes) > 1 else ''))
        if doublons:
            pl = 's' if len(doublons) > 1 else ''
            msg.append('%d déjà présent%s, ignoré%s.' % (len(doublons), pl, pl))
        if rejets:
            msg.append('<span style="color:#c62828">%d ligne%s illisible%s : %s</span>' % (
                len(rejets), 's' if len(rejets) > 1 else '', 's' if len(rejets) > 1 else '',
                ', '.join(b for _, b in rejets[:10]) + ('…' if len(rejets) > 10 else '')))
        self.retour.setText(' '.join(msg))
        if rejets and not ajoutes:
            QApplication.beep()
        if ajoutes:
            self.modele.rafraichir()
            self.rafraichir()
            self.livres_changes.emit()
        return ajoutes

    def _scan(self):
        if self.scan.text().strip():
            self._ajout(self.scan.text())
        self.scan.clear()

    def _ajouter_liste(self):
        if self._ajout(self.liste.toPlainText()):
            self.liste.clear()

    def _ouvrir_fichier(self):
        chemin, _ = QFileDialog.getOpenFileName(self, 'Ouvrir une liste d\'ISBN', '',
                                                'Listes (*.txt *.csv);;Tous les fichiers (*)')
        if not chemin:
            return
        try:
            with open(chemin, encoding='utf-8-sig') as fh:
                texte = fh.read()
        except UnicodeDecodeError:
            with open(chemin, encoding='cp1252', errors='replace') as fh:
                texte = fh.read()
        self._ajout(texte)

    def _retirer(self):
        lignes = sorted({i.row() for i in self.table.selectedIndexes()})
        if not lignes:
            return
        if QMessageBox.question(self, 'Retirer', 'Retirer %d livre(s) de ce chantier ?' % len(lignes)) \
                != QMessageBox.Yes:
            return
        for r in lignes:
            self.modele.chantier.retirer(self.table.item(r, 0).text())
        self.modele.rafraichir()
        self.rafraichir()
        self.livres_changes.emit()

    # -------------------------------------------------------------- recherche
    def _clic_chercher(self):
        if self._debut:
            self.pause_recherche.emit()
            self.b_chercher.setEnabled(False)
            self.etat.setText('Pause demandée : le livre en cours se termine…')
        else:
            self.lancer_recherche.emit()

    def recherche_demarree(self):
        self._debut = (time.time(), len(self.modele.chantier.isbns(recherche='faite')))
        self.b_chercher.setText('Pause')
        self.etat.setText('Recherche en cours…')

    def recherche_progres(self, fait, total, isbn):
        n = len(self.modele.isbns)
        deja = self._debut[1] if self._debut else 0
        self.barre.setValue(deja + fait)
        self.barre.setFormat('%d sur %d' % (deja + fait, n))
        if self._debut and fait:
            reste = (time.time() - self._debut[0]) / fait * (total - fait)
            self.etat.setText('Recherche en cours… environ %s restant%s.' % (
                _duree(reste), 's' if reste >= 120 else ''))

    def recherche_finie(self, fait, erreur):
        self._debut = None
        self.b_chercher.setText('Chercher les notices')
        self.b_chercher.setEnabled(True)
        self.rafraichir()
        if erreur:
            self.etat.setText('<span style="color:#c62828">%s</span>' % erreur)


def _duree(s):
    if s < 90:
        return '1 minute'
    if s < 3600:
        return '%d minutes' % round(s / 60)
    return '%d h %02d' % (s // 3600, (s % 3600) // 60)
