# Notices BCDI

Logiciel libre pour Windows destiné aux professeurs documentalistes : il transforme une
liste d'ISBN (scannés à la douchette, collés ou lus dans un fichier) en notices au format
**MémoNotices**, prêtes à importer dans **BCDI**.

- Les notices viennent de sources ouvertes et gratuites : la **BnF** (service SRU) et le
  **Sudoc** (Abes), sous Licence ouverte Etalab.
- La cote, le titre, la tomaison des séries et l'indice Dewey suivent le manuel de cotation
  du CDI, réglable pour chaque établissement (voir [docs/manuel_cotation.md](docs/manuel_cotation.md)).
- Quand les catalogues proposent plusieurs versions d'une notice, la documentaliste choisit
  et corrige champ par champ avant l'export.
- Aucune intelligence artificielle : ce que les catalogues ne donnent pas (descripteurs
  Motbis, Dewey manquante), la documentaliste le saisit.

> **État : en développement (version 0.1).** Le premier logiciel fonctionne : saisie,
> recherche BnF et Sudoc, validation et correction des notices, export, réglages.
> Une version portable de test est construite automatiquement à chaque modification
> (onglet *Actions* du dépôt, fichier `Notices-BCDI-portable.zip`).

## Étapes du projet

1. **Moteur séparé de l'interface** (fait) : interrogation BnF et Sudoc, règles du manuel
   devenues des réglages, chantiers enregistrés (on reprend le travail le lendemain),
   export MémoNotices validé par la DTD et rapport CSV.
2. **Premier logiciel** (fait) : saisie à la douchette ou par liste, recherche en arrière-plan
   avec pause et reprise, liste des livres à voyants, notice corrigeable champ par champ
   (la cote suit), saisie manuelle des livres introuvables, export, réglages du manuel.
3. Comparaison des versions de notices (onglets par source, voyants vert/orange/rouge),
   ajout d'Open Library et de Google Books.
4. Saisie des descripteurs avec autocomplétion Motbis.
5. Version portable pour Windows 10 et 11 et guide d'installation illustré.

## Pour les développeurs

Python 3.10 ou plus récent, et `lxml` :

```
pip install -r requirements.txt
python -m pytest -q tests
```

Lancer le logiciel : `python -m notices_bcdi` (ou double-clic sur `lancer_notices_bcdi.pyw`).
Le moteur s'utilise aussi en ligne de commande :

```
python -m notices_bcdi ajouter  mon_lot.chantier isbn.txt
python -m notices_bcdi chercher mon_lot.chantier
python -m notices_bcdi exporter mon_lot.chantier sortie/notices
```

Organisation du code :

| Fichier | Rôle |
| --- | --- |
| `notices_bcdi/moteur/sources.py` | Accès à la BnF, au Sudoc et à Motbis (délais, reprise sur erreur 429, cache) |
| `notices_bcdi/moteur/regles.py` | Règles de catalogage : catégorie, cote, titre, Dewey, auteurs, XML |
| `notices_bcdi/moteur/reglages.py` | Réglages propres à chaque CDI (préfixes de cote, décimales Dewey…) |
| `notices_bcdi/moteur/assemblage.py` | Notice par version, notice finale, corrections manuelles |
| `notices_bcdi/moteur/chantier.py` | Chantier enregistré dans un fichier SQLite |
| `notices_bcdi/moteur/recherche.py` | Interrogation des catalogues pour tout un chantier, avec reprise |
| `notices_bcdi/moteur/export.py` | Fichier MémoNotices (ISO-8859-1, DTD 2009) et rapport CSV |
| `notices_bcdi/interface/` | Interface Qt : fenêtre, écrans Saisie, Validation, Export, Réglages |
| `.github/workflows/windows.yml` | Tests, puis construction de la version portable Windows (PyInstaller) |

Le test `tests/test_regression.py` vérifie que le moteur redonne, notice par notice, le
fichier produit pour les 1 223 livres du premier lot catalogués d'après la BnF et le Sudoc.

## Retours

Les retours se font par mail à l'auteur (adresse indiquée sur la page de téléchargement).

## Licence

GNU GPL v3 : voir [LICENSE](LICENSE). Les données bibliographiques de la BnF et du Sudoc
sont réutilisées sous Licence ouverte Etalab ; chaque notice garde le lien vers sa notice
d'origine.
