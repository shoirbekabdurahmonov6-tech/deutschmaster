"""APK yig‘ish. Odatda bash yigish.sh orqali ishga tushadi: u kerakli dasturlarni o‘rnatadi va core/ ni yangilaydi.

Android Studio shart emas: Android vositalari Ubuntu paketlaridan, kutubxonalar Maven Central va PyPI’dan olinadi.
Python qismi Chaquopy 17.2 o‘z Gradle plaginida yig‘adigan tartibda joylanadi (PythonTasks.kt).
"""
from __future__ import annotations

import hashlib
import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from fnmatch import fnmatch
from pathlib import Path

MIN_SDK, TARGET_SDK = 24, 34
ABIS = ("arm64-v8a", "armeabi-v7a")
REQUIREMENTS = ("requests>=2.32,<3", "python-dotenv>=1.1,<2", "edge-tts>=7.2.8,<8", "pypdf>=7,<8")

ROOT = Path(__file__).resolve().parent
MAIN = ROOT / "app/src/main"
BUILD, DIST = ROOT / "build", ROOT / "dist"
VERSION_NAME = re.search(r'APP_VERSION = "(.+?)"', (MAIN / "python/core/config.py").read_text(encoding="utf-8")).group(1)
VERSION_CODE = sum(int(part) * weight for part, weight in zip(VERSION_NAME.split("."), (10000, 100, 1), strict=True))  # 2.8.0 -> 20800, har versiyada o‘zi oshadi
ALIAS = "deutschmaster"
CERTIFICATE = "8022886a898966675716983c037a024c2f9d6a3e624f366ceb298209e720a245"  # telefondagi ilova faqat shu imzoli yangi versiyani qabul qiladi
CACHE = Path(os.environ.get("DEUTSCHMASTER_CACHE", Path.home() / ".cache/deutschmaster_apk"))
JAVA8 = Path(os.environ.get("JAVA8_HOME", "/usr/lib/jvm/java-8-openjdk-amd64"))
JAVA = Path(os.environ.get("JAVA_HOME", "/usr/lib/jvm/java-21-openjdk-amd64"))

MAVEN = "https://repo1.maven.org/maven2/"
CHAQUOPY, PYTHON = "17.2.0", "3.11.17-0"
ANDROID = "14-robolectric-10818077"  # Java kodi shu Android versiyasiga qarab tekshiriladi
ANDROID_OLD = "9-robolectric-4913185-2"  # Retrolambda Java 8 da ishlaydi va yangi versiyani o‘qiy olmaydi
# Chaquopy ishga tushayotgan paytda kerak bo‘ladigan modullar (PythonTasks.kt, BOOTSTRAP_NATIVE_STDLIB)
BOOTSTRAP = ("_bz2.*", "_ctypes.*", "_datetime.*", "_lzma.*", "_random.*", "_sha512.*", "_struct.*", "binascii.*", "math.*", "mmap.*", "zlib.*")


def run(*command: object) -> None:
    subprocess.run([str(part) for part in command], check=True)


def maven(path: str) -> Path:
    file = CACHE / path.rsplit("/", 1)[1]
    if not file.exists():
        print("Yuklanmoqda:", file.name)
        part = file.with_suffix(".part")
        for wait in (15, 30, 60, 120, 0):  # Maven Central ba’zan “429 Too Many Requests” deydi
            try:
                with urllib.request.urlopen(MAVEN + path) as source, part.open("wb") as target:
                    shutil.copyfileobj(source, target)
                break
            except OSError as error:
                if not wait:
                    raise
                print(f"{error}. {wait} soniyadan keyin qayta uriniladi.", flush=True)
                time.sleep(wait)
        part.rename(file)
    return file


def chaquopy(name: str, suffix: str) -> Path:
    return maven(f"com/chaquo/python/runtime/{name}/{CHAQUOPY}/{name}-{CHAQUOPY}{suffix}")


def python_target(kind: str) -> Path:
    return maven(f"com/chaquo/python/target/{PYTHON}/target-{PYTHON}-{kind}.zip")


def android(version: str) -> Path:
    return maven(f"org/robolectric/android-all/{version}/android-all-{version}.jar")


def pack(folder: Path, target: Path) -> None:
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(folder.rglob("*")):
            name = path.relative_to(folder).as_posix() + ("/" if path.is_dir() else "")
            archive.writestr(zipfile.ZipInfo(name, (1980, 2, 1, 0, 0, 0)), b"" if path.is_dir() else path.read_bytes(), zipfile.ZIP_DEFLATED)


def compile_python(folder: Path) -> None:
    """Har bir .py o‘rniga .pyc qoladi: ilova tezroq ochiladi."""
    for source in sorted(folder.rglob("*.py")):
        py_compile.compile(str(source), str(source) + "c", dfile=source.name, doraise=True)
        source.unlink()


# --- bosqichlar ------------------------------------------------------------------------
def python_assets(assets: Path) -> None:
    target = assets / "chaquopy"
    target.mkdir(parents=True)
    app = BUILD / "python-app"
    shutil.copytree(MAIN / "python", app, ignore=shutil.ignore_patterns("__pycache__"))
    compile_python(app)
    pack(app, target / "app.imy")

    libraries = BUILD / "python-libraries"
    run(sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--target", libraries, "--platform", "any",
        "--implementation", "py", "--abi", "none", "--python-version", "3.11", "--only-binary=:all:", "--no-compile", *REQUIREMENTS)
    shutil.rmtree(libraries / "bin", ignore_errors=True)
    compile_python(libraries)
    pack(libraries, target / "requirements-common.imy")

    shutil.copy(chaquopy("bootstrap", "-3.11.imy"), target / "bootstrap.imy")
    shutil.copy(python_target("stdlib-pyc"), target / "stdlib-common.imy")
    with zipfile.ZipFile(maven(f"com/chaquo/python/gradle/{CHAQUOPY}/gradle-{CHAQUOPY}.jar")) as plugin:
        (target / "cacert.pem").write_bytes(plugin.read("com/chaquo/python/cacert.pem"))
    for abi in ABIS:
        modules, first = BUILD / f"stdlib-{abi}", target / "bootstrap-native" / abi
        modules.mkdir()
        (first / "java").mkdir(parents=True)
        with zipfile.ZipFile(python_target(abi)) as archive:
            for name in archive.namelist():
                if not name.startswith("lib-dynload/") or name.endswith("/"):
                    continue
                short = name.rsplit("/", 1)[1]
                (first if any(fnmatch(short, one) for one in BOOTSTRAP) else modules).joinpath(short).write_bytes(archive.read(name))
        pack(modules, target / f"stdlib-{abi}.imy")
        shutil.copy(chaquopy("chaquopy", f"-3.11-{abi}.so"), first / "java/chaquopy.so")

    hashes = {path.relative_to(target).as_posix(): hashlib.sha1(path.read_bytes()).hexdigest() for path in sorted(target.rglob("*")) if path.is_file()}
    (target / "build.json").write_text(json.dumps({"python_version": "3.11", "assets": hashes, "extract_packages": []}, indent=4))


def native_libraries(stage: Path) -> None:
    for abi in ABIS:
        folder = stage / "lib" / abi
        folder.mkdir(parents=True)
        with zipfile.ZipFile(python_target(abi)) as archive:
            for name in archive.namelist():
                if name.startswith("jniLibs/") and name.endswith(".so"):
                    folder.joinpath(name.rsplit("/", 1)[1]).write_bytes(archive.read(name))
        shutil.copy(chaquopy("libchaquopy_java", f"-3.11-{abi}.so"), folder / "libchaquopy_java.so")


def java_code(stage: Path) -> None:
    runtime = chaquopy("chaquopy_java", ".jar")
    platform, old_platform = android(ANDROID), android(ANDROID_OLD)
    classes, plain, stubs = BUILD / "classes", BUILD / "classes-plain", BUILD / "generated"
    classes.mkdir()
    run("aapt", "package", "-f", "-m", "-J", stubs, "-M", MAIN / "AndroidManifest.xml", "-S", MAIN / "res", "-I", platform)
    sources = [*sorted((MAIN / "java").rglob("*.java")), *sorted(stubs.rglob("*.java"))]
    run(JAVA / "bin/javac", "-nowarn", "-Xlint:-options", "-encoding", "UTF-8", "-source", "8", "-target", "8", "-cp", f"{platform}:{runtime}", "-d", classes, *sources)
    retrolambda = maven("net/orfjackal/retrolambda/retrolambda/2.5.7/retrolambda-2.5.7.jar")
    run(JAVA8 / "bin/java", f"-Dretrolambda.inputDir={classes}", f"-Dretrolambda.outputDir={plain}", "-Dretrolambda.bytecodeVersion=51",
        f"-Dretrolambda.classpath={classes}:{old_platform}:{runtime}", f"-javaagent:{retrolambda}", "-jar", retrolambda)
    run("dalvik-exchange", "--dex", f"--min-sdk-version={MIN_SDK}", f"--output={stage / 'classes.dex'}", plain, runtime)


def package(stage: Path, target: Path) -> None:
    raw, aligned = BUILD / "raw.apk", BUILD / "aligned.apk"
    run("aapt", "package", "-f", "-M", MAIN / "AndroidManifest.xml", "-S", MAIN / "res", "-A", stage / "assets", "-I", android(ANDROID), "-0", "imy",
        "--min-sdk-version", MIN_SDK, "--target-sdk-version", TARGET_SDK, "--version-code", VERSION_CODE, "--version-name", VERSION_NAME, "-F", raw)
    with zipfile.ZipFile(raw, "a", zipfile.ZIP_DEFLATED) as archive:
        archive.write(stage / "classes.dex", "classes.dex")
        for library in sorted((stage / "lib").rglob("*.so")):
            archive.write(library, library.relative_to(stage).as_posix())
    run("zipalign", "-f", "4", raw, aligned)
    run("apksigner", "sign", "--ks", os.environ["IMZO_FAYL"], "--ks-key-alias", ALIAS, "--ks-pass", "env:IMZO_PAROL",
        "--v4-signing-enabled", "false", "--min-sdk-version", MIN_SDK, "--out", target, aligned)
    shown = subprocess.run(["apksigner", "verify", "--print-certs", str(target)], check=True, capture_output=True, text=True).stdout
    if CERTIFICATE not in shown:
        target.unlink()
        sys.exit("Imzo boshqa: bu APK telefondagi ilovaning ustiga o‘rnatilmaydi. imzo/ papkasidagi kalit asl nusxa ekanini tekshiring.")


def signing_key() -> None:
    """Kalit IMZO_FAYL va IMZO_PAROL dan yoki imzo/ papkasidan olinadi."""
    local = ROOT / "imzo/imzo.properties"
    if local.is_file() and not os.environ.get("IMZO_FAYL"):
        saved = dict(line.split("=", 1) for line in local.read_text().split())
        os.environ["IMZO_FAYL"], os.environ["IMZO_PAROL"] = str(local.with_name(saved["file"])), saved["password"]
    if not Path(os.environ.get("IMZO_FAYL") or "yo‘q").is_file() or not os.environ.get("IMZO_PAROL"):
        sys.exit("Imzo kaliti topilmadi: IMZO_FAYL va IMZO_PAROL ni bering. Kalitni ilova egasidan so‘rang. Yangi kalit yasamang: telefondagi ilova yangilanmay qoladi.")


def main() -> None:
    if sys.version_info[:2] != (3, 11):
        sys.exit("Python 3.11 kerak: telefon ichidagi Python ham shu versiya.")
    signing_key()
    CACHE.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(BUILD, ignore_errors=True)
    stage = BUILD / "stage"
    shutil.copytree(MAIN / "assets", stage / "assets")
    (BUILD / "generated").mkdir()
    python_assets(stage / "assets")
    native_libraries(stage)
    java_code(stage)
    DIST.mkdir(exist_ok=True)
    target = DIST / f"DeutschMaster_AI_{VERSION_NAME}.apk"
    package(stage, target)
    print("Tayyor:", target, f"{target.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
