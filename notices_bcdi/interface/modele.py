"""État d'un chantier ouvert dans l'interface (sans Qt, donc testable seul).

Garde en mémoire les versions de chaque livre et les indices de séries du lot, pour
que l'affichage d'une notice soit immédiat, et traduit les champs de la notice en
texte modifiable (et inversement).
"""
from __future__ import annotations

import re

from ..moteur import assemblage as A
from ..moteur.reglages import LIBELLES

# Voyants de la liste des livres
VERT, ORANGE, ROUGE, VALIDE, A_REVOIR = 'vert', 'orange', 'rouge', 'validee', 'a_revoir'

# Champs affichés dans le formulaire : (clé, libellé, type)
# type : ligne, texte (plusieurs lignes), liste (valeurs séparées par « / »), auteurs, categorie
CHAMPS = [
    ('cat', 'Catégorie', 'categorie'),
    ('cote', 'Cote', 'ligne'),
    ('title', 'Titre', 'ligne'),
    ('auts', 'Auteurs', 'auteurs'),
    ('pubs', 'Éditeurs', 'liste'),
    ('coll', 'Collection ou série', 'ligne'),
    ('collno', 'Numéro dans la collection', 'ligne'),
    ('edition', 'Édition', 'ligne'),
    ('year', 'Année', 'ligne'),
    ('collation', 'Collation', 'ligne'),
    ('langs', 'Langues', 'liste'),
    ('dewey', 'Indice Dewey', 'ligne'),
    ('kw', 'Mots clés (RAMEAU)', 'liste'),
    ('descripteurs', 'Descripteurs Motbis', 'liste'),
    ('resume', 'Résumé', 'texte'),
    ('notes', 'Notes', 'texte'),
]


# ------------------------------------------------------------------ conversions texte <-> valeurs
def vers_texte(champ, valeur):
    typ = dict((k, t) for k, _, t in CHAMPS).get(champ, 'ligne')
    if valeur is None:
        return ''
    if typ == 'liste':
        return ' / '.join(valeur)
    if typ == 'auteurs':
        return '\n'.join('%s (%s)' % (a['name'], a['role']) for a in valeur)
    return str(valeur)


def depuis_texte(champ, texte, ancienne=None):
    typ = dict((k, t) for k, _, t in CHAMPS).get(champ, 'ligne')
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
    return texte


# ------------------------------------------------------------------ modèle
class Modele:
    def __init__(self, chantier, reglages):
        self.chantier = chantier
        self.reglages = reglages
        self.rafraichir()

    def rafraichir(self):
        """À appeler après une recherche : relit les réponses et recalcule les indices de séries."""
        self.reponses = self.chantier.reponses()
        self.isbns = self.chantier.isbns()
        self.versions = {i: {s: A.choisir_enregistrement(i, r) for s, r in self.reponses.get(i, {}).items()}
                         for i in self.isbns}
        self.hints, self.series_cat = A.indices_series(self.isbns, self.versions)
        self._cache = {}

    def oublier(self, isbn):
        self._cache.pop(isbn, None)

    def ajouter_reponses(self, isbn):
        """Un livre vient d'être cherché : met à jour ses versions sans tout recalculer."""
        self.reponses.update(self.chantier.reponses(isbn))
        if isbn not in self.isbns:
            self.isbns = self.chantier.isbns()
        self.versions[isbn] = {s: A.choisir_enregistrement(isbn, r) for s, r in self.reponses.get(isbn, {}).items()}
        self.oublier(isbn)

    # -------------------------------------------------------------- notices
    def sources_disponibles(self, isbn):
        return [s for s, r in self.versions.get(isbn, {}).items() if r is not None]

    def notice_de_base(self, isbn):
        """Notice calculée, sans les corrections (sert à savoir si un champ a été modifié)."""
        princ = self.chantier.principale(isbn)
        n = A.notice_finale(isbn, self.versions.get(isbn, {}), self.hints, self.series_cat,
                            self.reglages, princ)
        if n is None:
            n = A.notice_vide(isbn)
        elif n['src'] == 'BnF':
            n['via'] = (self.reponses.get(isbn, {}).get('BnF') or {}).get('via', '')
        return n

    def notice(self, isbn):
        if isbn not in self._cache:
            base = self.notice_de_base(isbn)
            corr = self.chantier.corrections(isbn)
            self._cache[isbn] = A.appliquer_corrections(base, corr, self.reglages) if corr else base
        return self._cache[isbn]

    def corriger(self, isbn, champ, valeur):
        """Enregistre la valeur saisie ; si elle revient à la valeur calculée, la correction est effacée."""
        base = self.notice_de_base(isbn)
        if champ != 'cote' and base.get(champ) == valeur:
            valeur = None
        if champ == 'cote':
            sans = A.appliquer_corrections(base, {k: v for k, v in self.chantier.corrections(isbn).items()
                                                  if k != 'cote'}, self.reglages)
            if sans.get('cote') == valeur:
                valeur = None
        self.chantier.corriger(isbn, champ, valeur)
        self.oublier(isbn)

    def annuler_corrections(self, isbn):
        for champ in list(self.chantier.corrections(isbn)):
            self.chantier.corriger(isbn, champ, None)
        self.oublier(isbn)

    def choisir_source(self, isbn, source):
        self.chantier.choisir_principale(isbn, source)
        self.oublier(isbn)

    def trouve(self, isbn):
        return bool(self.sources_disponibles(isbn)) or bool(self.chantier.corrections(isbn).get('title'))

    def voyant(self, isbn):
        etat = self.chantier.etat(isbn)
        if etat == 'validee':
            return VALIDE
        if etat == 'a_revoir':
            return A_REVOIR
        if not self.trouve(isbn):
            return ROUGE
        n = self.notice(isbn)
        if n['cote'].startswith(self.reglages.marque_sans_dewey or '\0') or not n['title']:
            return ROUGE
        return ORANGE if n['flags'] else VERT

    def libelle_categorie(self, cat):
        return LIBELLES.get(cat, cat)

    def assembler(self, seulement_validees=False):
        isbns = self.chantier.isbns(validation='validee') if seulement_validees else self.chantier.isbns()
        return A.assembler_lot(isbns, self.reponses, self.reglages, self.chantier.choix())
