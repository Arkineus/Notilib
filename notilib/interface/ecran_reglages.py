"""Écran 4 : réglages du manuel de cotation du CDI."""
from __future__ import annotations

from PySide6.QtCore import QSettings, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget, QScrollArea, QFrame)

from PySide6.QtCore import Qt

from ..moteur.regles import calculer_cote, dewey2
from ..moteur.reglages import AUTEUR, CATEGORIES, LIBELLES, SERIE, TITRE, Reglages
from . import theme
from .commun import aide, principal, titre_ecran

MOTS_TOME = ('T.', 'Tome', 'Vol.', 'Volume')
AUCUN = '(aucun)'
# Largeur des colonnes du tableau des catégories (0 : se partagent la place restante).
LARGEURS = (0, 120, 0, 95, 170, 105, 95)
COLONNES = [
    ('Catégorie', 'Les catégories ajoutées par le CDI se renomment par un double-clic'),
    ('Famille', 'Catégorie de Notilib dont la catégorie ajoutée est une variante (nature, fiction…)'),
    ('Mots repères', 'Mots du genre ou de la collection qui rangent un livre dans cette catégorie'),
    ('Début de cote', ''),
    ('Lettres prises dans', ''),
    ('Mot du tome', 'Mot devant le numéro de tome dans le titre'),
    ('Tome en cote', 'Ajoute le numéro du tome à la fin de la cote : « BD DRO 1 »'),
]

ORIGINES = [(AUTEUR, 'Nom de l\'auteur'), (TITRE, 'Titre'), (SERIE, 'Nom de la série, sinon titre')]
EXEMPLE = {'auteur': 'Pullman', 'titre': 'Les royaumes du Nord', 'serie': 'À la croisée des mondes',
           'dewey': '944.036'}


class EcranReglages(QWidget):
    reglages_changes = Signal(object)
    apparence_changee = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('ecran')
        self.table = QTableWidget(0, len(COLONNES))
        self.table.setHorizontalHeaderLabels([c[0] for c in COLONNES])
        for i, (_t, bulle) in enumerate(COLONNES):
            self.table.horizontalHeaderItem(i).setToolTip(bulle)
        self.table.verticalHeader().setVisible(False)
        entete = self.table.horizontalHeader()
        for i, largeur in enumerate(LARGEURS):
            if largeur:
                entete.setSectionResizeMode(i, QHeaderView.Fixed)
                self.table.setColumnWidth(i, largeur)
            else:
                entete.setSectionResizeMode(i, QHeaderView.Stretch)
        self.table.itemChanged.connect(self._exemple)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.itemSelectionChanged.connect(self._maj_boutons)
        self.lignes = []   # une entrée par ligne du tableau : {'cle', 'perso', widgets…}
        self._rg = Reglages()
        self.b_ajouter = QPushButton('Ajouter une catégorie')
        self.b_ajouter.setToolTip('Nouvelle catégorie de votre plan de classement (roman historique, '
                                  'biographie…), variante d\'une catégorie existante')
        self.b_ajouter.clicked.connect(self._ajouter_categorie)
        self.b_supprimer = QPushButton('Supprimer la catégorie')
        self.b_supprimer.clicked.connect(self._supprimer_categorie)

        self.nb_lettres = QSpinBox(); self.nb_lettres.setRange(1, 6)
        self.decimales = QSpinBox(); self.decimales.setRange(0, 6)
        self.marque = QLineEdit(); self.marque.setMaxLength(3)
        self.orientation = QLineEdit()
        self.vo = QCheckBox('Coter en VO les romans, contes, poésies et pièces qui ne sont pas en français')
        self.chiffres = QSpinBox(); self.chiffres.setRange(1, 4)
        self.separateur = QComboBox()
        self.separateur.addItem('un point : « Seuls. T. 05. La disparition »', '. ')
        self.separateur.addItem('une virgule : « Seuls. T. 05, La disparition »', ', ')
        self.separateur.setMaximumWidth(360)
        self.separateur.currentIndexChanged.connect(self._exemple)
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
        hb = QHBoxLayout(); hb.addWidget(self.b_ajouter); hb.addWidget(self.b_supprimer); hb.addStretch()
        f.addRow(hb)
        f.addRow(aide('Une catégorie ajoutée est une variante d\'une catégorie de Notilib (sa famille) : '
                      'un livre de la famille y est rangé quand un de ses mots repères figure dans le genre '
                      'ou la collection indiqués par la notice (« policier », « fantasy »…). Sinon, '
                      'choisissez-la à la main à l\'étape Validation. Mots repères séparés par des virgules.'))
        f.addRow('Nombre de lettres', self.nb_lettres)
        f.addRow('Décimales de l\'indice Dewey', self.decimales)
        f.addRow('Signe devant la cote d\'un documentaire sans Dewey', self.marque)
        f.addRow('Dewey qui fait passer un documentaire en « Orientation »', self.orientation)
        f.addRow(self.vo)
        g_titre = QGroupBox('Titres des séries')
        f2 = QFormLayout(g_titre)
        f2.addRow(aide('Le mot devant le numéro de tome se choisit par catégorie, dans le tableau ci-dessus '
                       '(« (aucun) » : numéro seul, « Seuls. 05 »).'))
        f2.addRow('Chiffres du numéro de tome (2 : « 05 »)', self.chiffres)
        f2.addRow('Entre le numéro et le titre du tome', self.separateur)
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
        self._remplir_table(rg)
        self.nb_lettres.setValue(rg.nb_lettres)
        self.decimales.setValue(rg.decimales_dewey)
        self.marque.setText(rg.marque_sans_dewey)
        self.orientation.setText(rg.dewey_orientation)
        self.vo.setChecked(rg.cote_vo)
        self.chiffres.setValue(rg.chiffres_tome)
        self.separateur.setCurrentIndex(max(0, self.separateur.findData(rg.sep_tome())))
        cat = [s for s in rg.ordre_sources if s in ('BnF', 'Sudoc')]
        self.ordre.setCurrentIndex(1 if cat[:1] == ['Sudoc'] else 0)
        self.openlibrary.setChecked('Open Library' in rg.ordre_sources)
        self.googlebooks.setChecked('Google Books' in rg.ordre_sources)
        self.cle_gb.setText(rg.cle_google_books)
        self.enrichir.setChecked(rg.enrichir)
        self._exemple()

    def lire(self):
        rg = Reglages.depuis_dict(self._rg.vers_dict())   # garde ce que l'écran ne montre pas
        self._lire_table(rg)
        rg.nb_lettres = self.nb_lettres.value()
        rg.decimales_dewey = self.decimales.value()
        rg.marque_sans_dewey = self.marque.text().strip()
        rg.dewey_orientation = self.orientation.text().strip()
        rg.cote_vo = self.vo.isChecked()
        rg.chiffres_tome = self.chiffres.value()
        rg.separateur_tome = self.separateur.currentData()
        rg.ordre_sources = list(self.ordre.currentData()) + \
            (['Open Library'] if self.openlibrary.isChecked() else []) + \
            (['Google Books'] if self.googlebooks.isChecked() else [])
        rg.cle_google_books = self.cle_gb.text().strip()
        rg.enrichir = self.enrichir.isChecked()
        return rg

    # -------------------------------------------------------------- tableau des catégories
    def _remplir_table(self, rg, choisir=None):
        self._remplissage = True
        self.table.setRowCount(0)
        self.lignes = []
        for r, (c, lib) in enumerate(rg.categories()):
            p = rg.perso(c)
            self.table.insertRow(r)
            ligne = {'cle': c, 'perso': p is not None}
            it = QTableWidgetItem(lib)
            if p is None:
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            else:
                it.setToolTip('Catégorie ajoutée par le CDI : double-cliquez pour la renommer')
            self.table.setItem(r, 0, it)
            if p is None:
                fam = QLabel('—'); fam.setAlignment(Qt.AlignCenter)
                mots = QLabel('—'); mots.setAlignment(Qt.AlignCenter)
            else:
                fam = QComboBox()
                for k in CATEGORIES:
                    fam.addItem(LIBELLES[k], k)
                fam.setCurrentIndex(max(0, fam.findData(p.get('famille'))))
                fam.currentIndexChanged.connect(self._exemple)
                mots = QLineEdit(', '.join(p.get('mots') or []))
                mots.setCursorPosition(0)
                mots.setPlaceholderText('aucun : choix à la main')
                mots.setToolTip('Mots cherchés dans le genre (608, 606) et la collection de la notice, '
                                'sans tenir compte des accents ni des majuscules')
                ligne.update(famille=fam, mots=mots)
            self.table.setCellWidget(r, 1, fam)
            self.table.setCellWidget(r, 2, mots)
            pre = QLineEdit(rg.prefixe(c))
            if rg.famille(c) == 'DOC':
                pre.setPlaceholderText('indice Dewey')
            pre.textChanged.connect(self._exemple)
            self.table.setCellWidget(r, 3, pre)
            o = QComboBox()
            for k, l in ORIGINES:
                o.addItem(l, k)
            o.setCurrentIndex(max(0, o.findData(rg.origine_lettres(c))))
            o.currentIndexChanged.connect(self._exemple)
            self.table.setCellWidget(r, 4, o)
            t = QComboBox(); t.setEditable(True); t.addItems((AUCUN,) + MOTS_TOME)
            t.setToolTip('Titre d\'un tome de série : « Seuls. T. 05 », « Seuls. Tome 05 » '
                         'ou « Seuls. 05 » avec (aucun). Choisissez ou tapez le mot.')
            t.setCurrentText(rg.mot_tome(c) or AUCUN)
            t.currentTextChanged.connect(self._exemple)
            self.table.setCellWidget(r, 5, t)
            cb = QComboBox()
            cb.addItem('non', False); cb.addItem('oui', True)
            cb.setCurrentIndex(1 if rg.tome_en_cote(c) else 0)
            cb.setToolTip('Ajoute le numéro du tome à la fin de la cote : « BD DRO 1 »')
            cb.currentIndexChanged.connect(self._exemple)
            self.table.setCellWidget(r, 6, cb)
            ligne.update(prefixe=pre, origine=o, mot=t, tome=cb)
            self.lignes.append(ligne)
            if choisir == c:
                self.table.selectRow(r)
        self.table.setMinimumHeight(self.table.verticalHeader().length() + 40)
        self._remplissage = False
        self._maj_boutons()

    def _lire_table(self, rg):
        if not self.lignes:   # tableau pas encore rempli : rien à lire
            return
        perso = []
        for r, l in enumerate(self.lignes):
            c = l['cle']
            if l['perso']:
                ancien = self._rg.perso(c) or {}
                lib = (self.table.item(r, 0).text() if self.table.item(r, 0) else '').strip()
                mots = [m.strip() for m in l['mots'].text().split(',') if m.strip()]
                perso.append(dict(ancien, cle=c, libelle=lib or ancien.get('libelle') or c,
                                  famille=l['famille'].currentData(), mots=mots))
            rg.prefixes[c] = l['prefixe'].text().strip()
            rg.lettres_depuis[c] = l['origine'].currentData()
            mot = l['mot'].currentText().strip()
            rg.mots_tome[c] = '' if mot == AUCUN else mot
            rg.tome_dans_cote[c] = bool(l['tome'].currentData())
        rg.categories_perso = perso
        # réglages des catégories supprimées : inutile de les garder
        gardees = set(CATEGORIES) | {p['cle'] for p in perso}
        for d in (rg.prefixes, rg.lettres_depuis, rg.mots_tome, rg.tome_dans_cote):
            for k in [k for k in d if k not in gardees]:
                del d[k]

    def ligne(self, cle):
        """Widgets de la ligne d'une catégorie (prefixe, origine, mot, tome…)."""
        return next(l for l in self.lignes if l['cle'] == cle)

    def _ligne_choisie(self):
        r = self.table.currentRow()
        sel = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        return r if sel and 0 <= r < len(self.lignes) else -1

    def _maj_boutons(self):
        r = self._ligne_choisie()
        self.b_supprimer.setEnabled(r >= 0 and self.lignes[r]['perso'])

    def _ajouter_categorie(self):
        rg = self.lire()
        r = self._ligne_choisie()
        fam = rg.famille(self.lignes[r]['cle']) if r >= 0 else 'R'
        cle = rg.nouvelle_cle(fam)
        rg.categories_perso.append({'cle': cle, 'libelle': 'Nouvelle catégorie', 'famille': fam, 'mots': []})
        for d, v in ((rg.prefixes, rg.prefixe(fam)), (rg.lettres_depuis, rg.origine_lettres(fam)),
                     (rg.mots_tome, rg.mot_tome(fam)), (rg.tome_dans_cote, rg.tome_en_cote(fam))):
            d[cle] = v
        self._rg = rg
        self._remplir_table(rg, choisir=cle)
        r = next(i for i, l in enumerate(self.lignes) if l['cle'] == cle)
        self.table.editItem(self.table.item(r, 0))
        self._exemple()

    def _supprimer_categorie(self):
        r = self._ligne_choisie()
        if r < 0 or not self.lignes[r]['perso']:
            return
        rg = self.lire()
        cle = self.lignes[r]['cle']
        rg.categories_perso = [p for p in rg.categories_perso if p['cle'] != cle]
        self._rg = rg
        self._remplir_table(rg)
        self._exemple()

    def _exemple(self, *_):
        if getattr(self, '_remplissage', False):
            return
        rg = self.lire()
        e = EXEMPLE
        ex = [('Roman', calculer_cote('R', '', e['auteur'], e['titre'], '', rg)[0]),
              ('BD', calculer_cote('BD', '', 'Goscinny', 'Astérix chez les Belges', 'Astérix', rg, '24')[0]),
              ('Documentaire', calculer_cote('DOC', dewey2(e['dewey'], rg.decimales_dewey),
                                             'Coppin', 'La Révolution', '', rg)[0]),
              ('Documentaire sans Dewey', calculer_cote('DOC', '', 'Curie', 'Radioactivité', '', rg)[0])]
        def tome(cat, n):
            mot = rg.mot_tome(cat)
            return (mot + ' ' if mot else '') + '%0*d' % (rg.chiffres_tome, n)
        sep = rg.sep_tome()
        self.apercu.setText('Exemples : ' + ' · '.join('%s <b>%s</b>' % x for x in ex) +
                            '<br>Titres de série : roman <b>À la croisée des mondes. %s%sLa tour des anges</b>'
                            ' · BD <b>Seuls. %s%sLa disparition</b> · manga <b>One Piece. %s</b>' % (
                                tome('R', 2), sep, tome('BD', 5), sep, tome('M', 12)))

    def _apparence(self, _i):
        QSettings().setValue('apparence', self.apparence.currentData())
        self.apparence_changee.emit(self.apparence.currentData())

    def _enregistrer(self):
        self.reglages_changes.emit(self.lire())
        QMessageBox.information(self, 'Réglages', 'Réglages enregistrés. Les cotes du chantier ont été recalculées.')
