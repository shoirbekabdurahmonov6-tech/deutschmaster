"""Kod tuzilishi qoidalari: core/ oynaga bog‘liq emas, shuning uchun boshqa platformada ham ishlaydi."""
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WINDOW_LIBRARIES = {"tkinter", "customtkinter", "PIL", "pygame", "sounddevice", "numpy", "winsound", "ui"}


@pytest.mark.parametrize("path", sorted((ROOT / "core").glob("*.py")), ids=lambda path: path.name)
def test_core_does_not_need_a_window(path):
    imports = re.findall(r"^\s*(?:from|import)\s+(\w+)", path.read_text(encoding="utf-8"), re.MULTILINE)
    assert not WINDOW_LIBRARIES & set(imports)


def test_every_page_and_icon_exists():
    from core import config
    from ui.registry import PAGES

    for page in PAGES:
        assert page.load() and (config.ICONS_DIR / f"{page.icon}.png").exists()
    code = "\n".join(path.read_text(encoding="utf-8") for path in [*(ROOT / "ui").glob("*.py"), ROOT / "core" / "plan.py"])
    names = set(re.findall(r'icon(?:_name)?="([\w-]+)"', code)) | set(re.findall(r'theme\.icon\("([\w-]+)"', code))
    assert not [name for name in names if name and not (config.ICONS_DIR / f"{name}.png").exists()]


def test_own_methods_do_not_hide_tkinter_ones():
    """Masalan, vidjet sinfida “_draw” yoki “_register” degan metod yozilsa, oyna tushunarsiz buziladi."""
    import importlib
    import inspect

    allowed = {"destroy", "set", "get", "configure", "cget", "focus_set"}
    for path in (ROOT / "ui").glob("*.py"):
        module = importlib.import_module(f"ui.{path.stem}")
        for name, cls in inspect.getmembers(module, inspect.isclass):
            if cls.__module__ != module.__name__:
                continue
            library = [base for base in cls.__mro__[1:] if base.__module__.startswith(("customtkinter", "tkinter"))]
            clashes = [key for key in vars(cls) if not key.startswith("__") and key not in allowed and any(key in vars(base) for base in library)]
            assert not clashes, f"{path.name}: {name}.{clashes}"


@pytest.mark.parametrize("path", sorted(set((ROOT / "ui").glob("*.py")) - {ROOT / "ui" / "tkfix.py"}), ids=lambda path: path.name)
def test_own_attributes_do_not_hide_tkinter_ones(path):
    """tkinter har vidjetga o‘zi yozadigan nomlar: “self._name = ...” deb yozilsa, vidjet to‘g‘ri o‘chmaydi."""
    code = path.read_text(encoding="utf-8")
    assert not re.findall(r"self\.(_name|_w|_tclCommands|children|master|tk|widgetName)\s*=[^=]|def (_name|_w|children|master|tk)\(", code)


def test_old_files_are_moved_not_deleted(tmp_path, monkeypatch):
    from core import config, upgrade

    monkeypatch.setattr(config, "PROJECT_DIR", tmp_path)
    (tmp_path / "database.py").write_text("eski", encoding="utf-8")
    (tmp_path / "assets/avatars/coach").mkdir(parents=True)
    (tmp_path / "data").mkdir()
    assert set(upgrade.tidy()) == {"database.py", "assets/avatars/coach"} and upgrade.tidy() == []
    assert (tmp_path / "eski_versiya/database.py").read_text(encoding="utf-8") == "eski" and (tmp_path / "data").exists()


def test_results_are_copied_when_the_zip_was_unpacked_elsewhere(tmp_path, monkeypatch):
    """Windows ZIP’ni o‘zi ochganda yangi nomli papka yaratadi: “DeutschMaster_AI (1)”."""
    from core import config, upgrade
    from core.database import Database

    old, new = tmp_path / "DeutschMaster_AI" / "DeutschMaster_AI", tmp_path / "DeutschMaster_AI (1)" / "DeutschMaster_AI"
    for folder in (old, new):
        (folder / "data").mkdir(parents=True)
    monkeypatch.setattr(config, "HOME_DIR", new)
    monkeypatch.setattr(config, "DB_PATH", new / "data" / "deutschmaster.db")
    monkeypatch.setattr(config, "ENV_PATH", new / ".env")
    for name in ("GROQ_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    assert upgrade.previous() is None

    used = Database(old / "data" / "deutschmaster.db")
    used.set_setting("tutor", "friend_f")
    (old / ".env").write_text("GROQ_API_KEY=eski-groq\nGEMINI_API_KEY=eski-gemini\n", encoding="utf-8")
    (new / ".env").write_text("GROQ_API_KEY=\nGEMINI_API_KEY=yangi-gemini\n", encoding="utf-8")
    assert upgrade.previous() == old
    upgrade.adopt(old)  # baza hali ochiq: oxirgi yozuvlar ham ko‘chishi kerak
    used.close()

    copy = Database(config.DB_PATH)
    assert copy.setting("tutor") == "friend_f" and upgrade.previous() is None
    copy.close()
    assert config.api_key("GROQ_API_KEY") == "eski-groq" and config.api_key("GEMINI_API_KEY") == "yangi-gemini"
    assert sorted(path.name for path in (new / "data").iterdir()) == ["deutschmaster.db"]


def test_installed_version_finds_the_old_folder(tmp_path, monkeypatch):
    """O‘rnatilgan .exe ning yonida eski papka bo‘lmaydi: u eslatma jadvalidan va odatiy joylardan qidiradi."""
    from core import config, reminders, upgrade
    from core.database import Database

    monkeypatch.setattr(config, "FROZEN", True)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "AppData" / "data" / "deutschmaster.db")
    downloads, far = tmp_path / "Downloads" / "DeutschMaster_AI" / "DeutschMaster_AI", tmp_path / "Uzoq" / "papka"
    for folder in (downloads, far):
        (folder / "data").mkdir(parents=True)
        Database(folder / "data" / "deutschmaster.db").close()
    monkeypatch.setattr(upgrade, "_usual_places", lambda: [tmp_path / "Downloads", tmp_path / "yoq"])
    monkeypatch.setattr(reminders, "scheduled_folder", lambda: None)
    assert upgrade.previous() == downloads
    os.utime(downloads / "data" / "deutschmaster.db", (1, 1))
    monkeypatch.setattr(reminders, "scheduled_folder", lambda: far)
    assert upgrade.previous() == far


def test_chosen_folder_is_joined_and_stays_untouched(db, tmp_path, monkeypatch):
    from core import config, upgrade
    from core.database import Database

    monkeypatch.setattr(config, "ENV_PATH", tmp_path / "yangi.env")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    old = tmp_path / "eski"
    (old / "data").mkdir(parents=True)
    with pytest.raises(ValueError):
        upgrade.join(db, old)
    other = Database(old / "data" / "deutschmaster.db")
    other.finish_step("A1", 1, "test", 90)
    other.close()
    (old / ".env").write_text("GEMINI_API_KEY=eski-kalit\n", encoding="utf-8")
    db.finish_step("A1", 1, "video")
    before = (old / "data" / "deutschmaster.db").read_bytes()
    upgrade.join(db, old)
    assert db.lesson_steps("A1") == {1: {"test": 90, "video": 100}} and config.api_key("GEMINI_API_KEY") == "eski-kalit"
    assert (old / "data" / "deutschmaster.db").read_bytes() == before
