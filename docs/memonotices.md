# Format MémoNotices et import dans BCDI

## Le fichier produit

- XML MémoNotices écrit comme les exports de BCDI : encodage windows-1252, sans DOCTYPE,
  une balise par ligne, fins de ligne Windows.
- Une `NOTICE_GENERALE` par livre, chacune dans son bloc `NOTICES`.
- Un bloc `AUTEURS` par auteur et un bloc `EDITEURS` par éditeur, dans l'ordre des listes
  `AUTEURS_N` et `EDITEURS_N`.
- Le fichier est contrôlé avec `notilib/donnees/mmnbcdi_reel.dtd`, relevée dans un export
  BCDI réel de 11 691 notices. La DTD officielle `mmnbcdi2009` est plus stricte que BCDI.
  Le détail est dans [format_memonotices.md](format_memonotices.md).

## Champs remplis

| Champ BCDI | Élément | Contenu |
|---|---|---|
| Type de document | TYPE_DOC_N | Texte imprimé (ou multi-support, cartographique) |
| Cote | COTE_N | selon le manuel de cotation |
| Édition | EDITION_N | mention d'édition |
| ISBN, code-barres | ISBN_N, CODE_BARRE_N | ISBN-13 scanné (`9782070538515 /` et `9782070538515`) |
| Éditeurs | EDITEURS_N + EDITEURS | 2 éditeurs au plus, un bloc EDITEURS chacun |
| Collection | COLLECTION_N, COLLECTIONS, NO_COLLECTION_N, ISSN_N | série (fiction) ou collection éditoriale (documentaire) |
| Langue | LANGUE_N | codes de la notice, écrits comme BCDI : `fre/`, `fre/eng/` |
| Titre | TITRE_N, TITRE_NG_N | selon le manuel |
| Auteurs, fonctions | AUTEURS_N, AUTEURS, FONCTIONS_N | 6 au plus, un bloc AUTEURS chacun avec ses dates |
| Collation | COLLATION_N | pagination, illustrations, format |
| Notes | NOTES_N | saisies par la documentaliste |
| Identifiant | IDENTITE_N | `BNF-cb...` quand la notice vient de la BnF |
| Dates | DATE_PARUTION_N, DATE_SAISIE_N | année ; date du jour |
| Lien | LIEN_N | notice BnF ou Sudoc d'origine |
| Résumé | RESUME_N | BnF, sinon Sudoc |
| Descripteurs | DESCRIPTEURS_N | saisis à la main, contrôlés dans Motbis |
| Mots clés | MOTS_CLES_N | vedettes RAMEAU |
| Indices | INDICES_N | Dewey des documentaires |
| Nature | NATURES_N, TYPES_NATURE_N | Roman, Documentaire, Bande dessinée... ; Fiction / Documentaire |

Les valeurs multiples sont écrites `valeur 1 / valeur 2 /`, comme dans les fichiers BCDI.

## Importer dans BCDI

1. Faire une sauvegarde de la base (ou importer d'abord dans une base de test).
2. Dans BCDI, ouvrir l'import de notices au format MémoNotices et choisir le fichier XML
   (voir le manuel BCDI ci-dessous pour le chemin exact selon la version).
3. Pour un premier passage, utiliser l'option de contrôle « Syntaxe seulement ».
4. Choisir « Avec exemplaire » : BCDI crée un exemplaire par notice et y reporte la cote.
5. Après l'import, rechercher les cotes commençant par « ? » : ce sont des documentaires
   dont l'indice Dewey reste à saisir.

Le manuel BCDI décrit l'import ici :
https://ressources.solutionsdocumentaires.fr/manuels/bcdi/college-lycee/module_6_3_1_1_print.htm
et la structure XML ici :
https://ressources.solutionsdocumentaires.fr/manuels/bcdi/college-lycee/module_13_4.htm
