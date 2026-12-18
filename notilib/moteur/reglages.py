"""Réglages du catalogage : tout ce qui change d'un CDI à l'autre.

Les valeurs par défaut reproduisent le manuel de cotation du CDI Juliette Adam,
qui a servi à cataloguer le premier lot de 1 234 livres. Chaque CDI peut les
modifier dans l'écran Réglages ; ils sont enregistrés dans un fichier JSON.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields

# Catégories reconnues par le moteur. La clé est interne et ne change jamais ;
# le libellé et le préfixe de cote sont réglables.
CATEGORIES = ('R', 'VO', 'C', 'P', 'T', 'BD', 'M', 'A', 'DOC', 'O')

LIBELLES = {
    'R': 'Roman', 'VO': 'Roman en version originale', 'C': 'Conte', 'P': 'Poésie',
    'T': 'Théâtre', 'BD': 'Bande dessinée', 'M': 'Manga', 'A': 'Album',
    'DOC': 'Documentaire', 'O': 'Orientation',
}

# Titrage des séries : titre composé par Notilib, ou titre tel que donné par la BnF ou le Sudoc.
COMPOSE, SOURCE = 'compose', 'source'
# Ponctuations proposées entre le titre de la série et le tome, et entre le numéro et le titre du tome.
PONCTUATIONS = ('. ', ', ', ' : ')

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
    # Titrage des séries. COMPOSE : « Titre de la série » + ponctuation + « Mot du tome » (mots_tome,
    # vide = aucun) + numéro (chiffres_tome) + ponctuation + « Titre du tome ».
    # SOURCE : titre propre de la notice BnF ou Sudoc, sans recomposition.
    titrage: str = COMPOSE
    titre_serie: bool = True          # commencer par le titre de la série
    ponct_serie: str = '. '           # après le titre de la série
    ponct_tome: str = '. '            # entre le numéro et le titre du tome
    # Numéro de tome ajouté à la fin de la cote (« BD DRO 1 »), par catégorie.
    tome_dans_cote: dict = field(default_factory=dict)
    # La notice Notilib complète les champs vides avec les autres sources (Sudoc, Open Library,
    # Google Books) et remplit Publics et Genres d'après la notice. Désactivé, elle reproduit
    # exactement le premier catalogage (sert aux tests de non-régression).
    enrichir: bool = True
    # Clé Google Books facultative (sans clé, le nombre de recherches par jour est limité).
    cle_google_books: str = ''
    # Ordre de préférence des sources pour la notice principale.
    ordre_sources: list = field(default_factory=lambda: ['BnF', 'Sudoc', 'Open Library', 'Google Books'])

    def mot_tome(self, cat):
        """Mot devant le numéro de tome ; chaîne vide = numéro seul (« Seuls. 05 »)."""
        m = self.mots_tome.get(cat)
        return 'T.' if m is None else m

    def ponctuation(self, nom):
        v = getattr(self, nom)
        return v if v in PONCTUATIONS else '. '

    def tome_en_cote(self, cat):
        return bool(self.tome_dans_cote.get(cat))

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
