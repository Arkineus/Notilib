"""Lance le logiciel (double-clic sous Windows, ou point d'entrée de la version portable)."""
import sys

from notices_bcdi.interface.app import main

sys.exit(main())
