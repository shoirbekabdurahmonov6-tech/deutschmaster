# PyInstaller retsepti: ilovani Python’siz ishlaydigan papkaga yig‘adi (dist/DeutschMaster AI/).
# Buyruq: python -m PyInstaller --noconfirm tools/ilova.spec. Hammasini birdaniga EXE_YASASH.bat bajaradi.
import sys
from pathlib import Path

from PyInstaller.utils.hooks import copy_metadata
from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct,
                                                 VSVersionInfo)

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT))
from core.config import APP_NAME, APP_VERSION

RESOURCES = ("assets", "prompts", "data_seed")
SETTINGS = [name for name in ("models.json", "tutors.json", "google_client.json") if (ROOT / name).exists()]  # oxirgisi bo‘lmasligi mumkin
# Sahifalar ui/registry.py orqali nomi bilan yuklanadi, PyInstaller ularni o‘zi topa olmaydi.
MODULES = [f"{folder}.{path.stem}" for folder in ("core", "ui") for path in sorted((ROOT / folder).glob("*.py")) if path.stem != "__init__"]
UNUSED = ["PIL._avif", "PIL.AvifImagePlugin", "pygame.tests", "pygame.examples", "pygame.docs", "numpy.f2py", "numpy.testing", "setuptools", "pip",
          "unittest", "pydoc", "doctest", "test", "lib2to3", "xmlrpc", "curses"]
WINDOWS_OWN = ("api-ms-win-", "ucrtbase")  # Windows 10 va 11 ning o‘zida bor

numbers = tuple(int(part) for part in APP_VERSION.split(".")) + (0,)
about = VSVersionInfo(
    ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
    kids=[StringFileInfo([StringTable("040904B0", [
              StringStruct("ProductName", APP_NAME), StringStruct("FileDescription", APP_NAME), StringStruct("CompanyName", APP_NAME),
              StringStruct("ProductVersion", APP_VERSION), StringStruct("FileVersion", APP_VERSION),
              StringStruct("OriginalFilename", f"{APP_NAME}.exe")])]),
          VarFileInfo([VarStruct("Translation", [1033, 1200])])])

found = Analysis([str(ROOT / "main.py")], pathex=[str(ROOT)], hiddenimports=MODULES, excludes=UNUSED,
                 datas=[(str(ROOT / name), name) for name in RESOURCES] + [(str(ROOT / name), ".") for name in SETTINGS]
                 + copy_metadata("pypdfium2"))  # PDFium litsenziyalari shu yerda
found.binaries = [item for item in found.binaries if not Path(item[0]).name.lower().startswith(WINDOWS_OWN)]
program = EXE(PYZ(found.pure), found.scripts, exclude_binaries=True, name=APP_NAME, icon=str(ROOT / "assets" / "app.ico"), version=about,
              console=False, upx=False)
COLLECT(program, found.binaries, found.datas, name=APP_NAME, upx=False)
