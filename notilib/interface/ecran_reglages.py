"""Écran 4 : réglages du manuel de cotation du CDI."""
from __future__ import annotations

from PySide6.QtCore import QSettings, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget, QScrollArea, QFrame)

from PySide6.QtCore import Qt

from ..moteur.regles import calculer_cote, dewey2, titre_serie_exemple
from ..moteur.reglages import AUTEUR, CATEGORIES, COMPOSE, LIBELLES, SERIE, SOURCE, TITRE, Reglages
from . import theme
from .commun import aide, principal, titre_ecran

MOTS_TOME = ('T.', 'Tome', 'Vol.', 'Volume')
AUCUN = '(aucun)'
PONCTUATIONS = [('. ', 'point « . »'), (', ', 'virgule « , »'), (' : ', 'deux-points « : »')]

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
                                              'N° de tome à la fin de la cote'])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.prefixes, self.origines, self.mots_tome, self.tomes_cote = {}, {}, {}, {}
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
            tc = QComboBox(); tc.addItem('non', False); tc.addItem('oui', True)
            tc.setToolTip('Ajoute le numéro du tome à la fin de la cote : « BD DRO 1 »')
            tc.currentIndexChanged.connect(self._exemple)
            self.tomes_cote[c] = tc
            self.table.setCellWidget(r, 3, tc)
            t = QComboBox(); t.setEditable(True); t.addItems((AUCUN,) + MOTS_TOME)
            t.setToolTip('« Seuls. T. 05 », « Seuls. Tome 05 » ou, avec (aucun), « Seuls. 05 ». '
                         'Choisissez ou tapez le mot.')
            t.currentTextChanged.connect(self._exemple)
            self.mots_tome[c] = t
        self.table.setMinimumHeight(self.table.verticalHeader().length() + 40)

        self.nb_lettres = QSpinBox(); self.nb_lettres.setRange(1, 6)
        self.decimales = QSpinBox(); self.decimales.setRange(0, 6)
        self.marque = QLineEdit(); self.marque.setMaxLength(3)
        self.orientation = QLineEdit()
        self.vo = QCheckBox('Coter en VO les romans, contes, poésies et pièces qui ne sont pas en français')
        self.chiffres = QComboBox()
        for n in (1, 2, 3):
            self.chiffres.addItem('%s (%0*d)' % ({1: 'sans zéro', 2: 'sur 2 chiffres', 3: 'sur 3 chiffres'}[n], n, 5), n)
        self.chiffres.currentIndexChanged.connect(self._exemple)
        self.titrage = QComboBox()
        self.titrage.addItem('Composer le titre selon la structure ci-dessous', COMPOSE)
        self.titrage.addItem('Laisser le titre de la notice BnF ou Sudoc', SOURCE)
        self.titrage.currentIndexChanged.connect(self._exemple)
        self.titre_serie = QComboBox(); self.titre_serie.addItem('oui', True); self.titre_serie.addItem('non', False)
        self.titre_serie.setToolTip('Sans le titre de la série, le titre commence au tome : « T. 05. La disparition ». '
                                    'Un tome qui n\'a pas de titre propre garde le titre de la série.')
        self.ponct_serie, self.ponct_tome = QComboBox(), QComboBox()
        for w in (self.ponct_serie, self.ponct_tome):
            for k, lib in PONCTUATIONS:
                w.addItem(lib, k)
        for w in (self.titre_serie, self.ponct_serie, self.ponct_tome):
            w.currentIndexChanged.connect(self._exemple)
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
        for w in (self.nb_lettres, self.decimales):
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
        g_titre = QGroupBox('Titrage des séries')
        f2 = QVBoxLayout(g_titre)
        f2.addWidget(self.titrage)
        self.structure = QWidget()
        gs = QGridLayout(self.structure)
        gs.setContentsMargins(0, 6, 0, 0)
        mot_lib = QLabel('selon la catégorie\n(ci-dessous)')
        mot_lib.setObjectName('aide')
        titre_lib = QLabel('« La disparition »')
        titre_lib.setObjectName('aide')
        for col, (entete, w) in enumerate([('Titre de la série', self.titre_serie), ('Ponctuation', self.ponct_serie),
                                           ('Mot du tome', mot_lib), ('Numérotation du tome', self.chiffres),
                                           ('Ponctuation', self.ponct_tome), ('Titre du tome', titre_lib)]):
            e = QLabel('<b>%d. %s</b>' % (col + 1, entete))
            gs.addWidget(e, 0, col)
            gs.addWidget(w, 1, col)
        gs.setColumnStretch(6, 1)
        f2.addWidget(self.structure)
        self.mots = QWidget()
        gm = QGridLayout(self.mots)
        gm.setContentsMargins(0, 6, 0, 0)
        gm.addWidget(QLabel('<b>Mot du tome</b>, par catégorie :'), 0, 0, 1, 10)
        for i, c in enumerate(CATEGORIES):
            r, col = 1 + i // 5, (i % 5) * 2
            gm.addWidget(QLabel(LIBELLES[c]), r, col)
            self.mots_tome[c].setMaximumWidth(110)
            gm.addWidget(self.mots_tome[c], r, col + 1)
        gm.setColumnStretch(10, 1)
        f2.addWidget(self.mots)
        self.apercu_titre = QLabel()
        self.apercu_titre.setObjectName('apercu')
        self.apercu_titre.setWordWrap(True)
        f2.addWidget(self.apercu_titre)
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
            self.mots_tome[c].setCurrentText(rg.mot_tome(c) or AUCUN)
            self.tomes_cote[c].setCurrentIndex(1 if rg.tome_en_cote(c) else 0)
        self.nb_lettres.setValue(rg.nb_lettres)
        self.decimales.setValue(rg.decimales_dewey)
        self.marque.setText(rg.marque_sans_dewey)
        self.orientation.setText(rg.dewey_orientation)
        self.vo.setChecked(rg.cote_vo)
        self.chiffres.setCurrentIndex(max(0, self.chiffres.findData(rg.chiffres_tome)))
        if self.chiffres.findData(rg.chiffres_tome) < 0:
            self.chiffres.setCurrentIndex(1)
        self.titrage.setCurrentIndex(max(0, self.titrage.findData(rg.titrage)))
        self.titre_serie.setCurrentIndex(0 if rg.titre_serie else 1)
        self.ponct_serie.setCurrentIndex(max(0, self.ponct_serie.findData(rg.ponctuation('ponct_serie'))))
        self.ponct_tome.setCurrentIndex(max(0, self.ponct_tome.findData(rg.ponctuation('ponct_tome'))))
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
        rg.mots_tome = {c: '' if self.mots_tome[c].currentText().strip() in (AUCUN, '')
                        else self.mots_tome[c].currentText().strip() for c in CATEGORIES}
        rg.tome_dans_cote = {c: bool(self.tomes_cote[c].currentData()) for c in CATEGORIES}
        rg.chiffres_tome = self.chiffres.currentData() or 2
        rg.titrage = self.titrage.currentData()
        rg.titre_serie = bool(self.titre_serie.currentData())
        rg.ponct_serie = self.ponct_serie.currentData()
        rg.ponct_tome = self.ponct_tome.currentData()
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
              ('BD', calculer_cote('BD', '', 'Goscinny', 'Astérix chez les Belges', 'Astérix', rg, '24')[0]),
              ('Documentaire', calculer_cote('DOC', dewey2(e['dewey'], rg.decimales_dewey),
                                             'Coppin', 'La Révolution', '', rg)[0]),
              ('Documentaire sans Dewey', calculer_cote('DOC', '', 'Curie', 'Radioactivité', '', rg)[0])]
        self.apercu.setText('Exemples : ' + ' · '.join('%s <b>%s</b>' % x for x in ex))
        compose = rg.titrage == COMPOSE
        self.structure.setEnabled(compose); self.mots.setEnabled(compose)
        if compose:
            ex_t = [('roman', titre_serie_exemple(rg, 'R', 'À la croisée des mondes', 2, 'La tour des anges')),
                    ('BD', titre_serie_exemple(rg, 'BD', 'Seuls', 5, 'La disparition')),
                    ('manga', titre_serie_exemple(rg, 'M', 'One Piece', 12, ''))]
            self.apercu_titre.setText('Exemples : ' + ' · '.join('%s <b>%s</b>' % x for x in ex_t))
        else:
            self.apercu_titre.setText('Le titre propre de la notice est repris tel quel (par exemple '
                                      '<b>La tour des anges</b>) ; la série reste dans le champ Collection.')

    def _apparence(self, _i):
        QSettings().setValue('apparence', self.apparence.currentData())
        self.apparence_changee.emit(self.apparence.currentData())

    def _enregistrer(self):
        self.reglages_changes.emit(self.lire())
        QMessageBox.information(self, 'Réglages', 'Réglages enregistrés. Les cotes du chantier ont été recalculées.')
