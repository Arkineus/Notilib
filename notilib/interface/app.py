"""Lancement de l'interface."""
import sys

from PySide6.QtCore import QCoreApplication, QLocale, QSettings, QTranslator, QLibraryInfo
from PySide6.QtWidgets import QApplication

from . import theme
from .fenetre import NOM, Fenetre


def main():
    QCoreApplication.setOrganizationName('Notilib')
    QCoreApplication.setApplicationName(NOM)
    app = QApplication.instance() or QApplication(sys.argv)
    theme.appliquer(app, QSettings().value('apparence', 'sombre'))
    # boutons standard (Oui, Non, Annuler…) en français
    tr = QTranslator(app)
    if tr.load(QLocale('fr_FR'), 'qtbase', '_', QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(tr)
    f = Fenetre()
    f.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
