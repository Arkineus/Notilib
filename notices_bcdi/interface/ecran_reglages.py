"""Écran 4 : réglages du manuel de cotation du CDI."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget, QScrollArea, QFrame)

from PySide6.QtCore import Qt

from ..moteur.regles import calculer_cote, dewey2
from ..moteur.reglages import AUTEUR, CATEGORIES, LIBELLES, SERIE, TITRE, Reglages
from .commun import aide, principal, titre_ecran

ORIGINES = [(AUTEUR, 'Nom de l\'auteur'), (TITRE, 'Titre'), (SERIE, 'Nom de la série, sinon titre')]
EXEMPLE = {'auteur': 'Pullman', 'titre': 'Les royaumes du Nord', 'serie': 'À la croisée des mondes',
           'dewey': '944.036'}


class EcranReglages(QWidget):
    reglages_changes = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('ecran')
        self.table = QTableWidget(len(CATEGORIES), 3)
        self.table.setHorizontalHeaderLabels(['Catégorie', 'Début de la cote', 'Lettres prises dans'])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.prefixes, self.origines = {}, {}
        for r, c in enumerate(CATEGORIES):
            it = QTableWidgetItem(LIBELLES[c]); it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(r, 0, it)
            p = QLineEdit()
            if c == 'DOC':
                p.setPlaceholderText('indice Dewey')
            p.textChanged.connect(self._exemple)
            self.prefixes[c] = p
            self.table.setCellWidget(r, 1, p)
            o = QComboBox()
            for k, lib in ORIGINES:
                o.addItem(lib, k)
            o.currentIndexChanged.connect(self._exemple)
            self.origines[c] = o
            self.table.setCellWidget(r, 2, o)
        self.table.setMinimumHeight(self.table.verticalHeader().length() + 40)

        self.nb_lettres = QSpinBox(); self.nb_lettres.setRange(1, 6)
        self.decimales = QSpinBox(); self.decimales.setRange(0, 6)
        self.marque = QLineEdit(); self.marque.setMaxLength(3)
        self.orientation = QLineEdit()
        self.vo = QCheckBox('Coter en VO les romans, contes, poésies et pièces qui ne sont pas en français')
        self.mot_tome = QLineEdit(); self.mot_manga = QLineEdit()
        self.chiffres = QSpinBox(); self.chiffres.setRange(1, 4)
        self.ordre = QComboBox()
        self.ordre.addItem('BnF, puis Sudoc', ['BnF', 'Sudoc'])
        self.ordre.addItem('Sudoc, puis BnF', ['Sudoc', 'BnF'])
        for w in (self.nb_lettres, self.decimales, self.chiffres):
            w.valueChanged.connect(self._exemple)
            w.setButtonSymbols(QSpinBox.NoButtons)
            w.setMaximumWidth(90)
        for w in (self.marque, self.orientation, self.mot_tome, self.mot_manga):
            w.setMaximumWidth(160)
        for w in (self.marque, self.mot_tome, self.mot_manga):
            w.textChanged.connect(self._exemple)
        self.vo.toggled.connect(self._exemple)
        self.apercu = QLabel()
        self.apercu.setStyleSheet('background: #e8efff; padding: 10px; border-radius: 10px;')

        g_cote = QGroupBox('Cotes')
        f = QFormLayout(g_cote)
        f.addRow(self.table)
        f.addRow('Nombre de lettres', self.nb_lettres)
        f.addRow('Décimales de l\'indice Dewey', self.decimales)
        f.addRow('Signe devant la cote d\'un documentaire sans Dewey', self.marque)
        f.addRow('Dewey qui fait passer un documentaire en « Orientation »', self.orientation)
        f.addRow(self.vo)
        g_titre = QGroupBox('Titres des séries')
        f2 = QFormLayout(g_titre)
        f2.addRow('Mot devant le numéro de tome', self.mot_tome)
        f2.addRow('Mot devant le numéro de tome (mangas)', self.mot_manga)
        f2.addRow('Chiffres du numéro de tome (2 : « 05 »)', self.chiffres)
        g_src = QGroupBox('Sources')
        f3 = QFormLayout(g_src)
        f3.addRow('Notice de départ', self.ordre)

        b_enr = QPushButton('Enregistrer les réglages')
        principal(b_enr)
        b_enr.clicked.connect(self._enregistrer)
        b_defaut = QPushButton('Revenir au manuel par défaut')
        b_defaut.clicked.connect(lambda: self.afficher(Reglages()))

        interieur = QWidget()
        li = QVBoxLayout(interieur)
        li.addWidget(aide('Ces règles s\'appliquent au chantier ouvert et deviennent celles des prochains '
                          'chantiers. Les cotes déjà corrigées à la main ne changent pas.'))
        li.addWidget(g_cote); li.addWidget(self.apercu); li.addWidget(g_titre); li.addWidget(g_src)
        li.addStretch()
        defil = QScrollArea(); defil.setWidgetResizable(True); defil.setWidget(interieur)
        defil.setFrameShape(QFrame.NoFrame)
        h = QHBoxLayout(); h.addWidget(b_defaut); h.addStretch(); h.addWidget(b_enr)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(12)
        lay.addWidget(titre_ecran('Réglages du manuel de cotation'))
        lay.addWidget(defil, 1)
        lay.addLayout(h)

    def afficher(self, rg):
        for c in CATEGORIES:
            self.prefixes[c].setText(rg.prefixes.get(c, ''))
            o = self.origines[c]
            o.setCurrentIndex(max(0, o.findData(rg.lettres_depuis.get(c, AUTEUR))))
        self.nb_lettres.setValue(rg.nb_lettres)
        self.decimales.setValue(rg.decimales_dewey)
        self.marque.setText(rg.marque_sans_dewey)
        self.orientation.setText(rg.dewey_orientation)
        self.vo.setChecked(rg.cote_vo)
        self.mot_tome.setText(rg.mot_tome)
        self.mot_manga.setText(rg.mot_tome_manga)
        self.chiffres.setValue(rg.chiffres_tome)
        self.ordre.setCurrentIndex(0 if rg.ordre_sources[:1] == ['BnF'] else 1)
        self._exemple()

    def lire(self):
        rg = Reglages()
        rg.prefixes = {c: self.prefixes[c].text().strip() for c in CATEGORIES}
        rg.lettres_depuis = {c: self.origines[c].currentData() for c in CATEGORIES}
        rg.nb_lettres = self.nb_lettres.value()
        rg.decimales_dewey = self.decimales.value()
        rg.marque_sans_dewey = self.marque.text().strip()
        rg.dewey_orientation = self.orientation.text().strip()
        rg.cote_vo = self.vo.isChecked()
        rg.mot_tome = self.mot_tome.text().strip() or 'T.'
        rg.mot_tome_manga = self.mot_manga.text().strip() or rg.mot_tome
        rg.chiffres_tome = self.chiffres.value()
        rg.ordre_sources = self.ordre.currentData()
        return rg

    def _exemple(self, *_):
        rg = self.lire()
        e = EXEMPLE
        ex = [('Roman', calculer_cote('R', '', e['auteur'], e['titre'], '', rg)[0]),
              ('BD', calculer_cote('BD', '', 'Goscinny', 'Astérix chez les Belges', 'Astérix', rg)[0]),
              ('Documentaire', calculer_cote('DOC', dewey2(e['dewey'], rg.decimales_dewey),
                                             'Coppin', 'La Révolution', '', rg)[0]),
              ('Documentaire sans Dewey', calculer_cote('DOC', '', 'Curie', 'Radioactivité', '', rg)[0])]
        tome = '%s %0*d' % (rg.mot_tome, rg.chiffres_tome, 5)
        self.apercu.setText('Exemples : ' + ' · '.join('%s <b>%s</b>' % x for x in ex) +
                            '<br>Titre de série : <b>Seuls. %s. La disparition</b>' % tome)

    def _enregistrer(self):
        self.reglages_changes.emit(self.lire())
        QMessageBox.information(self, 'Réglages', 'Réglages enregistrés. Les cotes du chantier ont été recalculées.')
