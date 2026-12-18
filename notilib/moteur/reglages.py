"""Réglages du catalogage : tout ce qui change d'un CDI à l'autre.

Les valeurs par défaut reproduisent le manuel de cotation du CDI Juliette Adam,
qui a servi à cataloguer le premier lot de 1 234 livres. Chaque CDI peut les
modifier dans l'écran Réglages ; ils sont enregistrés dans un fichier JSON.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import asdict, dataclass, field, fields

# Catégories reconnues par le moteur. La clé est interne et ne change jamais ;
# le libellé et le préfixe de cote sont réglables.
CATEGORIES = ('R', 'VO', 'C', 'P', 'T', 'BD', 'M', 'A', 'DOC', 'O')

LIBELLES = {
    'R': 'Roman', 'VO': 'Roman en version originale', 'C': 'Conte', 'P': 'Poésie',
    'T': 'Théâtre', 'BD': 'Bande dessinée', 'M': 'Manga', 'A': 'Album',
    'DOC': 'Documentaire', 'O': 'Orientation',
}

# Catégories personnalisées proposées par défaut. Chacune est une variante d'une catégorie
# du moteur (sa « famille ») : elle en garde le traitement (nature, fiction ou documentaire,
# VO…) mais a son propre libellé et ses propres règles de cote. Un livre de la famille y est
# rangé quand l'un des mots repères figure dans les mentions de genre de sa notice
# (UNIMARC 608 et 606, et nom de la collection : « Folio. Policier »).
CATEGORIES_PERSO = [
    {'cle': 'R-FAN', 'libelle': 'Roman fantastique', 'famille': 'R', 'mots': ['fantastique', 'fantasy']},
    {'cle': 'R-POL', 'libelle': 'Roman policier', 'famille': 'R', 'mots': ['policier', 'thriller', 'roman noir']},
    {'cle': 'R-SF', 'libelle': 'Roman de science-fiction', 'famille': 'R',
     'mots': ['science-fiction', 'anticipation', 'dystopie']},
    {'cle': 'R-BIO', 'libelle': 'Autobiographie, biographie', 'famille': 'R',
     'mots': ['biographie', 'autobiographie', 'récits personnels', 'mémoires']},
]

# Séparateur entre le numéro de tome et le titre du tome (« T. 01. Titre » ou « T. 01, Titre »).
SEPARATEURS_TOME = ('. ', ', ')

def sans_accents(s):
    d = unicodedata.normalize('NFKD', s or '')
    return ''.join(c for c in d if not unicodedata.combining(c)).lower()


def mots_de(s):
    return re.findall(r'[a-z0-9]+', sans_accents(s))


def contient(texte, mots):
    """Les `mots` se suivent dans `texte` (listes de mots), chacun pouvant être un début de mot :
    « roman historique » trouve « Romans historiques », « policier » trouve « Policiers »."""
    k = len(mots)
    return any(all(texte[i + j].startswith(mots[j]) for j in range(k)) for i in range(len(texte) - k + 1))


# D'où viennent les trois lettres de la cote : nom de l'auteur, ou titre
# (titre de la série quand il y en a une, pour les BD et les mangas).
AUTEUR, TITRE, SERIE = 'auteur', 'titre', 'serie'


@dataclass
class Reglages:
    # Préfixe de cote par catégorie. Pour les documentaires, le préfixe est l'indice Dewey :
    # la valeur ci-dessous n'est utilisée que si elle n'est pas vide (pour forcer un préfixe fixe).
    prefixes: dict = field(default_factory=lambda: {
        'R': 'R', 'VO': 'VO', 'C': 'C', 'P': 'P', 'T': 'T', 'BD': 'BD', 'M': 'M',
        'A': 'A', 'DOC': '', 'O': 'O'})
    # Origine des lettres de cote par catégorie.
    lettres_depuis: dict = field(default_factory=lambda: {
        'R': AUTEUR, 'VO': AUTEUR, 'C': AUTEUR, 'P': AUTEUR, 'T': AUTEUR, 'DOC': AUTEUR,
        'BD': SERIE, 'M': SERIE, 'A': TITRE, 'O': TITRE})
    nb_lettres: int = 3
    decimales_dewey: int = 2
    # Une fiction dont la langue n'est pas le français est cotée en VO.
    cote_vo: bool = True
    # Indice Dewey qui fait passer un documentaire en « Orientation » (vide = jamais).
    dewey_orientation: str = '371.4'
    # Documentaire sans Dewey : signe placé devant la cote en attendant.
    marque_sans_dewey: str = '?'
    # Mot devant le numéro de tome dans le titre, par catégorie (T., Tome, Vol., Volume…).
    mots_tome: dict = field(default_factory=lambda: {c: ('Vol.' if c == 'M' else 'T.') for c in CATEGORIES})
    chiffres_tome: int = 2
    # Ce qui sépare le numéro de tome du titre du tome : « . » ou « , ».
    separateur_tome: str = '. '
    # Numéro de tome ajouté à la fin de la cote (« BD DRO 1 »), par catégorie.
    tome_dans_cote: dict = field(default_factory=dict)
    # Catégories créées par le CDI (voir CATEGORIES_PERSO).
    categories_perso: list = field(default_factory=lambda: [dict(c, mots=list(c['mots'])) for c in CATEGORIES_PERSO])
    # La notice Notilib complète les champs vides avec les autres sources (Sudoc, Open Library,
    # Google Books) et remplit Publics et Genres d'après la notice. Désactivé, elle reproduit
    # exactement le premier catalogage (sert aux tests de non-régression).
    enrichir: bool = True
    # Clé Google Books facultative (sans clé, le nombre de recherches par jour est limité).
    cle_google_books: str = ''
    # Ordre de préférence des sources pour la notice principale.
    ordre_sources: list = field(default_factory=lambda: ['BnF', 'Sudoc', 'Open Library', 'Google Books'])

    # ------------------------------------------------------------------ catégories
    def perso(self, cat):
        return next((c for c in self.categories_perso if c.get('cle') == cat), None)

    def famille(self, cat):
        """Catégorie du moteur dont relève `cat` (elle-même pour une catégorie du moteur).
        Une catégorie personnalisée supprimée depuis retombe sur « Roman »."""
        if cat in CATEGORIES:
            return cat
        p = self.perso(cat)
        return p['famille'] if p and p.get('famille') in CATEGORIES else 'R'

    def categories(self):
        """[(clé, libellé)] : chaque catégorie du moteur suivie de ses variantes personnalisées."""
        out = []
        for c in CATEGORIES:
            out.append((c, LIBELLES[c]))
            out += [(p['cle'], p.get('libelle') or p['cle']) for p in self.categories_perso
                    if p.get('famille') == c]
        return out

    def libelle(self, cat):
        if cat in LIBELLES:
            return LIBELLES[cat]
        p = self.perso(cat)
        return (p.get('libelle') or cat) if p else cat

    def categorie_precise(self, cat, genres):
        """Variante personnalisée de `cat` dont un mot repère figure dans `genres` (textes de la
        notice), sinon `cat`. La première variante de la liste qui convient l'emporte."""
        textes = [mots_de(g) for g in genres if g]
        if not textes:
            return cat
        for p in self.categories_perso:
            if p.get('famille') != cat:
                continue
            for m in p.get('mots') or []:
                m = mots_de(m)
                if m and any(contient(t, m) for t in textes):
                    return p['cle']
        return cat

    def nouvelle_cle(self, famille):
        n = 1
        cles = {p.get('cle') for p in self.categories_perso}
        while '%s-%d' % (famille, n) in cles:
            n += 1
        return '%s-%d' % (famille, n)

    # ------------------------------------------------------------------ règles par catégorie
    # Une catégorie personnalisée qui n'a pas sa propre valeur prend celle de sa famille.
    def _valeur(self, d, cat, defaut):
        if cat in d and d[cat] is not None:
            return d[cat]
        f = self.famille(cat)
        return d[f] if f in d and d[f] is not None else defaut

    def mot_tome(self, cat):
        """Mot devant le numéro de tome ; chaîne vide = numéro seul (« Seuls. 05 »)."""
        return self._valeur(self.mots_tome, cat, 'T.')

    def prefixe(self, cat):
        return self._valeur(self.prefixes, cat, cat)

    def origine_lettres(self, cat):
        return self._valeur(self.lettres_depuis, cat, AUTEUR)

    def tome_en_cote(self, cat):
        return bool(self._valeur(self.tome_dans_cote, cat, False))

    def sep_tome(self):
        return self.separateur_tome if self.separateur_tome in SEPARATEURS_TOME else '. '

    # ------------------------------------------------------------------ fichier
    def vers_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def depuis_dict(cls, d: dict) -> 'Reglages':
        r = cls()
        noms = {f.name for f in fields(cls)}
        d = dict(d or {})
        # anciens réglages (un mot pour tous, un pour les mangas)
        if 'mot_tome' in d or 'mot_tome_manga' in d:
            ancien = d.pop('mot_tome', 'T.')
            manga = d.pop('mot_tome_manga', 'Vol.')
            d.setdefault('mots_tome', {c: (manga if c == 'M' else ancien) for c in CATEGORIES})
        for k, v in d.items():
            if k not in noms:
                continue
            if isinstance(getattr(r, k), dict) and isinstance(v, dict):
                getattr(r, k).update(v)
            else:
                setattr(r, k, v)
        return r

    def enregistrer(self, chemin: str) -> None:
        with open(chemin, 'w', encoding='utf-8') as fh:
            json.dump(self.vers_dict(), fh, ensure_ascii=False, indent=2)

    @classmethod
    def charger(cls, chemin: str) -> 'Reglages':
        try:
            with open(chemin, encoding='utf-8') as fh:
                return cls.depuis_dict(json.load(fh))
        except FileNotFoundError:
            return cls()


PAR_DEFAUT = Reglages()
