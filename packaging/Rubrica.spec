from pathlib import Path


# SPECPATH è la directory che contiene questo file:
# Rubrica/packaging. Il suo parent è la cartella principale.
PROJECT_ROOT = Path(SPECPATH).resolve().parent
MAIN_FILE = PROJECT_ROOT / "main.py"
RESOURCES = PROJECT_ROOT / "rubrica" / "resources"
FONTS = RESOURCES / "fonts"

if not MAIN_FILE.is_file():
    raise RuntimeError(
        "main.py non trovato. Salvare lo spec in packaging/Rubrica.spec."
    )

if not FONTS.is_dir():
    raise RuntimeError(
        "Cartella rubrica/resources/fonts non trovata. "
        "Verificare le risorse prima della build."
    )

analysis = Analysis(
    [str(MAIN_FILE)],
    pathex=[str(PROJECT_ROOT)],
    binaries=[],
    datas=[
        (str(RESOURCES), "rubrica/resources"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

python_archive = PYZ(analysis.pure)

executable = EXE(
    python_archive,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="Rubrica",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)

distribution = COLLECT(
    executable,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    name="Rubrica",
)