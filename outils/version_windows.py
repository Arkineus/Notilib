"""Écrit version_windows.txt pour PyInstaller (--version-file) d'après notilib.__version__."""
import os
import re

ICI = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(ICI, '..', 'notilib', '__init__.py'), encoding='utf-8') as fh:
    VERSION = re.search(r'__version__ = "([^"]+)"', fh.read()).group(1)
nums = [int(x) for x in VERSION.split('.')] + [0, 0, 0]
t = tuple(nums[:4])
TEXTE = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={t}, prodvers={t}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040C04B0', [
      StringStruct('CompanyName', 'Sylvain Bérard'),
      StringStruct('FileDescription', 'Notilib - des ISBN aux notices BCDI'),
      StringStruct('FileVersion', '{VERSION}'),
      StringStruct('InternalName', 'Notilib'),
      StringStruct('LegalCopyright', 'Sylvain Bérard, 2026. Licence libre GNU GPL v3'),
      StringStruct('OriginalFilename', 'Notilib.exe'),
      StringStruct('ProductName', 'Notilib'),
      StringStruct('ProductVersion', '{VERSION}')])]),
    VarFileInfo([VarStruct('Translation', [1036, 1200])])
  ]
)
"""
with open(os.path.join(ICI, '..', 'version_windows.txt'), 'w', encoding='utf-8') as fh:
    fh.write(TEXTE)
if os.environ.get('GITHUB_ENV'):
    with open(os.environ['GITHUB_ENV'], 'a', encoding='utf-8') as fh:
        fh.write('VERSION=%s\n' % VERSION)
print(VERSION)
