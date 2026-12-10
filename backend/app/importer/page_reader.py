"""Warstwa odczytu strony PDF: słowa z pozycjami + elementy graficzne.

Strategia:
1. Jeśli strona ma warstwę tekstową -> pdfplumber (dokładne pozycje, krój pisma).
2. Jeśli nie (skan) -> OCR Tesseract (język polski), pozycje przeliczone na punkty PDF.
Wynik jest wspólny dla obu ścieżek, więc parser tabel nie zależy od źródła.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Optional

log = logging.getLogger(__name__)

MIN_TEXT_CHARS = 25  # poniżej tej liczby znaków stronę traktujemy jako skan


@dataclass
class Word:
    text: str
    x0: float
    x1: float
    top: float
    bottom: float
    bold: bool = False
    size: float = 0.0
    conf: float = 100.0  # pewność OCR (100 dla warstwy tekstowej)

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.top + self.bottom) / 2


@dataclass
class Shape:
    """Element graficzny (linia/krzywa) – używany m.in. do wykrywania kreskowania."""
    x0: float
    x1: float
    top: float
    bottom: float

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.bottom - self.top

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.top + self.bottom) / 2


@dataclass
class PageContent:
    number: int  # numer strony od 1
    width: float
    height: float
    method: str  # "text" | "ocr"
    words: list[Word] = field(default_factory=list)
    diagonals: list[Shape] = field(default_factory=list)
    message: str = ""
    reocr: Optional[object] = None  # callable(x0, top, x1, bottom) -> str, tylko dla OCR


def _is_bold(fontname: str) -> bool:
    return bool(re.search(r"bold|black|heavy|semibold", fontname or "", re.I))


def read_page(pdf_page, number: int, ocr_lang: str = "pol", force_ocr: bool = False) -> PageContent:
    width, height = float(pdf_page.width), float(pdf_page.height)
    chars = pdf_page.chars
    if chars and len(chars) >= MIN_TEXT_CHARS and not force_ocr:
        words = [
            Word(
                text=w["text"],
                x0=float(w["x0"]),
                x1=float(w["x1"]),
                top=float(w["top"]),
                bottom=float(w["bottom"]),
                bold=_is_bold(w.get("fontname", "")),
                size=float(w.get("size", 0) or 0),
            )
            for w in pdf_page.extract_words(extra_attrs=["fontname", "size"], keep_blank_chars=False)
        ]
        return PageContent(number, width, height, "text", words, _diagonals(pdf_page))
    return _ocr_page(pdf_page, number, width, height, ocr_lang)


def _diagonals(pdf_page) -> list[Shape]:
    """Ukośne odcinki (kreskowanie komórek). W PDF mogą być zapisane jako lines lub curves."""
    out: list[Shape] = []
    for obj in list(pdf_page.lines) + list(pdf_page.curves):
        x0, x1 = float(obj["x0"]), float(obj["x1"])
        top, bottom = float(obj["top"]), float(obj["bottom"])
        if (x1 - x0) > 4 and (bottom - top) > 4:
            pts = obj.get("pts") or []
            # odcinek ukośny: punkty skrajne w przeciwległych narożnikach bboxa
            if len(pts) >= 2 or obj.get("object_type") == "line":
                out.append(Shape(x0, x1, top, bottom))
    return out


def _ocr_page(pdf_page, number: int, width: float, height: float, lang: str) -> PageContent:
    try:
        import pytesseract
        from pytesseract import Output
    except ImportError:  # pragma: no cover - zależność opcjonalna
        return PageContent(number, width, height, "ocr", message="Brak modułu pytesseract – OCR niedostępny")

    dpi = 300
    try:
        image = pdf_page.to_image(resolution=dpi).original
    except Exception as exc:  # pragma: no cover
        return PageContent(number, width, height, "ocr", message=f"Nie udało się zrenderować strony: {exc}")

    try:
        prepared = _prepare_for_ocr(image)
        data = pytesseract.image_to_data(prepared, lang=lang, output_type=Output.DICT, config="--psm 11")
    except Exception as exc:
        log.warning("OCR nieudany na stronie %s: %s", number, exc)
        hint = ""
        if "tesseract" in str(exc).lower() and ("not installed" in str(exc).lower() or "path" in str(exc).lower()):
            hint = " Zainstaluj Tesseract OCR z językiem polskim (instrukcja w README) lub ustaw TESSERACT_CMD w pliku .env."
        return PageContent(number, width, height, "ocr", message=f"OCR nieudany: {exc}.{hint}")

    scale = 72.0 / dpi
    words: list[Word] = []
    for i, text in enumerate(data["text"]):
        text = (text or "").strip()
        if not text:
            continue
        if re.fullmatch(r"[|_\-—]+", text):
            continue  # pozostałości linii tabeli
        # OCR często myli przecinek dziesiętny z kropką ("0.9" -> "0,9")
        if re.fullmatch(r"\d+\.\d{1,2}", text):
            text = text.replace(".", ",")
        conf = float(data["conf"][i]) if str(data["conf"][i]) not in ("", "-1") else 0.0
        x, y, w, h = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
        words.append(Word(text, x * scale, (x + w) * scale, y * scale, (y + h) * scale, size=h * scale, conf=conf))
    msg = "Strona bez warstwy tekstowej – odczyt OCR (Tesseract). Wszystkie wartości wymagają weryfikacji."
    page = PageContent(number, width, height, "ocr", words, [], msg)

    def reocr(x0: float, top: float, x1: float, bottom: float) -> str:
        """Celowany, ponowny odczyt fragmentu strony (tylko cyfry i przecinek)."""
        pad = 2
        box = (max(0, int((x0 - pad) / scale)), max(0, int((top - pad) / scale)),
               int((x1 + pad) / scale), int((bottom + pad) / scale))
        crop = prepared[box[1]:box[3], box[0]:box[2]] if hasattr(prepared, "shape") else image.crop(box)
        try:
            txt = pytesseract.image_to_string(crop, config="--psm 7 -c tessedit_char_whitelist=0123456789,.")
        except Exception:
            return ""
        return txt.strip().replace(".", ",")

    page.reocr = reocr  # type: ignore[attr-defined]
    return page


def _prepare_for_ocr(image):
    """Binaryzacja + usunięcie linii tabeli (znacząco poprawia OCR liczb w komórkach)."""
    try:
        import cv2
        import numpy as np
    except ImportError:  # pragma: no cover
        return image
    gray = np.array(image.convert("L"))
    _, bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    horiz = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (60, 1)))
    vert = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, 60)))
    clean = cv2.bitwise_and(bw, cv2.bitwise_not(cv2.bitwise_or(horiz, vert)))
    # kreskowanie komórek (ukośne odcinki) przecina cyfry – usuwamy długie ukośne linie
    segs = cv2.HoughLinesP(clean, 1, np.pi / 180, threshold=60, minLineLength=70, maxLineGap=4)
    if segs is not None:
        for x1, y1, x2, y2 in segs.reshape(-1, 4):
            dx, dy = abs(x2 - x1), abs(y2 - y1)
            if dx > 20 and dy > 10 and 0.08 < dy / dx < 0.9:
                cv2.line(clean, (int(x1), int(y1)), (int(x2), int(y2)), 0, 3)
    return 255 - clean


# ---------------------------------------------------------------- grupowanie w linie

@dataclass
class Line:
    words: list[Word]

    @property
    def top(self) -> float:
        return min(w.top for w in self.words)

    @property
    def bottom(self) -> float:
        return max(w.bottom for w in self.words)

    @property
    def cy(self) -> float:
        return (self.top + self.bottom) / 2

    @property
    def x0(self) -> float:
        return min(w.x0 for w in self.words)

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)

    @property
    def size(self) -> float:
        return max((w.size for w in self.words), default=0)

    @property
    def bold(self) -> bool:
        return all(w.bold for w in self.words)


def group_lines(words: list[Word], tolerance: float = 3.0) -> list[Line]:
    lines: list[list[Word]] = []
    for w in sorted(words, key=lambda w: (round(w.cy, 1), w.x0)):
        for line in lines:
            ref = sum(x.cy for x in line) / len(line)
            if abs(ref - w.cy) <= tolerance:
                line.append(w)
                break
        else:
            lines.append([w])
    result = [Line(sorted(ws, key=lambda w: w.x0)) for ws in lines]
    return sorted(result, key=lambda l: l.cy)


def split_segments(line: Line, gap: float = 25.0) -> list[Line]:
    """Dzieli linię na segmenty oddzielone dużą przerwą (np. tekst + podpis rysunku)."""
    segs: list[list[Word]] = [[line.words[0]]]
    for prev, cur in zip(line.words, line.words[1:]):
        if cur.x0 - prev.x1 > gap:
            segs.append([cur])
        else:
            segs[-1].append(cur)
    return [Line(s) for s in segs]
