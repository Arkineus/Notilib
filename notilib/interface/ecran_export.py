"""Écran 3 : export du fichier MémoNotices et du rapport."""
from __future__ import annotations

import os
import re

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QFileDialog, QGroupBox, QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QRadioButton, QVBoxLayout, QWidget)

from ..moteur.export import ecrire_rapport, ecrire_xml
from .commun import aide, principal, titre_ecran

IMPORT_BCDI = """<ol>
<li>Faites une sauvegarde de la base BCDI (ou importez d'abord dans une base de test).</li>
<li>Dans BCDI, ouvrez l'import de notices au format MémoNotices et choisissez le fichier XML.</li>
<li>Pour un premier passage, utilisez le contrôle « Syntaxe seulement ».</li>
<li>Choisissez « Avec exemplaire » : BCDI crée un exemplaire par notice et y reporte la cote.</li>
<li>Après l'import, cherchez les cotes qui commencent par « ? » : ce sont des documentaires
dont l'indice Dewey reste à saisir.</li>
</ol>"""


class EcranExport(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('ecran')
        self.modele = None
        self.bilan = QLabel()
        self.bilan.setWordWrap(True)
        self.r_toutes = QRadioButton('Toutes les notices trouvées ou saisies')
        self.r_validees = QRadioButton('Seulement les notices validées')
        self.r_validees.setChecked(True)
        self.b_export = QPushButton('Exporter…')
        principal(self.b_export, grand=True)
        self.b_export.setText('Exporter le fichier pour BCDI…')
        self.b_export.clicked.connect(self._exporter)
        self.resultat = QLabel()
        self.resultat.setWordWrap(True)
        self.resultat.setOpenExternalLinks(False)
        self.resultat.linkActivated.connect(lambda l: QDesktopServices.openUrl(QUrl.fromLocalFile(l)))

        g = QGroupBox('Que faut-il exporter ?')
        lg = QVBoxLayout(g)
        lg.addWidget(self.r_validees); lg.addWidget(self.r_toutes)
        h = QHBoxLayout(); h.addWidget(self.b_export); h.addStretch()
        lg.addLayout(h)
        lg.addWidget(self.resultat)
        gi = QGroupBox('Importer dans BCDI')
        li = QVBoxLayout(gi)
        t = QLabel(IMPORT_BCDI); t.setWordWrap(True)
        li.addWidget(t)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(12)
        lay.addWidget(titre_ecran('Export vers BCDI'))
        lay.addWidget(self.bilan)
        lay.addWidget(g)
        lay.addWidget(gi)
        lay.addWidget(aide('Le logiciel produit deux fichiers : le fichier XML à importer dans BCDI, '
                           'et un rapport (fichier CSV) qui s\'ouvre dans Excel ou LibreOffice, '
                           'avec une ligne par livre et les points à vérifier.'))
        lay.addStretch()

    def charger(self, modele):
        self.modele = modele
        self.resultat.clear()
        self.rafraichir()

    def rafraichir(self):
        if not self.modele:
            return
        c = self.modele.chantier.compter()
        introuvables = sum(1 for i in self.modele.isbns if i in self.modele.reponses and not self.modele.trouve(i))
        self.bilan.setText(
            '<b>%d</b> livres dans ce chantier : <b>%d</b> validés, %d à revoir, %d pas encore validés, '
            'dont %d introuvables à la BnF et au Sudoc. %d n\'ont pas encore été cherchés.' % (
                c['total'], c['validee'], c['a_revoir'], c['a_valider'], introuvables,
                c['total'] - c['recherches_faites']))
        self.r_validees.setText('Seulement les notices validées (%d)' % c['validee'])

    def _exporter(self):
        validees = self.r_validees.isChecked()
        notices, absents = self.modele.assembler(seulement_validees=validees)
        if not notices:
            QMessageBox.information(self, 'Export', 'Aucune notice à exporter.' +
                                    (' Validez d\'abord des notices, ou choisissez « Toutes les notices ».'
                                     if validees else ''))
            return
        nom = re.sub(r'[^\w-]+', '_', self.modele.chantier.nom or 'chantier').strip('_')
        dossier = os.path.dirname(self.modele.chantier.chemin)
        chemin, _ = QFileDialog.getSaveFileName(self, 'Enregistrer le fichier pour BCDI',
                                                os.path.join(dossier, 'notices_%s.xml' % nom),
                                                'Fichier MémoNotices (*.xml)')
        if not chemin:
            return
        if not chemin.lower().endswith('.xml'):
            chemin += '.xml'
        rapport = chemin[:-4] + '_rapport.csv'
        try:
            erreurs = ecrire_xml(notices, chemin)
            ecrire_rapport(notices, absents, rapport)
        except OSError as e:
            QMessageBox.warning(self, 'Export impossible', 'Le fichier n\'a pas pu être écrit :\n%s' % e)
            return
        texte = ('<b>%d notices exportées</b> dans <a href="%s">%s</a>, rapport dans '
                 '<a href="%s">%s</a>.' % (len(notices), chemin, os.path.basename(chemin),
                                            rapport, os.path.basename(rapport)))
        if absents:
            texte += ' %d livres sans notice sont listés dans le rapport.' % len(absents)
        if erreurs:
            texte += ('<br><span style="color:#c62828">Attention : le fichier ne respecte pas le format '
                      'MémoNotices (%s). Signalez-le à l\'auteur du logiciel.</span>' % erreurs[0])
        self.resultat.setText(texte)
