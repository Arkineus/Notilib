# Notilib

Logiciel libre pour Windows destiné aux professeurs documentalistes : il transforme une
liste d'ISBN (scannés à la douchette, collés ou lus dans un fichier) en notices au format
**MémoNotices**, prêtes à importer dans **BCDI**.

- Les notices viennent de sources ouvertes et gratuites : la **BnF** (service SRU) et le
  **Sudoc** (Abes), sous Licence ouverte Etalab, complétées par **Open Library** et
  **Google Books** (facultatifs, réglables).
- Pour chaque livre, le logiciel propose une notice **Notilib** : bâtie sur la meilleure
  notice (BnF, sinon Sudoc…), harmonisée selon le plan de classement (cote, titres, tomaison)
  et complétée avec les autres sources (résumé, mots clés, publics, genres…). Les notices BnF,
  Sudoc, Open Library et Google Books restent consultables telles que récupérées.
- La notice s'affiche comme dans BCDI (onglets *Description bibliographique* et *Analyse
  documentaire*, mêmes noms de champs) ; chaque version se corrige, les champs modifiés
  apparaissent en bleu.
- La cote, le titre, la tomaison des séries et l'indice Dewey suivent le manuel de cotation
  du CDI, réglable pour chaque établissement (voir [docs/manuel_cotation.md](docs/manuel_cotation.md)).
- Aucune intelligence artificielle : ce que les catalogues ne donnent pas (descripteurs
  Motbis, Dewey manquante), la documentaliste le saisit.

> **État : en développement (version 0.2).** Le premier logiciel fonctionne : saisie,
> recherche BnF, Sudoc, Open Library et Google Books, validation et correction des notices, export, réglages.
> Une version portable de test est construite automatiquement à chaque modification
> (onglet *Actions* du dépôt, fichier `Notilib-0.2-portable`).

## Étapes du projet

1. **Moteur séparé de l'interface** (fait) : interrogation BnF et Sudoc, règles du manuel
   devenues des réglages, chantiers enregistrés (on reprend le travail le lendemain),
   export MémoNotices conforme aux exports BCDI réels et rapport CSV.
2. **Premier logiciel** (fait) : saisie à la douchette ou par liste, recherche en arrière-plan
   avec pause et reprise, liste des livres à voyants, notice corrigeable champ par champ
   (la cote suit), saisie manuelle des livres introuvables, export, réglages du manuel.
3. **Versions de notices** (fait) : notice Notilib proposée, versions BnF, Sudoc, Open Library
   et Google Books consultables et modifiables, présentation façon BCDI, apparence sombre.
4. **Plan de classement personnalisable** (version 0.2) : catégories ajoutées par chaque CDI
   (roman policier, fantastique, science-fiction, biographie… repérées d'après le genre
   indiqué par la notice), numéro de tome sans mot ou suivi d'une virgule, numéro de tome
   ajouté à la cote si on le souhaite (« BD DRO 1 »).
5. Saisie des descripteurs avec autocomplétion Motbis.
6. Version portable pour Windows 10 et 11 et guide d'installation illustré.

## Pour les développeurs

Python 3.10 ou plus récent, et `lxml` :

```
pip install -r requirements.txt
python -m pytest -q tests
```

Lancer le logiciel : `python -m notilib` (ou double-clic sur `lancer_notilib.pyw`).
Le moteur s'utilise aussi en ligne de commande :

```
python -m notilib ajouter  mon_lot.chantier isbn.txt
python -m notilib chercher mon_lot.chantier
python -m notilib exporter mon_lot.chantier sortie/notices
```

Organisation du code :

| Fichier | Rôle |
| --- | --- |
| `notilib/moteur/sources.py` | Accès à la BnF, au Sudoc, à Open Library, à Google Books et à Motbis (délais, reprise sur erreur 429, cache) |
| `notilib/moteur/versions.py` | Versions d'une notice : brutes par source, et proposition Notilib |
| `notilib/moteur/regles.py` | Règles de catalogage : catégorie, cote, titre, Dewey, auteurs, XML |
| `notilib/moteur/reglages.py` | Réglages propres à chaque CDI (préfixes de cote, décimales Dewey…) |
| `notilib/moteur/assemblage.py` | Versions d'un livre, notice de départ, corrections manuelles par version |
| `notilib/moteur/chantier.py` | Chantier enregistré dans un fichier SQLite |
| `notilib/moteur/recherche.py` | Interrogation des catalogues pour tout un chantier, avec reprise |
| `notilib/moteur/export.py` | Fichier MémoNotices (windows-1252, structure des exports BCDI) et rapport CSV |
| `docs/format_memonotices.md` | Structure MémoNotices relevée dans un export BCDI réel, écarts avec la DTD officielle |
| `outils/analyser_export.py` | Analyse d'un export BCDI pour vérifier cette structure |
| `notilib/interface/` | Interface Qt : fenêtre, écrans Saisie, Validation, Export, Réglages |
| `.github/workflows/windows.yml` | Tests, puis construction de la version portable Windows (PyInstaller) |

Le test `tests/test_regression.py` vérifie que le moteur redonne, notice par notice, le
fichier produit pour les 1 223 livres du premier lot catalogués d'après la BnF et le Sudoc
(notice Notilib sans enrichissement).

## Retours

Les retours se font par mail à l'auteur (adresse indiquée sur la page de téléchargement).

## Licence

GNU GPL v3 : voir [LICENSE](LICENSE). Les données bibliographiques de la BnF et du Sudoc
sont réutilisées sous Licence ouverte Etalab ; chaque notice garde le lien vers sa notice
d'origine. Open Library (Internet Archive) et Google Books sont interrogés selon leurs
conditions d'utilisation (une requête par seconde au plus).
