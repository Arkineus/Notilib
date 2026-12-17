"""Écran 2 : validation des notices, livre par livre.

À gauche la liste des livres avec un voyant ; à droite la notice du livre choisi,
dont chaque champ se corrige directement. Les corrections sont enregistrées dans le
chantier dès qu'on quitte le champ ; un champ corrigé apparaît en gras.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QComboBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QScrollArea,
                               QSplitter, QVBoxLayout, QWidget)

from ..moteur.reglages import CATEGORIES, LIBELLES
from . import modele as M
from .commun import LEGENDE, carte, pastille, principal, titre_ecran

FILTRES = [('Tous les livres', None), ('À traiter (orange et rouge)', {M.ORANGE, M.ROUGE}),
           ('Points à vérifier (orange)', {M.ORANGE}), ('Incomplets ou introuvables (rouge)', {M.ROUGE}),
           ('Sans remarque (vert)', {M.VERT}), ('À revoir plus tard', {M.A_REVOIR}), ('Validés', {M.VALIDE})]


class _Texte(QPlainTextEdit):
    """Zone de texte sur plusieurs lignes qui signale la sortie du champ."""
    quitte = Signal()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.quitte.emit()


class EcranValidation(QWidget):
    etats_changes = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('ecran')
        self.modele = None
        self.isbn = None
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
        self.liste.currentItemChanged.connect(self._choisi)
        gauche = QWidget()
        lg = QVBoxLayout(gauche); lg.setContentsMargins(0, 0, 0, 0)
        lg.addWidget(self.filtre); lg.addWidget(self.cherche); lg.addWidget(self.liste, 1)

        # --- notice
        self.entete = QLabel()
        self.entete.setWordWrap(True)
        self.entete.setTextFormat(Qt.RichText)
        self.entete.setOpenExternalLinks(True)
        self.entete.setObjectName('enteteNotice')
        self.source = QComboBox()
        self.source.activated.connect(self._source_choisie)
        self.remarques = QLabel()
        self.remarques.setWordWrap(True)
        self.remarques.setObjectName('remarques')
        self.editeurs = {}
        self.libelles = {}
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        form.setVerticalSpacing(8)
        form.setHorizontalSpacing(14)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        for cle, lib, typ in M.CHAMPS:
            if typ == 'categorie':
                w = QComboBox()
                for c in CATEGORIES:
                    w.addItem(LIBELLES[c], c)
                w.activated.connect(lambda _i, k=cle: self._enregistrer(k))
            elif typ in ('texte', 'auteurs'):
                w = _Texte()
                w.setTabChangesFocus(True)
                w.setFixedHeight(110 if cle == 'resume' else 64)
                w.quitte.connect(lambda k=cle: self._enregistrer(k))
            else:
                w = QLineEdit()
                w.editingFinished.connect(lambda k=cle: self._enregistrer(k))
            if cle == 'cote':
                b = QPushButton('Recalculer')
                b.setToolTip('Efface la cote saisie à la main et la recalcule selon le manuel de cotation')
                b.clicked.connect(self._recalculer_cote)
                h = QHBoxLayout(); h.setContentsMargins(0, 0, 0, 0); h.addWidget(w, 1); h.addWidget(b)
                conteneur = QWidget(); conteneur.setLayout(h)
                champ = conteneur
            else:
                champ = w
            if cle == 'auts':
                w.setToolTip('Un auteur par ligne : « Nom, Prénom (Fonction) »')
            if cle in ('pubs', 'langs', 'kw', 'descripteurs'):
                w.setToolTip('Plusieurs valeurs séparées par « / »')
            l = QLabel(lib)
            self.libelles[cle] = l
            self.editeurs[cle] = w
            form.addRow(l, champ)

        self.b_valider = QPushButton('Valider et passer au suivant')
        self.b_valider.setToolTip('Ctrl+Entrée')
        principal(self.b_valider)
        self.b_valider.clicked.connect(lambda: self._marquer('validee'))
        self.b_revoir = QPushButton('À revoir plus tard')
        self.b_revoir.clicked.connect(lambda: self._marquer('a_revoir'))
        self.b_annuler = QPushButton('Annuler mes corrections')
        self.b_annuler.clicked.connect(self._annuler)
        self.b_rouvrir = QPushButton('Remettre à valider')
        self.b_rouvrir.clicked.connect(lambda: self._marquer('a_valider', suivant=False))
        QShortcut(QKeySequence('Ctrl+Return'), self, activated=self.b_valider.click)
        QShortcut(QKeySequence('Ctrl+Enter'), self, activated=self.b_valider.click)

        interieur = QWidget()
        li = QVBoxLayout(interieur)
        li.setContentsMargins(0, 0, 6, 0)
        li.setSpacing(10)
        h = QHBoxLayout(); h.addWidget(QLabel('Notice de départ :')); h.addWidget(self.source); h.addStretch()
        li.addWidget(carte(self.entete, h))
        li.addWidget(self.remarques)
        li.addWidget(carte(form))
        li.addStretch()
        defil = QScrollArea(); defil.setWidgetResizable(True); defil.setWidget(interieur)
        defil.setFrameShape(QFrame.NoFrame)
        boutons = QHBoxLayout()
        boutons.addWidget(self.b_annuler); boutons.addWidget(self.b_rouvrir); boutons.addStretch()
        boutons.addWidget(self.b_revoir); boutons.addWidget(self.b_valider)
        self.droite = QWidget()
        ld = QVBoxLayout(self.droite); ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(defil, 1); ld.addLayout(boutons)
        self.vide = QLabel('Ajoutez des ISBN et lancez la recherche : les livres apparaîtront ici.')
        self.vide.setAlignment(Qt.AlignCenter)

        sp = QSplitter()
        sp.addWidget(gauche); sp.addWidget(self.droite)
        sp.setStretchFactor(1, 2)
        sp.setSizes([400, 700])
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(12)
        lay.addWidget(titre_ecran('Validation des notices'))
        lay.addWidget(sp, 1)
        lay.addWidget(self.vide)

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

    def _choisi(self, item, _avant=None):
        self._tout_enregistrer()
        self.isbn = item.data(Qt.UserRole) if item else None
        self._afficher()

    # -------------------------------------------------------------- notice
    def _afficher(self):
        self._chargement = True
        isbn = self.isbn
        for w in self.editeurs.values():
            w.setEnabled(isbn is not None)
        if isbn is None:
            self.entete.setText('')
            self.remarques.hide()
            self._chargement = False
            return
        n = self.modele.notice(isbn)
        corr = self.modele.chantier.corrections(isbn)
        liens = ['<a href="https://catalogue.bnf.fr/ark:/12148/%s">notice BnF</a>' % n['ark']] if n.get('ark') else []
        liens += ['<a href="%s">notice Sudoc</a>' % l for l in n.get('liens', [])]
        via = ' (trouvée par son ISBN-10 %s)' % n['via'] if n.get('via') else ''
        self.entete.setText('<div style="font-size:14pt; font-weight:700">%s</div>'
                            '<div style="color:#5f6b7a">ISBN %s · source : %s%s · %s</div>' % (
            _html(n['title'] or 'Livre introuvable : saisissez la notice à la main'), isbn,
            n.get('src', ''), via, ' · '.join(liens)))
        sources = self.modele.sources_disponibles(isbn)
        self.source.clear()
        for s in sources:
            self.source.addItem(s, s)
        if not sources:
            self.source.addItem('Saisie manuelle', None)
        self.source.setCurrentIndex(max(0, self.source.findData(n.get('src'))))
        self.source.setEnabled(len(sources) > 1)
        if n['flags']:
            self.remarques.setText('<b>Points à vérifier</b><br>' + '<br>'.join('• ' + _html(f) for f in n['flags']))
            self.remarques.show()
        else:
            self.remarques.hide()
        for cle, _lib, typ in M.CHAMPS:
            w = self.editeurs[cle]
            val = n.get(cle)
            if typ == 'categorie':
                w.setCurrentIndex(max(0, w.findData(val)))
            elif isinstance(w, QPlainTextEdit):
                w.setPlainText(M.vers_texte(cle, val))
            else:
                w.setText(M.vers_texte(cle, val))
                w.setCursorPosition(0)
            f = self.libelles[cle].font(); f.setBold(cle in corr); self.libelles[cle].setFont(f)
            self.libelles[cle].setToolTip('Corrigé à la main' if cle in corr else '')
        self._affiche = {cle: self._texte_editeur(cle) for cle, _l, _t in M.CHAMPS}
        etat = self.modele.chantier.etat(isbn)
        self.b_rouvrir.setVisible(etat in ('validee', 'a_revoir'))
        self.b_annuler.setEnabled(bool(corr))
        self._chargement = False

    def _valeur(self, cle):
        w = self.editeurs[cle]
        if isinstance(w, QComboBox):
            return w.currentData()
        texte = w.toPlainText() if isinstance(w, QPlainTextEdit) else w.text()
        return M.depuis_texte(cle, texte, self.modele.notice(self.isbn).get(cle))

    def _enregistrer(self, cle):
        """Un champ vient d'être quitté : enregistre tout le formulaire (pour ne rien perdre
        de ce qui a été tapé ailleurs) puis réaffiche la notice (cote recalculée…)."""
        if self._chargement or self.isbn is None:
            return
        if self._tout_enregistrer():
            self._afficher()

    def _texte_editeur(self, cle):
        w = self.editeurs[cle]
        if isinstance(w, QComboBox):
            return w.currentData()
        return w.toPlainText() if isinstance(w, QPlainTextEdit) else w.text()

    def _enregistrer_champ(self, cle):
        """N'enregistre que ce que la documentaliste a réellement modifié depuis l'affichage :
        une cote recalculée par un autre champ ne doit pas devenir une « cote saisie »."""
        if self._texte_editeur(cle) == self._affiche.get(cle):
            return False
        n = self.modele.notice(self.isbn)
        val = self._valeur(cle)
        self._affiche[cle] = self._texte_editeur(cle)
        if M.vers_texte(cle, val) == M.vers_texte(cle, n.get(cle)):
            return False
        self.modele.corriger(self.isbn, cle, val)
        return True

    def _tout_enregistrer(self):
        if self.isbn is None or self._chargement:
            return False
        change = False
        for cle, _l, _t in M.CHAMPS:
            change |= self._enregistrer_champ(cle)
        if change:
            self._maj_ligne(self.isbn)
        return change

    def _recalculer_cote(self):
        self.modele.chantier.corriger(self.isbn, 'cote', None)
        self.modele.oublier(self.isbn)
        self._afficher(); self._maj_ligne(self.isbn)

    def _source_choisie(self, _i):
        src = self.source.currentData()
        if src:
            self.modele.choisir_source(self.isbn, src)
            self._afficher(); self._maj_ligne(self.isbn)

    def _annuler(self):
        self.modele.annuler_corrections(self.isbn)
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
