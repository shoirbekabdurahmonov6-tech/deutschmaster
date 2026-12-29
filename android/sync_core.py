"""Kompyuter versiyasidagi mantiq va darslarni Android loyihasiga ko‘chiradi. Har yig‘ishdan oldin ishga tushiring.

    python sync_core.py [kod papkasi]        (ko‘rsatilmasa: ustki papka yoki ../DeutschMaster_AI_ilova/kod)
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN = HERE / "app" / "src" / "main"
NEAR = HERE.parent / "DeutschMaster_AI_ilova" / "kod"
RESOURCES = ("data_seed", "prompts", "assets", "models.json", "tutors.json", "google_client.json")  # oxirgisi bo‘lmasligi mumkin


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else next((one for one in (HERE.parent, NEAR) if (one / "core").is_dir()), NEAR)
    if not (source / "core" / "config.py").exists():
        sys.exit(f"core/ topilmadi: {source}")
    skip = shutil.ignore_patterns("__pycache__", "*.pyc", "app.ico")
    core, bundle = MAIN / "python" / "core", MAIN / "assets" / "res"
    for folder in (core, bundle):
        shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(source / "core", core, ignore=skip)
    bundle.mkdir(parents=True)
    for name in RESOURCES:
        path = source / name
        if name == "google_client.json" and not path.exists():
            print("DIQQAT: google_client.json yo‘q. Bu APK da “Google bilan kirish” bir bosishda ishlamaydi, foydalanuvchidan ulanish fayli so‘raladi.")
            continue
        shutil.copytree(path, bundle / name, ignore=skip) if path.is_dir() else shutil.copy2(path, bundle / name)
    files = sorted(str(path.relative_to(bundle).as_posix()) for path in bundle.rglob("*") if path.is_file())
    (bundle / "files.txt").write_text("\n".join(files), encoding="utf-8")
    print(f"core: {len(list(core.glob('*.py')))} fayl, resurslar: {len(files)} fayl")


if __name__ == "__main__":
    main()
