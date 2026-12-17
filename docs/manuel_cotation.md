# Manuel de cotation appliqué (CDI de collège)

Ce fichier résume le manuel de cotation fourni par le CDI et les choix de mise en œuvre
qui ont été validés lors d'un premier catalogage de 1 234 livres. Ce sont les réglages
par défaut du logiciel (`notices_bcdi/moteur/reglages.py`) ; chaque CDI peut les modifier.

## Catégories et cotes

| Catégorie | Préfixe | Lettres | Exemple |
|---|---|---|---|
| Roman | R | 3 premières lettres du nom de l'auteur | `R PUL` |
| Roman en version originale (langue autre que le français) | VO | auteur | `VO ROW` |
| Conte | C | auteur | `C PER` |
| Poésie | P | auteur | `P PRE` |
| Théâtre | T | auteur | `T MOL` |
| Documentaire | indice Dewey, 2 décimales au plus | auteur | `940.1 COP` |
| Bande dessinée, roman graphique | BD | 3 premières lettres de la série, sinon du titre | `BD AST` |
| Manga (manhwa et manhua compris, signalés) | M | série, sinon titre | `M ONE` |
| Album | A | titre | `A DER` |
| Orientation (Dewey 371.4x) | O | titre | `O MET` |
| Fonds pédagogique | PEDA | auteur | (non détecté automatiquement) |
| Périodiques | pas de cote | | |

- Les articles en tête ne comptent pas : Le, La, Les, L', Un, Une, De, Du, Des, D'
  (et The, A, An pour les titres anglais).
- La cote est en majuscules, sans accents (`R EME` pour Émeriau).
- Pas d'auteur principal (ouvrage collectif, « sous la direction de ») : lettres du titre,
  signalé dans le rapport.
- Documentaire sans Dewey fiable : la cote commence par `?` (par ex. `? CUR`) ;
  la documentaliste saisit l'indice et la cote est recalculée.
- La Dewey est tronquée à 2 décimales, zéros finaux retirés (`944.0361` → `944.03`).
- La Dewey 676 que la BnF met sur les fictions (811.5, 843.92...) n'est pas utilisée. Le
  « cadre de classement de la Bibliographie nationale » (zone 686 : 805 = BD, 809 = jeunesse,
  802/822 = théâtre...) n'est pas de la Dewey : il sert seulement à deviner la catégorie.

## Comment la catégorie est déduite

Dans l'ordre : forme du document dans la notice (UNIMARC 105, position 11 = forme
littéraire, positions 4-7 contenant « t » = BD), mentions de forme 608 (Romans, Bandes
dessinées, Mangas, Contes, Théâtre, Poésie, Albums...), Dewey, cadre de classement BnF.
Manga = langue d'origine japonaise ou éditeur manga connu (Kana, Ki-oon, Pika, Glénat
manga...). Quand la BnF ne suffit pas, la notice Sudoc est consultée. Les tomes d'une même
série reçoivent la même catégorie. En dernier recours, « roman » par défaut, signalé.

## Titres

- Titre propre : page de titre (forme BnF), sans traduction.
- Sous-titre : ` : ` puis minuscule (`De la corruption : morale et pouvoir`).
- Plusieurs titres propres : ` ; `. Titre parallèle : ` = `.
- Séries : `Titre commun. T. 03. Titre dépendant`, numéro sur deux chiffres minimum.
  - « T. » pour les romans et les BD, « Vol. » pour les mangas.
  - Exemples : `Seuls. T. 01. La disparition`, `Dragon Ball Super. Vol. 20. Combat à pleine puissance`.
  - Sous-titre du titre commun : `Spirou : L'espoir malgré tout. Vol. 01. Un mauvais départ`.
  - Le nom de la série est uniformisé sur la forme la plus fréquente à la BnF.
  - Série sans numéro de tome dans les notices : signalé dans le rapport.

## Collections

- Fictions : le champ Collection porte le nom de la **série** (vide hors série), et le
  numéro de tome va dans « Numéro dans la collection ». BCDI n'a pas de champ Série.
- Documentaires : collection éditoriale (avec ISSN si connu).

## Champs volontairement laissés vides

Niveaux, Publics, Genres, Emplacement (gommettes de genre gérées à la main), Disciplines,
prix. Les vedettes RAMEAU vont en Mots clés. Les descripteurs ne viennent que de Motbis.

## Exemplaires

Aucun bloc EXEMPLAIRES n'est écrit : à l'import, choisir « Avec exemplaire », BCDI crée un
exemplaire par notice et y reporte la cote.
