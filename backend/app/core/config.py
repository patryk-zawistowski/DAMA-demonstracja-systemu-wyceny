"""Konfiguracja aplikacji (zmienne środowiskowe lub plik .env w katalogu głównym projektu)."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "DAMA | SYSTEM WYCEN MOSKITIER"
APP_VERSION = "0.3.2-demo"


def _bundle_dir() -> Path:
    """Katalog z zasobami tylko do odczytu (w wersji EXE: rozpakowany pakiet PyInstaller)."""
    return Path(getattr(sys, "_MEIPASS", _project_root()))


def _default_tesseract() -> str | None:
    for p in (r"C:\Program Files\Tesseract-OCR\tesseract.exe", r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"):
        if Path(p).exists():
            return p
    return None


def _project_root() -> Path:
    if getattr(sys, "frozen", False):  # wersja EXE (PyInstaller)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]


def _load_env_file(root: Path) -> None:
    env = root / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"'))


@dataclass(frozen=True)
class Settings:
    root: Path
    data_dir: Path
    db_path: Path
    uploads_dir: Path
    branding_dir: Path
    frontend_dist: Path
    host: str
    port: int
    ocr_lang: str
    tesseract_cmd: str | None
    max_upload_mb: int


def load_settings() -> Settings:
    root = _project_root()
    _load_env_file(root)
    data_dir = Path(os.environ.get("DAMA_DATA_DIR", root / "data")).resolve()
    s = Settings(
        root=root,
        data_dir=data_dir,
        db_path=Path(os.environ.get("DAMA_DB_PATH", data_dir / "dama.sqlite3")),
        uploads_dir=data_dir / "uploads",
        branding_dir=data_dir / "branding",
        frontend_dist=Path(os.environ.get("DAMA_FRONTEND_DIST", _bundle_dir() / "frontend" / "dist")),
        host=os.environ.get("DAMA_HOST", "127.0.0.1"),
        port=int(os.environ.get("DAMA_PORT", "8000")),
        ocr_lang=os.environ.get("DAMA_OCR_LANG", "pol"),
        tesseract_cmd=os.environ.get("TESSERACT_CMD") or (_default_tesseract() if os.name == "nt" else None),
        max_upload_mb=int(os.environ.get("DAMA_MAX_UPLOAD_MB", "50")),
    )
    for d in (s.data_dir, s.uploads_dir, s.branding_dir):
        d.mkdir(parents=True, exist_ok=True)
    if s.tesseract_cmd:
        try:
            import pytesseract
            pytesseract.pytesseract.tesseract_cmd = s.tesseract_cmd
        except ImportError:  # pragma: no cover
            pass
    return s
