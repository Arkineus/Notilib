# Le format MémoNotices tel que BCDI l'écrit

Ce document décrit la structure réelle des fichiers MémoNotices, relevée dans un export
complet d'une base BCDI de collège (18/12/2026). C'est la référence de Notilib : la DTD
officielle `mmnbcdi2009` s'est montrée plus stricte que BCDI, qui produit et accepte des
fichiers qu'elle refuse (plusieurs blocs `AUTEURS` par exemple).

La structure relevée est traduite dans [`notilib/donnees/mmnbcdi_reel.dtd`](../notilib/donnees/mmnbcdi_reel.dtd).
L'export complet est valide contre cette DTD **sans aucune erreur**. Il en comptait
40 827 contre la DTD officielle. Notilib valide chaque fichier qu'il écrit contre cette DTD.

Pour analyser un autre export (une autre version de BCDI, par exemple) :

    python outils/analyser_export.py export_bcdi.xml rapport.txt

## L'export étudié

| | |
|---|---|
| Notices | 11 691 (11 664 notices générales, 27 notices de partie) |
| Exemplaires | 12 584 blocs `EXEMPLAIRES` (jusqu'à 61 pour une notice) |
| Supports | Livre 6 593, Périodique 4 705, DVD-vidéo 253, Internet 39, Jeu 37, Brochure 26, Film 16, Vidéocassette 15, Image animée 14, Disque compact 9, Multisupport 5, Autre 5, Cédérom 1 |
| Types de document | Texte imprimé 11 227, Document projeté, vidéo 283, Enregistrement sonore 61, Ressource en ligne 39, Document multisupport 32, Ressource électronique 30, Objet 3 dimensions 16, Partition musicale 1, Autre 1 |

## Le fichier

- Encodage **windows-1252**, déclaré ainsi : `<?xml version="1.0" encoding="windows-1252" ?>`.
  Cet encodage contient `’`, `œ`, `Œ`, `…`, `€`, que l'ISO-8859-1 n'a pas ; l'export en
  utilise plusieurs centaines.
- Pas de DOCTYPE. Une balise par ligne, sans indentation, fins de ligne Windows (CRLF).
- Dans le texte, BCDI échappe l'apostrophe et le guillemet (`&apos;`, `&quot;`). C'est
  équivalent en XML aux caractères bruts ; BCDI a importé sans difficulté des fichiers qui ne
  les échappaient pas.
- Aucune valeur ne contient de saut de ligne, même les résumés.

## Arborescence

```
MEMO_NOTICES
└── NOTICES                     un par notice (11 691 blocs NOTICES)
    ├── NOTICE_GENERALE         notice ordinaire
    │   ├── EDITEURS            un bloc par éditeur (jusqu'à 3)
    │   ├── COLLECTIONS         un seul bloc
    │   │   ├── AUTEURS         responsable de la collection (rare)
    │   │   ├── EDITEURS        éditeur de la collection
    │   │   └── RESSOURCES
    │   ├── AUTEURS             un bloc par auteur (jusqu'à 6)
    │   ├── RESSOURCES          après RESSOURCE_1_N ou RESSOURCE_2_N
    │   └── EXEMPLAIRES         un bloc par exemplaire
    └── NOTICE_PARTIE           partie d'un document (chapitre, article...)
        ├── NOTICE_GENERALE     la notice complète du document hôte, exemplaires compris
        └── AUTEURS             auteurs de la partie
```

Chaque `NOTICES` contient **exactement une** notice. Notilib fait de même.

## Ordre des éléments de NOTICE_GENERALE

L'ordre est fixe. Il suit celui de la DTD officielle, sauf les points signalés. La colonne
« Présence » compte les 11 691 blocs NOTICE_GENERALE, dont 27 inclus dans une notice de partie.

| # | Élément | Présence | Remarques |
|---|---|---|---|
| 1 | TYPE_DOC_N | 11 690 | manque dans une seule notice |
| 2 | COTE_N | 6 903 | |
| 3 | EDITION_N | 265 | « Nouv. éd. », « 2e éd. » |
| 4 | ISBN_N | 6 638 | liste : `978-2-273-01191-4 /` |
| 5 | EDITEURS_N | 11 662 | liste : `Gallimard / Casterman /` |
| 6 | EDITEURS × n | 11 662 | **un bloc par éditeur**, dans l'ordre de EDITEURS_N |
| 7 | NO_NORMALISE_N | 597 | EAN, numéro de commerce |
| 8 | CODE_BARRE_N | 6 571 | 13 chiffres sans tiret |
| 9 | ISSN_N | 5 688 | `0395-2037` |
| 10 | COLLECTION_N | 9 642 | une seule valeur, **sans** « / » final |
| 11 | COLLECTIONS | 9 642 | un seul bloc |
| 12 | NO_COLLECTION_N | 6 633 | numéro dans la collection |
| 13 | COUT_N | 4 758 | virgule décimale : `12,00` |
| 14 | NB_EXE_N | 11 691 | toujours présent, égal au nombre de blocs EXEMPLAIRES |
| 15 | TYPE_NOTICE_N | 11 691 | `Notice générale` |
| 16 | SUPPORT_N | 11 691 | voir les valeurs plus haut |
| 17 | STANDARD_N | 54 | VHS, Web, Impression gros caractères... |
| 18 | LANGUE_N | 11 664 | `fre/`, `fre/eng/` : minuscules, **sans espace** avant « / » |
| 19 | TITRE_N | 11 691 | |
| 20 | SIGNIFICATIF_N | 11 690 | Oui / Non |
| 21 | CATALOGUE_N | 11 334 | Oui / Non |
| 22 | TITRE_NG_N | 11 691 | toujours présent |
| 23 | AUTEURS_N | 6 612 | liste : `Bottero, Pierre / Gaudin, Jean-Louis /` |
| 24 | AUTEURS × n | 6 612 | **un bloc par auteur**, dans l'ordre de AUTEURS_N, juste après lui |
| 25 | FONCTIONS_N | 6 303 | liste, en principe une fonction par auteur |
| 26 | COLLATION_N | 6 827 | `1 vol. (152 p.) : illustrations en couleur ; 19 x 16 cm` |
| 27 | NOTES_N | 2 102 | |
| 28 | IDENTITE_N | 11 691 | identifiant unique : `ELC2472457`, `MNGF_LEMONDE_24904`... |
| 29 | DATE_PARUTION_N | 11 690 | `2015`, `01/2015` ou `25/01/2015` |
| 30 | DATE_SAISIE_N | 11 691 | `jj/mm/aaaa` |
| 31 | DATE_MODIF_N | 11 691 | `jj/mm/aaaa` |
| 32 | LIEN_N | 464 | une seule URL |
| 33 | TEMPORAIRE_N | 8 783 | Oui / Non |
| 34 | RESUME_N | 6 546 | |
| 35 | DESCRIPTEURS_N | 3 695 | liste Motbis |
| 36 | MOTS_CLES_N | 423 | liste |
| 37 | INDICES_N | 0 | **jamais présent dans cet export** (voir plus bas) |
| 38 | CENTRE_DINTERET_N | 2 | liste |
| 39 | DISCIPLINES_N | 653 | liste |
| 40 | NATURES_N | 6 909 | liste : `Roman /`, `Documentaire /` |
| 41 | NIVEAUX_N | 732 | liste |
| 42 | PUBLICS_N | 2 857 | liste |
| 43 | GENRES_N | 2 146 | liste |
| 44 | RESSOURCE_1_N + RESSOURCES | 51 | libellé du lien, puis son bloc RESSOURCES |
| 45 | RESSOURCE_2_N + RESSOURCES | 14 | idem |
| 46 | DIVERS_N | 11 | **et non DIVNOT_N** (nom de la DTD officielle) ; liste |
| 47 | DATE_PEREMPTION_N | 71 | **et non DATE_PER_N** ; `2018` ou `30/09/2021` |
| 48 | TYPES_NATURE_N | 7 025 | liste : `Fiction /`, `Documentaire /` |
| 49 | VERSION_N | 1 | absent de la DTD officielle |
| 50 | EXEMPLAIRES × n | 11 075 | un bloc par exemplaire |

Aucun ordre contraire n'a été trouvé, à une exception près, voulue par la DTD
officielle elle-même : chaque `RESSOURCE_n_N` est suivi de son propre bloc `RESSOURCES`.

## Les blocs répétés

### AUTEURS

C'est la cause des refus à l'import. BCDI écrit **un bloc `AUTEURS` complet par auteur**,
avec un seul `AUTEUR_A` chacun, dans l'ordre de `AUTEURS_N`, placés à la suite juste après
`AUTEURS_N`. Sur les 6 638 notices qui ont des auteurs, la liste des blocs reproduit
exactement `AUTEURS_N` (à trois espaces insécables près).

| Auteurs par notice | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Notices | 4 421 | 1 734 | 397 | 25 | 5 | 56 |

Six auteurs au plus : c'est la limite de BCDI. Notilib s'y tient aussi.

Contenu d'un bloc, dans cet ordre : `AUTEUR_A` (toujours), `AUTRES_FORMES_A`, `IDENTITE_A_A`,
`DATE_DE_NAISSANCE_A` (542 fois, `1949`), `DATE_DE_DECES_A` (144 fois), `CARACTERISTIQUES_A`,
`TYPE_AUTEUR_A` (4 514 fois : Personne physique, Collectivité, Autre), `NOTES_A`.

```xml
<AUTEURS_N>Dupont, Marie / Bento /</AUTEURS_N>
<AUTEURS>
<AUTEUR_A>Dupont, Marie</AUTEUR_A>
<TYPE_AUTEUR_A>Personne physique</TYPE_AUTEUR_A>
</AUTEURS>
<AUTEURS>
<AUTEUR_A>Bento</AUTEUR_A>
<TYPE_AUTEUR_A>Personne physique</TYPE_AUTEUR_A>
</AUTEURS>
<FONCTIONS_N>Scénariste / Illustrateur /</FONCTIONS_N>
```

`FONCTIONS_N` donne en principe une fonction par auteur, dans le même ordre (6 252 notices
sur 6 630). Il manque parfois (310 notices), et quelques saisies anciennes donnent deux
fonctions pour un seul auteur. Un même nom peut revenir deux fois dans `AUTEURS_N` quand une
personne a deux fonctions (14 notices) : Notilib fait ainsi.

### EDITEURS

Même règle : un bloc `EDITEURS` par éditeur, dans l'ordre de `EDITEURS_N` (11 490 notices
à un éditeur, 168 à deux, 4 à trois). Le bloc commence par `EDITEUR_E` ; BCDI y ajoute
l'adresse et les données de sa table des éditeurs (`ISBN_E_E`, `ADRESSE_E`, `VILLE_E`,
`TEMP_E_E`...). Notilib n'écrit que `EDITEUR_E`, ce qui a suffi lors des imports d'essai.

### COLLECTIONS

Toujours un seul bloc, même quand le nom contient « / ». `COLLECTION_C` y est suivi, au
besoin, de `ISSN_C_C`, `PERIODICITE_C`, `SUPPORT_C_C` (Livre, Périodique...), `TYPE_C_C`
(Collection de livre, Périodique imprimé, Autre), `RESPONSABLE_C`, `EDITEUR_C`, `EDITEURS`,
`TEMP_C_C`, et en dernier `DIVCOLL_C` (absent de la DTD officielle).

### EXEMPLAIRES

Un bloc par exemplaire. Ordre : `CODE_EXEMPLAIRE_X`, `COTE_E_X`, `EMPLACEMENT_X`,
**`STATUT_X`**, `ETAT_X`, `TEMP_E_X`, `DATE_ACHAT_E_X`, `DATE_SAISIE_E_X`, `DATE_MODIF_E_X`,
`COUT_E_X`, **`SERIE_X`**, **`DIVEXE_X`**. Les trois éléments en gras manquent dans la DTD
officielle, et `STATUT_X` et `SERIE_X` sont dans tous les exemplaires.

- `STATUT_X` : En-service, Perdu, Mis au pilon, Hors-Prêt, Autre.
- `SERIE_X` : Hors de série, Tête de série, Ex. de série.
- `EMPLACEMENT_X` : liste propre au CDI (Documentaires, Fictions, Coin Lecture...).

Notilib n'écrit pas d'exemplaires : on importe avec l'option « Avec exemplaire » et BCDI
crée un exemplaire par notice avec la cote de la notice.

## Les notices de partie

`NOTICE_PARTIE` décrit une partie d'un document : un chapitre, un article, un film d'un DVD.
Elle commence par `TYPE_NOTICE_N` (Partie, Contribution, Dossier thématique), `SUPPORT_N`,
`LANGUE_N`, `TITRE_N`, `SIGNIFICATIF_N`, `CATALOGUE_N`, `TITRE_NG_N`, puis contient **la
notice générale complète du document hôte** (avec ses éditeurs, auteurs et exemplaires), puis
ses propres champs dans l'ordre de la notice générale (`AUTEURS_N`, `AUTEURS`,
`COLLATION_N`, `IDENTITE_N`, dates, `RESUME_N`, `DESCRIPTEURS_N`, `NATURES_N`,
`TYPES_NATURE_N`...). Notilib ne crée pas de notices de partie.

## Les formats de valeurs

**Listes.** La plupart des champs `_N` à plusieurs valeurs s'écrivent `valeur / valeur /`,
avec « / » final même pour une seule valeur : ISBN_N, EDITEURS_N, AUTEURS_N, FONCTIONS_N,
DESCRIPTEURS_N, MOTS_CLES_N, NATURES_N, TYPES_NATURE_N, GENRES_N, PUBLICS_N, NIVEAUX_N,
DISCIPLINES_N, DIVERS_N, et dans les blocs ISBN_E_E, AUTRES_FORMES_A/E/C,
CARACTERISTIQUES_A. Quelques saisies anciennes collent la barre (`Fiction /Documentaire/`).

**Exceptions.** `LANGUE_N` colle la barre au code et l'écrit en minuscules : `fre/`,
`fre/eng/` (11 590 notices ; 74 notices anciennes ont `Fre /`). `COLLECTION_N`,
`COTE_N`, `TITRE_N`, `RESUME_N`, `NOTES_N`, `COLLATION_N` sont des valeurs simples, sans
« / ».

**ISBN.** Avec tirets le plus souvent (3 661 ISBN-13 et 2 313 ISBN-10 à tirets, 393 sans
tiret). Les deux formes sont acceptées. `CODE_BARRE_N` porte les 13 chiffres sans tiret.

**Dates.** `jj/mm/aaaa` pour la saisie et la modification. `DATE_PARUTION_N` : `aaaa`
(6 997), `jj/mm/aaaa` (3 572, surtout les périodiques), `mm/aaaa` (1 148).

**Montants.** Virgule décimale et deux décimales : `12,00`.

**Cotes.** `R VER`, `BD PAR`, `371.42 ONI`, `S MOLI`... La cote de l'exemplaire reprend en
général celle de la notice (6 702 cas sur 6 873).

**Périodiques.** Un numéro de périodique est une notice générale : `SUPPORT_N` Périodique,
`COLLECTION_N` = titre du périodique, `NO_COLLECTION_N` = numéro, `TITRE_N` = titre et
numéro (`Le Monde 24904`), `DATE_PARUTION_N` complète.

**INDICES_N.** Le champ Dewey n'apparaît dans aucune des 11 691 notices, même les
documentaires cotés `371.42 ONI`. Cette base ne s'en sert pas : l'indice n'y figure que
dans la cote. Notilib continue d'écrire `INDICES_N`, que la DTD officielle prévoit et que
BCDI a accepté lors des imports d'essai.

## Ce que Notilib écrit, et les écarts corrigés (version 0.1.2)

| Point | Avant (0.1.1) | Export BCDI réel | Depuis 0.1.2 |
|---|---|---|---|
| Blocs AUTEURS | un seul bloc, pour le premier auteur | un bloc par auteur | un bloc par auteur, dans l'ordre, avec ses dates et son type |
| Blocs EDITEURS | un seul bloc, pour le premier éditeur | un bloc par éditeur | un bloc par éditeur |
| Divers | `DIVNOT_N` | `DIVERS_N`, liste | `DIVERS_N`, terminé par « / » |
| Date de péremption | `DATE_PER_N` | `DATE_PEREMPTION_N` | `DATE_PEREMPTION_N` |
| LANGUE_N | `Fre /` | `fre/` | `fre/`, `fre/eng/` |
| ISBN_N | `9782302045293` | `978-2-302-04529-3 /` | `9782302045293 /` (sans tirets, forme acceptée) |
| Multi-support | `Document multi-support`, `Multi-support` | `Document multisupport`, `Multisupport` | valeurs BCDI ; les anciennes sont converties à l'export |
| Partition | `Partition` | `Partition musicale` | idem |
| Encodage | ISO-8859-1, déclaration à apostrophes | windows-1252 | windows-1252, déclaration identique à BCDI |
| Mise en page | indentation, fins de ligne Unix | une balise par ligne, CRLF | comme BCDI |
| Validation | DTD officielle (une seule ligne retouchée) | — | `mmnbcdi_reel.dtd` |

Ce qui reste volontairement différent :

- **Champs absents** : `NB_EXE_N`, `DATE_MODIF_N`, `IDENTITE_N` (quand la notice ne vient
  pas de la BnF) et les blocs `EXEMPLAIRES`. BCDI les remplit lui-même à l'import.
- **Tirets des ISBN** : il faudrait la table des tranches d'ISBN de l'Agence internationale
  pour les placer. La forme sans tiret est acceptée par BCDI.
- **Typographie** : Notilib remplace `’`, `œ`, `…` par `'`, `oe`, `...` pour que les
  recherches dans BCDI trouvent les titres tapés au clavier. windows-1252 permettrait de les
  garder ; c'est un choix de catalogage à trancher.
- **Échappement** de `'` et `"` : sans effet sur le contenu.
- **Document cartographique** : valeur absente de cet export (pas d'atlas catalogué
  comme tel), à vérifier sur une base qui en contient.

## À vérifier dans BCDI

Ces points sont déduits de l'export. Un import d'essai les confirmera :

1. un fichier dont une notice a trois auteurs et deux éditeurs (blocs répétés) ;
2. une notice avec `DIVERS_N` et `DATE_PEREMPTION_N` remplis ;
3. un fichier windows-1252 avec un `€` dans le résumé.
