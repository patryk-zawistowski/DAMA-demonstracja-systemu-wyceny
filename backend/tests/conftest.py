from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.db.connection import Database  # noqa: E402

SAMPLE_PDF = ROOT / "data" / "samples" / "2026-MOSKITIERY.pdf"


@pytest.fixture(scope="session")
def sample_pdf() -> Path:
    if not SAMPLE_PDF.exists():
        pytest.skip("Brak przykładowego cennika data/samples/2026-MOSKITIERY.pdf")
    return SAMPLE_PDF


@pytest.fixture(scope="session")
def sample_import(sample_pdf):
    from app.importer.pdf_importer import import_pdf
    return import_pdf(sample_pdf)


@pytest.fixture
def db(tmp_path) -> Database:
    d = Database(tmp_path / "test.sqlite3")
    d.migrate()
    return d


@pytest.fixture
def uploads(tmp_path) -> Path:
    p = tmp_path / "uploads"
    p.mkdir()
    return p
