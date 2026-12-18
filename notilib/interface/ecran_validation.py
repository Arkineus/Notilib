"""Écran 2 : validation des notices, livre par livre.

À gauche la liste des livres avec un voyant ; à droite la notice du livre choisi,
présentée comme dans BCDI : onglet « Description bibliographique » (champs bleus) et
onglet « Analyse documentaire » (champs jaunes), avec les mêmes noms de champs.

La « Notice de départ » choisit la version exportée : Notilib (proposition du logiciel,
selon le plan de classement), ou la notice BnF, Sudoc, Open Library, Google Books telle
que le catalogue l'a donnée. Toutes les versions se corrigent ; les champs modifiés à la
main apparaissent en bleu. Les corrections sont enregistrées dès qu'on quitte le champ.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit,
                               QPushButton, QScrollArea, QSplitter, QTabWidget, QToolButton, QVBoxLayout,
                               QWidget)

from ..moteur.reglages import CATEGORIES, Reglages
from . import modele as M
from .commun import LEGENDE, carte, pastille, principal, titre_ecran
from .theme import repolir

FILTRES = [('Tous les livres', None), ('À traiter (orange et rouge)', {M.ORANGE, M.ROUGE}),
           ('Points à vérifier (orange)', {M.ORANGE}), ('Incomplets ou introuvables (rouge)', {M.ROUGE}),
           ('Sans remarque (vert)', {M.VERT}), ('À revoir plus tard', {M.A_REVOIR}), ('Validés', {M.VALIDE})]

# Disposition des onglets, ligne par ligne : (clé, largeur du champ en colonnes) ;
# la grille a 6 colonnes, chaque libellé en occupe une.
DESCRIPTION = [
    [('type_notice', 1), ('support', 1), ('typedoc', 1)],
    [('title', 3), ('significatif', 1)],
    [('auts', 2), ('fonctions', 2)],
    [('year', 1), ('edition', 1), ('standard', 1)],
    [('code_barre', 1), ('isbn', 1), ('no_normalise', 1)],
    [('langs', 1), ('cout', 1), ('issn', 1)],
    [('pubs', 5)],
    [('coll', 3), ('collno', 1)],
    [('collation', 5)],
    [('notes', 5)],
    [('temporaire', 1), ('catalogue', 1)],
]
ANALYSE = [
    [('cat', 1), ('cote', 1), ('dewey', 1)],
    [('types_nature', 1), ('natures', 3)],
    [('resume', 5)],
    [('descripteurs', 2), ('kw', 2)],
    [('disciplines', 5)],
    [('niveaux', 2), ('publics', 2)],
    [('centres', 5)],
    [('genres', 5)],
    [('divers', 2), ('date_per', 2)],
]
MULTI = {'title': 46, 'notes': 54, 'resume': 120, 'kw': 54, 'descripteurs': 54, 'auts': 70}
AIDE = {
    'auts': 'Un auteur par ligne : « Nom, Prénom ». La fonction se met à la même ligne dans Fonctions.',
    'fonctions': 'Fonction de chaque auteur, une par ligne (Auteur, Illustrateur, Traducteur…)',
    'cote': 'Proposition de cote pour les exemplaires, calculée selon le plan de classement',
    'cat': 'Catégorie du plan de classement : elle détermine la cote, la nature et le type de nature',
    'descripteurs': 'Descripteurs Motbis, saisis à la main, séparés par « / »',
    'isbn': 'L\'ISBN identifie le livre dans le chantier : il ne se modifie pas',
}
VERSIONS = {M.NOTILIB: 'Notilib (proposition selon le plan de classement)'}


class _Texte(QPlainTextEdit):
    """Zone de texte sur plusieurs lignes qui signale la sortie du champ."""
    quitte = Signal()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.quitte.emit()


def _lire(w):
    if isinstance(w, QComboBox):
        return w.currentText() if w.isEditable() else w.currentData()
    if isinstance(w, QPlainTextEdit):
        return w.toPlainText()
    return w.text()


def _ecrire(w, texte):
    if isinstance(w, QComboBox):
        if w.isEditable():
            w.setCurrentText(texte or '')
            w.lineEdit().setCursorPosition(0)
        else:
            w.setCurrentIndex(max(0, w.findData(texte or '')))
    elif isinstance(w, QPlainTextEdit):
        w.setPlainText(texte or '')
    else:
        w.setText(texte or '')
        w.setCursorPosition(0)


class EcranValidation(QWidget):
    etats_changes = Signal()
    livres_changes = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('ecran')
        self.modele = None
        self.isbn = None
        self.version = None
        self._chargement = False
        self._affiche = {}

        # --- liste
        self.filtre = QComboBox()
        for lib, _ in FILTRES:
            self.filtre.addItem(lib)
        self.filtre.currentIndexChanged.connect(self.remplir_liste)
        self.cherche = QLineEdit()
        self.cherche.setPlaceholderText('Chercher un titre, une cote, un ISBN…')
        self.cherche.setClearButtonEnabled(True)
        self.cherche.textChanged.connect(self.remplir_liste)
        self.liste = QListWidget()
        self.liste.setObjectName('livres')
        self.liste.setUniformItemSizes(True)
        self.liste.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.liste.setToolTip('Ctrl+clic ou Maj+clic pour sélectionner plusieurs livres, '
                              'Ctrl+A pour tous ; clic droit pour agir sur la sélection')
        self.liste.currentItemChanged.connect(self._choisi)
        self.liste.itemSelectionChanged.connect(self._maj_groupe)
        # actions sur plusieurs livres : bouton sous la liste et clic droit
        self.a_selection = QAction('Valider la sélection', self)
        self.a_selection.triggered.connect(lambda: self._valider_groupe('selection'))
        self.a_rouvrir_sel = QAction('Remettre la sélection à valider', self)
        self.a_rouvrir_sel.triggered.connect(lambda: self._valider_groupe('selection', 'a_valider'))
        self.a_retirer = QAction('Retirer la sélection du chantier…', self)
        self.a_retirer.setShortcut(QKeySequence.Delete)
        self.a_retirer.setShortcutContext(Qt.WidgetShortcut)
        self.a_retirer.triggered.connect(lambda: self._retirer())
        self.liste.addAction(self.a_retirer)
        self.liste.setContextMenuPolicy(Qt.CustomContextMenu)
        self.liste.customContextMenuRequested.connect(self._menu_liste)
        self.b_groupe = QToolButton()
        self.b_groupe.setText('Plusieurs livres…')
        self.b_groupe.setToolTip('Valider, remettre à valider ou retirer plusieurs livres d\'un coup')
        self.b_groupe.setPopupMode(QToolButton.InstantPopup)
        self.b_groupe.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.b_groupe.setSizePolicy(self.filtre.sizePolicy())
        menu = QMenu(self.b_groupe)
        menu.addActions([self.a_selection, self.a_rouvrir_sel, self.a_retirer])
        menu.addSeparator()
        menu.addAction('Valider tous les livres de la liste affichée', lambda: self._valider_groupe('affiches'))
        menu.addAction('Remettre tous les livres de la liste affichée à valider',
                       lambda: self._valider_groupe('affiches', 'a_valider'))
        menu.addSeparator()
        menu.addAction('Valider les livres sans remarque (vert)', lambda: self._valider_groupe('verts'))
        menu.addAction('Valider tout sauf les incomplets (vert et orange)',
                       lambda: self._valider_groupe('complets'))
        self.b_groupe.setMenu(menu)
        gauche = QWidget()
        lg = QVBoxLayout(gauche); lg.setContentsMargins(0, 0, 0, 0)
        lg.addWidget(self.filtre); lg.addWidget(self.cherche); lg.addWidget(self.liste, 1)
        lg.addWidget(self.b_groupe)

        # --- en-tête de la notice
        self.entete = QLabel()
        self.entete.setWordWrap(True)
        self.entete.setTextFormat(Qt.RichText)
        self.entete.setOpenExternalLinks(True)
        self.entete.setObjectName('enteteNotice')
        self.source = QComboBox()
        self.source.setMinimumWidth(260)
        self.source.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.source.activated.connect(self._source_choisie)
        self.b_annuler = QPushButton('Annuler mes modifications')
        self.b_annuler.setToolTip('Revenir à la version telle qu\'elle a été calculée ou récupérée')
        self.b_annuler.clicked.connect(self._annuler)
        self.remarques = QLabel()
        self.remarques.setWordWrap(True)
        self.remarques.setObjectName('remarques')

        # --- onglets BCDI
        self.editeurs, self.libelles = {}, {}
        self.onglets = QTabWidget()
        self.onglets.addTab(self._onglet(DESCRIPTION, 'desc'), 'Description bibliographique')
        self.onglets.addTab(self._onglet(ANALYSE, 'analyse'), 'Analyse documentaire')

        self.b_valider = QPushButton('Valider et passer au suivant')
        self.b_valider.setToolTip('Ctrl+Entrée')
        principal(self.b_valider)
        self.b_valider.clicked.connect(lambda: self._marquer('validee'))
        self.b_revoir = QPushButton('À revoir plus tard')
        self.b_revoir.clicked.connect(lambda: self._marquer('a_revoir'))
        self.b_rouvrir = QPushButton('Remettre à valider')
        self.b_rouvrir.clicked.connect(self._rouvrir)
        QShortcut(QKeySequence('Ctrl+Return'), self, activated=self.b_valider.click)
        QShortcut(QKeySequence('Ctrl+Enter'), self, activated=self.b_valider.click)

        h = QHBoxLayout()
        h.addWidget(QLabel('Notice de départ :')); h.addWidget(self.source); h.addWidget(self.b_annuler)
        h.addStretch()
        boutons = QHBoxLayout()
        boutons.addWidget(self.b_rouvrir); boutons.addStretch()
        boutons.addWidget(self.b_revoir); boutons.addWidget(self.b_valider)
        self.droite = QWidget()
        ld = QVBoxLayout(self.droite); ld.setContentsMargins(0, 0, 0, 0); ld.setSpacing(8)
        ld.addWidget(carte(self.entete, h, marges=10))
        ld.addWidget(self.remarques)
        ld.addWidget(self.onglets, 1)
        ld.addLayout(boutons)
        self.vide = QLabel('Ajoutez des ISBN et lancez la recherche : les livres apparaîtront ici.')
        self.vide.setAlignment(Qt.AlignCenter)

        sp = QSplitter()
        sp.addWidget(gauche); sp.addWidget(self.droite)
        sp.setStretchFactor(1, 3)
        sp.setSizes([260, 900])
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(10)
        lay.addWidget(titre_ecran('Validation des notices'))
        lay.addWidget(sp, 1)
        lay.addWidget(self.vide)

    # -------------------------------------------------------------- construction des onglets
    def _editeur(self, cle):
        typ = M.TYPES.get(cle, 'liste' if cle == 'fonctions' else 'ligne')
        if typ == 'categorie':
            w = QComboBox()
            self._remplir_categories(w, '')
            w.activated.connect(lambda _i, k=cle: self._enregistrer(k))
        elif typ == 'ouinon':
            w = QComboBox()
            w.addItem('Oui', 'Oui'); w.addItem('Non', 'Non')
            w.activated.connect(lambda _i, k=cle: self._enregistrer(k))
        elif typ == 'choix':
            w = QComboBox(); w.setEditable(True)
            w.addItems(M.CHOIX[cle])
            w.activated.connect(lambda _i, k=cle: self._enregistrer(k))
            w.lineEdit().editingFinished.connect(lambda k=cle: self._enregistrer(k))
        elif cle in MULTI or cle == 'fonctions':
            w = _Texte()
            w.setTabChangesFocus(True)
            w.setFixedHeight(MULTI.get(cle, MULTI['auts']))
            w.quitte.connect(lambda k=cle: self._enregistrer(k))
        else:
            w = QLineEdit()
            if typ == 'lecture':
                w.setReadOnly(True)
            w.editingFinished.connect(lambda k=cle: self._enregistrer(k))
        w.setMinimumWidth(50)
        if isinstance(w, QComboBox):
            w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            w.setMinimumContentsLength(12 if typ in ('choix', 'categorie') else 4)
        if typ == 'liste' and cle not in AIDE:
            w.setToolTip('Plusieurs valeurs séparées par « / »')
        if cle in AIDE:
            w.setToolTip(AIDE[cle])
        return w

    def _onglet(self, lignes, nom):
        page = QWidget()
        page.setProperty('onglet', nom)
        g = QGridLayout(page)
        g.setHorizontalSpacing(8); g.setVerticalSpacing(7)
        for r, ligne in enumerate(lignes):
            col = 0
            for cle, larg in ligne:
                l = QLabel('Fonctions' if cle == 'fonctions' else M.LIBELLE[cle])
                l.setAlignment(Qt.AlignRight | Qt.AlignTop if cle in MULTI or cle == 'fonctions'
                               else Qt.AlignRight | Qt.AlignVCenter)
                if cle in MULTI or cle == 'fonctions':
                    l.setContentsMargins(0, 5, 0, 0)
                w = self._editeur(cle)
                self.editeurs[cle] = w
                self.libelles[cle] = l
                champ = w
                if cle == 'cote':
                    b = QPushButton('Recalculer')
                    b.setMinimumWidth(0)
                    b.setToolTip('Efface la cote saisie à la main et la recalcule selon le plan de classement')
                    b.clicked.connect(self._recalculer_cote)
                    self.b_recalculer = b
                    hb = QHBoxLayout(); hb.setContentsMargins(0, 0, 0, 0); hb.addWidget(w, 1); hb.addWidget(b)
                    champ = QWidget(); champ.setLayout(hb)
                g.addWidget(l, r, col)
                g.addWidget(champ, r, col + 1, 1, larg)
                col += 1 + larg
        for c in range(6):
            g.setColumnStretch(c, 0 if c % 2 == 0 else 1)
        g.setRowStretch(len(lignes), 1)
        defil = QScrollArea(); defil.setWidgetResizable(True); defil.setWidget(page)
        defil.setFrameShape(QFrame.NoFrame)
        defil.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        return defil

    def _remplir_categories(self, w, cat):
        """Catégories du plan de classement (celles ajoutées par le CDI comprises),
        décalées sous leur famille."""
        rg = self.modele.reglages if getattr(self, 'modele', None) else Reglages()
        items = [('—', '')] + [(lib if c in CATEGORIES else '    ' + lib, c) for c, lib in rg.categories()]
        if cat and cat not in [c for _l, c in items]:
            items.append((rg.libelle(cat) + ' (supprimée des réglages)', cat))
        if [(w.itemText(i), w.itemData(i)) for i in range(w.count())] == items:
            return
        w.blockSignals(True)
        w.clear()
        for lib, c in items:
            w.addItem(lib, c)
        w.blockSignals(False)

    # -------------------------------------------------------------- liste
    def charger(self, modele):
        self.modele = modele
        self.isbn = None
        self.remplir_liste()

    def _texte_ligne(self, isbn):
        if not self.modele.trouve(isbn):
            fait = isbn in self.modele.reponses
            return '%s — %s' % (isbn, 'introuvable' if fait else 'pas encore cherché')
        n = self.modele.notice(isbn)
        return '%s — %s' % (n['cote'] or '(sans cote)', n['title'] or isbn)

    def remplir_liste(self):
        if not self.modele:
            return
        voulu = FILTRES[self.filtre.currentIndex()][1]
        texte = self.cherche.text().strip().lower()
        garde = self.isbn
        self.liste.blockSignals(True)
        self.liste.clear()
        compte = {}
        actuel = None
        for isbn in self.modele.isbns:
            v = self.modele.voyant(isbn)
            compte[v] = compte.get(v, 0) + 1
            if voulu and v not in voulu:
                continue
            lib = self._texte_ligne(isbn)
            if texte and texte not in lib.lower() and texte not in isbn:
                continue
            it = QListWidgetItem(pastille(v), lib)
            it.setData(Qt.UserRole, isbn)
            it.setToolTip(LEGENDE[v])
            self.liste.addItem(it)
            if isbn == garde:
                actuel = it
        self.liste.blockSignals(False)
        # nombre de livres dans chaque filtre, affiché dans la liste déroulante
        for i, (lib, voyants) in enumerate(FILTRES):
            nb = len(self.modele.isbns) if voyants is None else sum(compte.get(v, 0) for v in voyants)
            self.filtre.setItemText(i, '%s — %d' % (lib, nb))
        vide = not self.modele.isbns
        self.vide.setVisible(vide)
        self.droite.setEnabled(not vide)
        if actuel is not None:
            self.liste.setCurrentItem(actuel)
        elif self.liste.count():
            self.liste.setCurrentRow(0)
        else:
            self.isbn = None
            self._afficher()

    def _maj_ligne(self, isbn):
        for r in range(self.liste.count()):
            it = self.liste.item(r)
            if it.data(Qt.UserRole) == isbn:
                v = self.modele.voyant(isbn)
                it.setIcon(pastille(v)); it.setText(self._texte_ligne(isbn)); it.setToolTip(LEGENDE[v])
                return

    # -------------------------------------------------------------- validation groupée
    def _isbns_liste(self, seulement_selection=False):
        items = self.liste.selectedItems() if seulement_selection else \
            [self.liste.item(r) for r in range(self.liste.count())]
        return [it.data(Qt.UserRole) for it in items]

    def _maj_groupe(self):
        n = len(self.liste.selectedItems())
        compte = ' (%d)' % n if n else ''
        self.a_selection.setText('Valider la sélection' + compte)
        self.a_rouvrir_sel.setText('Remettre la sélection à valider' + compte)
        self.a_retirer.setText('Retirer la sélection du chantier%s…' % compte)
        for a in (self.a_selection, self.a_rouvrir_sel, self.a_retirer):
            a.setEnabled(n > 0)
        self._maj_rouvrir()

    def _maj_rouvrir(self):
        """Le bouton « Remettre à valider » agit sur toute la sélection quand elle compte
        plusieurs livres, sinon sur la notice affichée."""
        if not self.modele:
            return
        sel = self._isbns_liste(True)
        if len(sel) > 1:
            n = sum(1 for i in sel if self.modele.chantier.etat(i) != 'a_valider')
            self.b_rouvrir.setText('Remettre la sélection à valider (%d)' % n)
            self.b_rouvrir.setVisible(n > 0)
        else:
            self.b_rouvrir.setText('Remettre à valider')
            self.b_rouvrir.setVisible(bool(self.isbn) and
                                      self.modele.chantier.etat(self.isbn) in ('validee', 'a_revoir'))

    def _rouvrir(self):
        if len(self._isbns_liste(True)) > 1:
            self._valider_groupe('selection', 'a_valider')
        else:
            self._marquer('a_valider', suivant=False)

    def _menu_liste(self, pos):
        if not self.liste.selectedItems():
            return
        menu = QMenu(self.liste)
        menu.addActions([self.a_selection, self.a_rouvrir_sel])
        menu.addSeparator()
        menu.addAction(self.a_retirer)
        menu.exec(self.liste.viewport().mapToGlobal(pos))

    def _retirer(self, confirmer=True):
        """Retire les livres sélectionnés du chantier (notices, réponses et corrections)."""
        if not self.modele:
            return
        isbns = self._isbns_liste(True)
        if not isbns:
            return
        self._tout_enregistrer()
        if confirmer:
            n = len(isbns)
            q = ('Retirer %d livre%s du chantier ?\n\nLeurs notices et vos corrections seront '
                 'effacées. Pour les retrouver, il faudra saisir de nouveau leur ISBN et relancer '
                 'la recherche.' % (n, 's' if n > 1 else ''))
            if QMessageBox.question(self, 'Retirer du chantier', q) != QMessageBox.Yes:
                return
        # le livre suivant le dernier retiré devient le livre affiché
        rangs = [r for r in range(self.liste.count()) if self.liste.item(r).isSelected()]
        suivant = None
        for r in range(max(rangs) + 1, self.liste.count()):
            suivant = self.liste.item(r).data(Qt.UserRole)
            break
        if suivant is None:
            for r in range(min(rangs) - 1, -1, -1):
                suivant = self.liste.item(r).data(Qt.UserRole)
                break
        for isbn in isbns:
            self.modele.chantier.retirer(isbn)
        self.modele.rafraichir()
        self.isbn = suivant
        self.remplir_liste()
        self.livres_changes.emit()

    def livres_pour(self, quoi):
        """ISBN concernés par une validation groupée, sans ceux déjà validés."""
        m = self.modele
        if quoi == 'selection':
            isbns = self._isbns_liste(True)
        elif quoi == 'affiches':
            isbns = self._isbns_liste()
        else:
            voulus = {M.VERT} if quoi == 'verts' else {M.VERT, M.ORANGE}
            isbns = [i for i in m.isbns if m.voyant(i) in voulus]
        return [i for i in isbns if m.chantier.etat(i) != 'validee']

    def _valider_groupe(self, quoi, etat='validee', confirmer=True):
        if not self.modele:
            return
        self._tout_enregistrer()
        if etat == 'validee':
            isbns = self.livres_pour(quoi)
        else:
            isbns = [i for i in self._isbns_liste(quoi == 'selection')
                     if self.modele.chantier.etat(i) != 'a_valider']
        if not isbns:
            QMessageBox.information(self, 'Validation', 'Aucun livre à changer.') if confirmer else None
            return
        if etat == 'validee':
            rouges = sum(1 for i in isbns if self.modele.voyant(i) == M.ROUGE)
            question = 'Valider %d livre%s ?' % (len(isbns), 's' if len(isbns) > 1 else '')
            if rouges:
                question += ('\n\nAttention : %d d\'entre eux %s incomplet%s ou introuvable%s (voyant rouge).'
                             % (rouges, 'est' if rouges == 1 else 'sont', '' if rouges == 1 else 's',
                                '' if rouges == 1 else 's'))
        else:
            question = 'Remettre %d livre%s à valider ?' % (len(isbns), 's' if len(isbns) > 1 else '')
        if confirmer and QMessageBox.question(self, 'Validation', question) != QMessageBox.Yes:
            return
        self.modele.chantier.valider_plusieurs(isbns, etat)
        self.remplir_liste()
        self.etats_changes.emit()

    def _choisi(self, item, _avant=None):
        self._tout_enregistrer()
        self.isbn = item.data(Qt.UserRole) if item else None
        self._afficher()

    # -------------------------------------------------------------- notice
    def _texte_editeur(self, cle):
        if cle == 'auts':
            noms = [l.strip() for l in self.editeurs['auts'].toPlainText().splitlines()]
            roles = [l.strip() for l in self.editeurs['fonctions'].toPlainText().splitlines()]
            return '\n'.join('%s (%s)' % (n, roles[i] if i < len(roles) and roles[i] else 'Auteur')
                             for i, n in enumerate(noms) if n)
        return _lire(self.editeurs[cle])

    def _cles(self):
        return [k for k in self.editeurs if k not in ('fonctions', 'isbn')]

    def _afficher(self):
        self._chargement = True
        isbn = self.isbn
        self.onglets.setEnabled(isbn is not None)
        if isbn is None:
            self.entete.setText('')
            self.remarques.hide()
            self._maj_rouvrir()
            self._chargement = False
            return
        m = self.modele
        self.version = m.version_choisie(isbn)
        vs = m.versions(isbn)
        n = m.notice(isbn, self.version)
        corr = set(n.get('corrige') or [])
        liens = ['<a href="https://catalogue.bnf.fr/ark:/12148/%s">notice BnF</a>' % n['ark']] if n.get('ark') else []
        liens += ['<a href="%s">notice %s</a>' % (l, 'Sudoc' if 'sudoc' in l else n.get('src', ''))
                  for l in n.get('liens', [])]
        via = ' (trouvée par son ISBN-10 %s)' % n['via'] if n.get('via') else ''
        self.entete.setText('<div style="font-size:13pt; font-weight:700">%s</div>'
                            '<div>ISBN %s%s%s</div>' % (
            _html(n['title'] or 'Livre introuvable : saisissez la notice à la main'), isbn, via,
            (' · ' + ' · '.join(liens)) if liens else ''))
        self.source.clear()
        for s in vs:
            lib = VERSIONS.get(s, 'Notice %s (telle que récupérée)' % s)
            if m.chantier.corrections(isbn, s):
                lib += ' — modifiée'
            self.source.addItem(lib, s)
        if not vs:
            self.source.addItem('Saisie manuelle', M.MANUELLE)
        self.source.setCurrentIndex(max(0, self.source.findData(self.version)))
        self.source.setEnabled(len(vs) > 1)
        self.b_recalculer.setEnabled(self.version in (M.NOTILIB, M.MANUELLE))
        if n['flags']:
            self.remarques.setText('<b>Points à vérifier</b><br>' + '<br>'.join('• ' + _html(f) for f in n['flags']))
            self.remarques.show()
        else:
            self.remarques.hide()
        for cle in self.editeurs:
            w = self.editeurs[cle]
            if cle == 'fonctions':
                continue
            if cle == 'auts':
                auts = n.get('auts') or []
                w.setPlainText('\n'.join(a['name'] for a in auts))
                self.editeurs['fonctions'].setPlainText('\n'.join(a.get('role') or 'Auteur' for a in auts))
            elif M.TYPES[cle] in ('categorie', 'ouinon'):
                if M.TYPES[cle] == 'categorie':
                    self._remplir_categories(w, n.get(cle) or '')
                _ecrire(w, n.get(cle) or '')
            else:
                _ecrire(w, M.vers_texte(cle, n.get(cle)))
            modifie = cle in corr
            for x in ((w, self.libelles[cle], self.editeurs['fonctions'], self.libelles['fonctions'])
                      if cle == 'auts' else (w, self.libelles[cle])):
                if x.property('modifie') != modifie:
                    x.setProperty('modifie', modifie)
                    repolir(x)
            self.libelles[cle].setToolTip(self._autres_versions(cle, vs, n, modifie))
        self._affiche = {cle: self._texte_editeur(cle) for cle in self._cles()}
        etat = m.chantier.etat(isbn)
        self._maj_rouvrir()
        self.b_annuler.setEnabled(bool(corr))
        self._chargement = False

    def _autres_versions(self, cle, vs, n, modifie):
        """Infobulle du libellé : valeur du champ dans les autres versions (pour comparer)."""
        lignes = ['Modifié à la main'] if modifie else []
        ici = M.vers_texte(cle, n.get(cle))
        for s, v in vs.items():
            if s == self.version:
                continue
            t = M.vers_texte(cle, v.get(cle))
            if t and t != ici:
                lignes.append('%s : %s' % (s, t if len(t) < 160 else t[:157] + '…'))
        return '\n'.join(lignes)

    def _valeur(self, cle):
        if M.TYPES[cle] in ('categorie', 'ouinon'):
            return self.editeurs[cle].currentData()
        return M.depuis_texte(cle, self._texte_editeur(cle), self.modele.notice(self.isbn, self.version).get(cle))

    def _enregistrer(self, cle):
        """Un champ vient d'être quitté : enregistre tout le formulaire (pour ne rien perdre
        de ce qui a été tapé ailleurs) puis réaffiche la notice (cote recalculée…)."""
        if self._chargement or self.isbn is None:
            return
        if self._tout_enregistrer():
            self._afficher()

    def _enregistrer_champ(self, cle):
        """N'enregistre que ce que la documentaliste a réellement modifié depuis l'affichage :
        une cote recalculée par un autre champ ne doit pas devenir une « cote saisie »."""
        if self._texte_editeur(cle) == self._affiche.get(cle):
            return False
        n = self.modele.notice(self.isbn, self.version)
        val = self._valeur(cle)
        self._affiche[cle] = self._texte_editeur(cle)
        if M.vers_texte(cle, val) == M.vers_texte(cle, n.get(cle)):
            return False
        self.modele.corriger(self.isbn, cle, val, self.version)
        return True

    def _tout_enregistrer(self):
        if self.isbn is None or self._chargement:
            return False
        change = False
        for cle in self._cles():
            change |= self._enregistrer_champ(cle)
        if change:
            self._maj_ligne(self.isbn)
        return change

    def _recalculer_cote(self):
        self._tout_enregistrer()
        self.modele.corriger(self.isbn, 'cote', None, self.version)
        self._afficher(); self._maj_ligne(self.isbn)

    def _source_choisie(self, _i):
        src = self.source.currentData()
        if src and src != M.MANUELLE:
            self._tout_enregistrer()
            self.modele.choisir_source(self.isbn, src)
            self._afficher(); self._maj_ligne(self.isbn)

    def _annuler(self):
        self.modele.annuler_corrections(self.isbn, self.version)
        self._afficher(); self._maj_ligne(self.isbn)

    def _marquer(self, etat, suivant=True):
        if self.isbn is None:
            return
        self._tout_enregistrer()
        self.modele.chantier.valider(self.isbn, etat)
        isbn = self.isbn
        row = self.liste.currentRow()
        voulu = FILTRES[self.filtre.currentIndex()][1]
        v = self.modele.voyant(isbn)
        if voulu and v not in voulu:   # le livre sort du filtre : on le retire de la liste
            self.liste.blockSignals(True)
            self.liste.takeItem(row)
            self.liste.blockSignals(False)
            self.isbn = None
            if self.liste.count():
                self.liste.setCurrentRow(min(row, self.liste.count() - 1))
            else:
                self._afficher()
        else:
            self._maj_ligne(isbn)
            if suivant and row + 1 < self.liste.count():
                self.liste.setCurrentRow(row + 1)
            else:
                self._afficher()
        self.etats_changes.emit()


def _html(s):
    return (s or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
