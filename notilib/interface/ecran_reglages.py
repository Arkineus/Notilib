"""Écran 4 : réglages du manuel de cotation du CDI."""
from __future__ import annotations

from PySide6.QtCore import QSettings, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget, QScrollArea, QFrame)

from PySide6.QtCore import Qt

from ..moteur.regles import calculer_cote, dewey2
from ..moteur.reglages import AUTEUR, CATEGORIES, LIBELLES, SERIE, TITRE, Reglages
from . import theme
from .commun import aide, principal, titre_ecran

MOTS_TOME = ('T.', 'Tome', 'Vol.', 'Volume')

ORIGINES = [(AUTEUR, 'Nom de l\'auteur'), (TITRE, 'Titre'), (SERIE, 'Nom de la série, sinon titre')]
EXEMPLE = {'auteur': 'Pullman', 'titre': 'Les royaumes du Nord', 'serie': 'À la croisée des mondes',
           'dewey': '944.036'}


class EcranReglages(QWidget):
    reglages_changes = Signal(object)
    apparence_changee = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('ecran')
        self.table = QTableWidget(len(CATEGORIES), 4)
        self.table.setHorizontalHeaderLabels(['Catégorie', 'Début de la cote', 'Lettres prises dans',
                                              'Mot devant le n° de tome'])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.prefixes, self.origines, self.mots_tome = {}, {}, {}
        self._rg = Reglages()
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
            t = QComboBox(); t.setEditable(True); t.addItems(MOTS_TOME)
            t.setToolTip('Titre d\'un tome de série : « Seuls. T. 05 » ou « Seuls. Tome 05 »… '
                         '(choisissez ou tapez le mot)')
            t.currentTextChanged.connect(self._exemple)
            self.mots_tome[c] = t
            self.table.setCellWidget(r, 3, t)
        self.table.setMinimumHeight(self.table.verticalHeader().length() + 40)

        self.nb_lettres = QSpinBox(); self.nb_lettres.setRange(1, 6)
        self.decimales = QSpinBox(); self.decimales.setRange(0, 6)
        self.marque = QLineEdit(); self.marque.setMaxLength(3)
        self.orientation = QLineEdit()
        self.vo = QCheckBox('Coter en VO les romans, contes, poésies et pièces qui ne sont pas en français')
        self.chiffres = QSpinBox(); self.chiffres.setRange(1, 4)
        self.ordre = QComboBox()
        self.ordre.addItem('BnF, puis Sudoc', ['BnF', 'Sudoc'])
        self.ordre.addItem('Sudoc, puis BnF', ['Sudoc', 'BnF'])
        self.openlibrary = QCheckBox('Interroger aussi Open Library (Internet Archive)')
        self.googlebooks = QCheckBox('Interroger aussi Google Books')
        self.cle_gb = QLineEdit()
        self.cle_gb.setPlaceholderText('facultative')
        self.cle_gb.setToolTip('Sans clé, Google limite le nombre de recherches par jour pour tous les '
                               'utilisateurs ; une clé gratuite se crée sur console.cloud.google.com')
        self.enrichir = QCheckBox('La notice Notilib complète les champs vides avec les autres sources '
                                  '(résumé, mots clés…) et remplit Publics et Genres')
        self.apparence = QComboBox()
        for k, lib in theme.APPARENCES:
            self.apparence.addItem(lib, k)
        self.apparence.setMaximumWidth(200)
        self.apparence.setCurrentIndex(max(0, self.apparence.findData(QSettings().value('apparence', 'sombre'))))
        self.apparence.activated.connect(self._apparence)
        for w in (self.nb_lettres, self.decimales, self.chiffres):
            w.valueChanged.connect(self._exemple)
            w.setButtonSymbols(QSpinBox.NoButtons)
            w.setMaximumWidth(90)
        for w in (self.marque, self.orientation):
            w.setMaximumWidth(160)
        self.marque.textChanged.connect(self._exemple)
        self.vo.toggled.connect(self._exemple)
        self.apercu = QLabel()
        self.apercu.setObjectName('apercu')
        self.apercu.setWordWrap(True)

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
        f2.addRow(aide('Le mot devant le numéro de tome se choisit par catégorie, dans le tableau ci-dessus.'))
        f2.addRow('Chiffres du numéro de tome (2 : « 05 »)', self.chiffres)
        g_src = QGroupBox('Sources')
        f3 = QFormLayout(g_src)
        f3.addRow('Notice Notilib bâtie d\'après', self.ordre)
        f3.addRow(self.openlibrary)
        f3.addRow(self.googlebooks)
        f3.addRow('Clé Google Books', self.cle_gb)
        f3.addRow(self.enrichir)
        g_app = QGroupBox('Apparence (ce poste)')
        f4 = QFormLayout(g_app)
        f4.addRow('Couleurs de la fenêtre', self.apparence)

        b_enr = QPushButton('Enregistrer les réglages')
        principal(b_enr)
        b_enr.clicked.connect(self._enregistrer)
        b_defaut = QPushButton('Revenir au manuel par défaut')
        b_defaut.clicked.connect(lambda: self.afficher(Reglages()))

        interieur = QWidget()
        li = QVBoxLayout(interieur)
        li.addWidget(aide('Ces règles s\'appliquent au chantier ouvert et deviennent celles des prochains '
                          'chantiers. Les cotes déjà corrigées à la main ne changent pas.'))
        li.addWidget(g_cote); li.addWidget(self.apercu); li.addWidget(g_titre); li.addWidget(g_src); li.addWidget(g_app)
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
        self._rg = rg
        for c in CATEGORIES:
            self.prefixes[c].setText(rg.prefixes.get(c, ''))
            o = self.origines[c]
            o.setCurrentIndex(max(0, o.findData(rg.lettres_depuis.get(c, AUTEUR))))
            self.mots_tome[c].setCurrentText(rg.mot_tome(c))
        self.nb_lettres.setValue(rg.nb_lettres)
        self.decimales.setValue(rg.decimales_dewey)
        self.marque.setText(rg.marque_sans_dewey)
        self.orientation.setText(rg.dewey_orientation)
        self.vo.setChecked(rg.cote_vo)
        self.chiffres.setValue(rg.chiffres_tome)
        cat = [s for s in rg.ordre_sources if s in ('BnF', 'Sudoc')]
        self.ordre.setCurrentIndex(1 if cat[:1] == ['Sudoc'] else 0)
        self.openlibrary.setChecked('Open Library' in rg.ordre_sources)
        self.googlebooks.setChecked('Google Books' in rg.ordre_sources)
        self.cle_gb.setText(rg.cle_google_books)
        self.enrichir.setChecked(rg.enrichir)
        self._exemple()

    def lire(self):
        rg = Reglages.depuis_dict(self._rg.vers_dict())   # garde ce que l'écran ne montre pas
        rg.prefixes = {c: self.prefixes[c].text().strip() for c in CATEGORIES}
        rg.lettres_depuis = {c: self.origines[c].currentData() for c in CATEGORIES}
        rg.nb_lettres = self.nb_lettres.value()
        rg.decimales_dewey = self.decimales.value()
        rg.marque_sans_dewey = self.marque.text().strip()
        rg.dewey_orientation = self.orientation.text().strip()
        rg.cote_vo = self.vo.isChecked()
        rg.mots_tome = {c: self.mots_tome[c].currentText().strip() or 'T.' for c in CATEGORIES}
        rg.chiffres_tome = self.chiffres.value()
        rg.ordre_sources = list(self.ordre.currentData()) + \
            (['Open Library'] if self.openlibrary.isChecked() else []) + \
            (['Google Books'] if self.googlebooks.isChecked() else [])
        rg.cle_google_books = self.cle_gb.text().strip()
        rg.enrichir = self.enrichir.isChecked()
        return rg

    def _exemple(self, *_):
        rg = self.lire()
        e = EXEMPLE
        ex = [('Roman', calculer_cote('R', '', e['auteur'], e['titre'], '', rg)[0]),
              ('BD', calculer_cote('BD', '', 'Goscinny', 'Astérix chez les Belges', 'Astérix', rg)[0]),
              ('Documentaire', calculer_cote('DOC', dewey2(e['dewey'], rg.decimales_dewey),
                                             'Coppin', 'La Révolution', '', rg)[0]),
              ('Documentaire sans Dewey', calculer_cote('DOC', '', 'Curie', 'Radioactivité', '', rg)[0])]
        bd = '%s %0*d' % (rg.mot_tome('BD'), rg.chiffres_tome, 5)
        manga = '%s %0*d' % (rg.mot_tome('M'), rg.chiffres_tome, 12)
        roman = '%s %0*d' % (rg.mot_tome('R'), rg.chiffres_tome, 2)
        self.apercu.setText('Exemples : ' + ' · '.join('%s <b>%s</b>' % x for x in ex) +
                            '<br>Titres de série : roman <b>À la croisée des mondes. %s. La tour des anges</b>'
                            ' · BD <b>Seuls. %s. La disparition</b> · manga <b>One Piece. %s</b>' % (roman, bd, manga))

    def _apparence(self, _i):
        QSettings().setValue('apparence', self.apparence.currentData())
        self.apparence_changee.emit(self.apparence.currentData())

    def _enregistrer(self):
        self.reglages_changes.emit(self.lire())
        QMessageBox.information(self, 'Réglages', 'Réglages enregistrés. Les cotes du chantier ont été recalculées.')
