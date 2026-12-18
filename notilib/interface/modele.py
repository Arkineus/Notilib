"""État d'un chantier ouvert dans l'interface (sans Qt, donc testable seul).

Garde en mémoire les versions de chaque livre (Notilib, BnF, Sudoc, Open Library,
Google Books) et les indices de séries du lot, pour que l'affichage d'une notice soit
immédiat, et traduit les champs de la notice en texte modifiable (et inversement).

Chaque version se corrige séparément ; la « notice de départ » choisie pour un livre
est celle qui sera exportée.
"""
from __future__ import annotations

import re

from ..moteur import assemblage as A
from ..moteur.reglages import LIBELLES

NOTILIB = A.NOTILIB
MANUELLE = 'Saisie manuelle'

# Voyants de la liste des livres
VERT, ORANGE, ROUGE, VALIDE, A_REVOIR = 'vert', 'orange', 'rouge', 'validee', 'a_revoir'

# Champs de la notice : (clé, libellé BCDI, type)
# types : ligne, texte (plusieurs lignes), liste (valeurs séparées par « / »), auteurs,
# fonctions (rôles des auteurs, une ligne par auteur), categorie, ouinon, choix
CHAMPS = [
    # Description bibliographique
    ('type_notice', 'Type Notice', 'choix'),
    ('support', 'Support', 'choix'),
    ('typedoc', 'Type Document', 'choix'),
    ('langs', 'Langue(s)', 'liste'),
    ('title', 'Titre', 'texte'),
    ('significatif', 'Significatif', 'ouinon'),
    ('auts', 'Auteurs', 'auteurs'),
    ('year', 'Date parution', 'ligne'),
    ('edition', 'Mention d\'édition', 'ligne'),
    ('standard', 'Standard', 'ligne'),
    ('code_barre', 'Code barre', 'ligne'),
    ('isbn', 'Isbn', 'lecture'),
    ('no_normalise', 'N° Normalisé', 'ligne'),
    ('cout', 'Coût', 'ligne'),
    ('pubs', 'Editeurs', 'liste'),
    ('coll', 'Collection', 'ligne'),
    ('collno', 'N° Collection', 'ligne'),
    ('issn', 'Issn', 'ligne'),
    ('collation', 'Collation', 'ligne'),
    ('notes', 'Notes', 'texte'),
    ('temporaire', 'Temporaire', 'ouinon'),
    ('catalogue', 'Catalogue', 'ouinon'),
    # Analyse documentaire
    ('cat', 'Catégorie', 'categorie'),
    ('cote', 'Proposition de cote', 'ligne'),
    ('dewey', 'Indice Dewey', 'ligne'),
    ('types_nature', 'Types nature', 'liste'),
    ('natures', 'Natures', 'liste'),
    ('resume', 'Résumé', 'texte'),
    ('descripteurs', 'Descripteurs', 'liste'),
    ('kw', 'Mots clés', 'liste'),
    ('disciplines', 'Disciplines', 'liste'),
    ('niveaux', 'Niveaux', 'liste'),
    ('publics', 'Publics', 'liste'),
    ('centres', 'Centres d\'intérêt', 'liste'),
    ('genres', 'Genres', 'liste'),
    ('divers', 'Divers', 'ligne'),
    ('date_per', 'Date péremption', 'ligne'),
]
TYPES = {k: t for k, _l, t in CHAMPS}
LIBELLE = {k: l for k, l, _t in CHAMPS}
# Valeurs des listes BCDI, relevées dans un export réel (voir docs/format_memonotices.md).
# « Document cartographique » n'y figure pas mais reste proposé pour les atlas et cartes.
CHOIX = {
    'type_notice': ['Notice générale'],
    'support': ['Livre', 'Brochure', 'Multisupport', 'Périodique', 'DVD-vidéo', 'Disque compact',
                'Cédérom', 'Jeu', 'Internet', 'Autre'],
    'typedoc': ['Texte imprimé', 'Document multisupport', 'Document cartographique',
                'Partition musicale', 'Enregistrement sonore', 'Document projeté, vidéo',
                'Ressource électronique', 'Ressource en ligne', 'Objet 3 dimensions', 'Autre'],
}


# ------------------------------------------------------------------ conversions texte <-> valeurs
def vers_texte(champ, valeur):
    typ = TYPES.get(champ, 'ligne')
    if valeur is None:
        return ''
    if typ == 'liste':
        return ' / '.join(valeur)
    if typ == 'auteurs':
        return '\n'.join('%s (%s)' % (a['name'], a.get('role') or 'Auteur') for a in valeur)
    return str(valeur)


def depuis_texte(champ, texte, ancienne=None):
    typ = TYPES.get(champ, 'ligne')
    texte = texte.strip()
    if typ == 'liste':
        return [v.strip() for v in texte.split('/') if v.strip()]
    if typ == 'auteurs':
        anciens = {a['name']: a for a in (ancienne or [])}
        out = []
        for ligne in texte.splitlines():
            ligne = ligne.strip()
            if not ligne:
                continue
            m = re.match(r'^(.*?)\s*\(([^()]*)\)$', ligne)
            nom, role = (m.group(1), m.group(2)) if m else (ligne, 'Auteur')
            a = dict(anciens.get(nom) or A.auteur(nom))
            a['role'] = role or 'Auteur'
            out.append(a)
        return out
    if champ == 'coll':
        return texte or None
    if champ == 'title':
        return ' '.join(texte.split())
    return texte


# ------------------------------------------------------------------ modèle
class Modele:
    def __init__(self, chantier, reglages):
        self.chantier = chantier
        self.reglages = reglages
        self.rafraichir()

    def rafraichir(self):
        """À appeler après une recherche ou un changement de réglages : relit les réponses
        et recalcule les indices de séries sur tout le lot."""
        self.reponses = self.chantier.reponses()
        self.isbns = self.chantier.isbns()
        self.recs = {i: A.enregistrements(i, self.reponses.get(i, {})) for i in self.isbns}
        self.hints, self.series_cat = A.indices_series(self.isbns, self.recs)
        self._versions = {}
        self._cache = {}

    def oublier(self, isbn):
        for k in [k for k in self._cache if k[0] == isbn]:
            del self._cache[k]

    def ajouter_reponses(self, isbn):
        """Un livre vient d'être cherché : met à jour ses versions sans tout recalculer."""
        self.reponses.update(self.chantier.reponses(isbn))
        if isbn not in self.isbns:
            self.isbns = self.chantier.isbns()
        self.recs[isbn] = A.enregistrements(isbn, self.reponses.get(isbn, {}))
        self._versions.pop(isbn, None)
        self.oublier(isbn)

    # -------------------------------------------------------------- versions
    def versions(self, isbn):
        """{nom: notice brute} : Notilib d'abord, puis les catalogues qui ont répondu."""
        if isbn not in self._versions:
            self._versions[isbn] = A.versions_du_livre(isbn, self.reponses.get(isbn, {}), self.hints,
                                                       self.series_cat, self.reglages)
        return self._versions[isbn]

    def sources_disponibles(self, isbn):
        return list(self.versions(isbn))

    def version_choisie(self, isbn):
        """Notice de départ du livre : celle qui sera exportée."""
        vs = self.versions(isbn)
        p = self.chantier.principale(isbn)
        if p in vs:
            return p
        if NOTILIB in vs:
            return NOTILIB
        return next(iter(vs), MANUELLE)

    @staticmethod
    def _cle(version):
        # une notice saisie à la main garde ses corrections sous « Notilib »
        return NOTILIB if version in (None, MANUELLE) else version

    def notice_de_base(self, isbn, version=None):
        """Version calculée, sans les corrections (sert à savoir si un champ a été modifié)."""
        version = version or self.version_choisie(isbn)
        n = self.versions(isbn).get(version)
        return dict(n) if n is not None else A.notice_vide(isbn)

    def notice(self, isbn, version=None):
        version = version or self.version_choisie(isbn)
        k = (isbn, version)
        if k not in self._cache:
            base = self.notice_de_base(isbn, version)
            corr = self.chantier.corrections(isbn, self._cle(version))
            n = A.appliquer_corrections(base, corr, self.reglages) if corr else base
            n.setdefault('corrige', [])
            self._cache[k] = n
        return self._cache[k]

    def corrections(self, isbn, version=None):
        return self.chantier.corrections(isbn, self._cle(version or self.version_choisie(isbn)))

    def corriger(self, isbn, champ, valeur, version=None):
        """Enregistre la valeur saisie ; si elle revient à la valeur d'origine, la correction est effacée."""
        version = version or self.version_choisie(isbn)
        cle = self._cle(version)
        base = self.notice_de_base(isbn, version)
        if champ == 'cote':
            autres = {k: v for k, v in self.chantier.corrections(isbn, cle).items() if k != 'cote'}
            sans = A.appliquer_corrections(base, autres, self.reglages) if autres else base
            if sans.get('cote') == valeur:
                valeur = None
        elif vers_texte(champ, base.get(champ)) == vers_texte(champ, valeur):
            valeur = None
        self.chantier.corriger(isbn, champ, valeur, cle)
        self.oublier(isbn)

    def annuler_corrections(self, isbn, version=None):
        self.chantier.effacer_corrections(isbn, self._cle(version or self.version_choisie(isbn)))
        self.oublier(isbn)

    def choisir_source(self, isbn, source):
        self.chantier.choisir_principale(isbn, source)
        self.oublier(isbn)

    def trouve(self, isbn):
        return bool(self.versions(isbn)) or bool(self.chantier.corrections(isbn, NOTILIB).get('title'))

    def voyant(self, isbn):
        etat = self.chantier.etat(isbn)
        if etat == 'validee':
            return VALIDE
        if etat == 'a_revoir':
            return A_REVOIR
        if not self.trouve(isbn):
            return ROUGE
        n = self.notice(isbn)
        if not n['cote'] or n['cote'].startswith(self.reglages.marque_sans_dewey or '\0') or not n['title']:
            return ROUGE
        return ORANGE if n['flags'] else VERT

    def libelle_categorie(self, cat):
        return LIBELLES.get(cat, cat)

    def assembler(self, seulement_validees=False):
        isbns = self.chantier.isbns(validation='validee') if seulement_validees else self.chantier.isbns()
        return A.assembler_lot(isbns, self.reponses, self.reglages, self.chantier.choix())
