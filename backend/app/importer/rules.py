"""Interpretacja tekstu cennika: kolory, opcje, reguły wyceny.

Każda reguła jest wyprowadzona z konkretnego zdania dokumentu (zachowujemy tekst źródłowy).
Jeżeli dokument czegoś nie określa – generujemy Issue zamiast zgadywać.
"""
from __future__ import annotations

import re
from typing import Optional

from .grid_parser import parse_number, slugify
from .schema import Choice, Issue, Option, Product, Rule, Severity, SourceRef, Surcharge, Variant

_KEEP_UPPER = re.compile(r"^(RAL|PCV|ALU|SLIM|SOLID|VELIA|PYŁEK|F|Z)$")


def nice_case(text: str) -> str:
    """'ZŁOTY DĄB' -> 'Złoty dąb', 'czarny (ral 8022)' -> 'Czarny (RAL 8022)'."""
    s = re.sub(r"\s+", " ", text.strip()).lower()
    s = re.sub(r"\b(ral|pcv|alu|slim|solid|velia|pyłek)\b", lambda m: m.group(0).upper(), s)
    return s[:1].upper() + s[1:]


def title_case_name(title: str) -> str:
    parts = re.split(r"\s+[–-]\s+", title, maxsplit=1)
    head = nice_case(parts[0])
    if len(parts) > 1:
        tail = re.sub(r"(?<!\w)(alu|pyłek|solid|slim)(?!\w)", lambda m: m.group(0).upper(), parts[1].lower())
        return f"{head} – {tail}"
    return head


def _split_colors(text: str) -> list[str]:
    items = []
    depth = 0
    cur = ""
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            items.append(cur)
            cur = ""
        else:
            cur += ch
    items.append(cur)
    return [nice_case(i.strip().rstrip(".")) for i in items if i.strip()]


def _adjective_base(word: str) -> str:
    w = word.lower()
    for end, rep in (("ym", "y"), ("im", "i"), ("ą", "a")):
        if w.endswith(end):
            return w[: -len(end)] + rep
    return w


def _stem(color: str) -> str:
    return re.sub(r"[^a-ząćęłńóśźż]", "", color.lower())[:4]


def apply_rules(product: Product, info: list[tuple[str, SourceRef]], notes: list[tuple[str, SourceRef]], issues: list[Issue]) -> None:
    variants = product.variants
    pc = product.code

    # ---------------------------------------------------------------- kolory z linii "KLUCZ: lista"
    for text, src in info:
        m = re.match(r"^([A-ZĄĆĘŁŃÓŚŹŻa-ząćęłńóśźż ]+):\s*(.+)$", text)
        if not m:
            continue
        key = slugify(m.group(1))
        for v in variants:
            if v.code == key:
                v.colors = _split_colors(m.group(2))

    # ---------------------------------------------------------------- kolory z uwag "dostępna w kolorach:"
    all_tokens = [set(slugify(v.label).split("_")) for v in variants]
    common = set.intersection(*all_tokens) if all_tokens else set()
    product_level_colors: list[str] = []
    for text, src in notes:
        m = re.search(r"^(?P<subj>.*?)dostępn[aey]\s+w\s+kolor(?:ach|ze)\s*:?\s*(?P<list>.+)$", text, re.I)
        if not m:
            continue
        subj_tokens = set(slugify(m.group("subj")).split("_"))
        raw_list = m.group("list")
        colors = _split_colors(raw_list) if "," in raw_list else [nice_case(_adjective_base(raw_list.strip(" .")))]
        if re.match(r"^prowadnic", m.group("subj").strip(), re.I):
            continue  # kolory akcesoriów (np. prowadnic) – zapisane w uwagach
        target: Optional[Variant] = None
        if len(variants) == 1:
            target = variants[0]
        else:
            for v, toks in zip(variants, all_tokens):
                distinct = toks - common
                if distinct and distinct & subj_tokens:
                    target = v
            if target is None:
                bases = [v for v, toks in zip(variants, all_tokens) if not (toks - common)]
                if len(bases) == 1:
                    target = bases[0]
        if target is not None and not target.colors:
            target.colors = colors
        else:
            product_level_colors.extend(colors)

    # warianty nazwane kolorami (np. "BIAŁA / BRĄZ", "ANTRACYT")
    for v in variants:
        if not v.colors:
            parts = [p.strip() for p in re.split(r"/", v.label) if p.strip()]
            if parts and all(re.match(r"^[A-ZĄĆĘŁŃÓŚŹŻ]+$", p) for p in parts) and v.code not in ("cena", "mosk", "drzwi"):
                v.colors = [nice_case(p) for p in parts]
                listed = {_stem(c) for c in product_level_colors}
                if product_level_colors and any(_stem(c) not in listed for c in v.colors):
                    issues.append(Issue(
                        Severity.WARNING,
                        f"Wariant tabeli '{v.label}' nie występuje w opisie kolorów produktu "
                        f"({', '.join(product_level_colors)}). Potwierdź dostępność koloru.",
                        pc, product.page, f"variant={v.code}",
                    ))
            if not v.colors:
                issues.append(Issue(Severity.WARNING, f"Brak listy kolorów dla wariantu '{v.label}' – uzupełnij ręcznie.", pc, product.page, f"variant={v.code}"))

    # ---------------------------------------------------------------- dopłata procentowa za kolor
    for text, src in info:
        m = re.search(r"KOLOR\s+([A-ZĄĆĘŁŃÓŚŹŻa-ząćęłńóśźż]+)\s*\+\s*(\d+(?:,\d+)?)\s*%", text, re.I)
        if m:
            color = nice_case(m.group(1))
            pct = parse_number(m.group(2))
            product.surcharges.append(Surcharge(
                code=f"kolor_{slugify(color)}", name=f"Kolor {color.lower()} (+{pct}%)", amount=str(pct),
                unit="procent", kind="kolor_procent", applies_to_color=color, source_text=text, source=src,
                discountable=True,
            ))
            if len(variants) == 1 and color not in variants[0].colors:
                variants[0].colors.append(color)
            issues.append(Issue(Severity.INFO, f"Dopłata +{pct}% za kolor {color.lower()} liczona od ceny z tabeli wariantu '{variants[0].label}' (jedyny wiersz tabeli).", pc, product.page))

    # ---------------------------------------------------------------- haczyki
    for text, src in info:
        m = re.match(r"^Wielkość haczyków:\s*(.+)$", text, re.I)
        if not m:
            continue
        body = m.group(1)
        parts = re.split(r"\bLUB\b", body, flags=re.I)
        choices: list[Choice] = []
        unit = "mm" if "mm" in parts[0] else ""
        for n in re.findall(r"\d+", parts[0]):
            choices.append(Choice(code=f"haczyk_{n}", label=f"Haczyk {n} {unit}".strip()))
        for extra in parts[1:]:
            default = "standard" in extra.lower()
            label = nice_case(re.sub(r"\(\s*standard\s*\)", "", extra, flags=re.I).strip())
            choices.append(Choice(code=slugify(label), label=label + (" (standard)" if default else ""), is_default=default))
        product.options.append(Option(code="haczyki", label="Rodzaj haczyka", choices=choices, required=True, source=src))

    # ---------------------------------------------------------------- prowadnice
    std = alt = None
    for text, src in notes:
        m1 = re.search(r"w standardzie stosowane prowadnice typu\s+([A-Z])", text, re.I)
        if m1:
            std = (m1.group(1).upper(), src)
        m2 = re.search(r"^Prowadnice\s+([A-Z])\s+dostępne", text, re.I)
        if m2:
            alt = (m2.group(1).upper(), src)
    if std:
        choices = [Choice(code=f"prowadnica_{std[0].lower()}", label=f"Prowadnica typu {std[0]} (standard)", is_default=True)]
        if alt and alt[0] != std[0]:
            priced = [s for s in product.surcharges if re.search(rf"prowadnic\w*\s+(typu\s+)?{alt[0]}\b", s.name, re.I)]
            reason = None if priced else f"Cennik nie podaje ceny/dopłaty za prowadnicę typu {alt[0]} – wymaga uzupełnienia."
            choices.append(Choice(code=f"prowadnica_{alt[0].lower()}", label=f"Prowadnica typu {alt[0]}",
                                  surcharge_code=priced[0].code if priced else None, blocked_reason=reason))
            if reason:
                issues.append(Issue(Severity.WARNING, reason, pc, product.page, "option=prowadnica"))
        product.options.append(Option(code="prowadnica", label="Typ prowadnicy", choices=choices, required=True, source=std[1]))

    # ---------------------------------------------------------------- reguły z uwag
    has_rounding = False
    for text, src in notes:
        low = text.lower()
        if "wymiarach pośrednich" in low and "większego" in low:
            product.rules.append(Rule("zaokraglenie_w_gore", text, {}, src))
            has_rounding = True
        m = re.search(r"VAT\s*(\d+)\s*%", text, re.I)
        if m and "zawiera" in low:
            product.rules.append(Rule("cena_brutto", text, {"vat": m.group(1)}, src))
        if "zakreskowane" in low:
            product.rules.append(Rule("wymiary_zakreskowane", text, {}, src))
        m = re.search(r"(\d+)\s*cm i powyżej", text, re.I)
        if m:
            product.rules.append(Rule("ostrzezenie_od_wymiaru", text, {"prog_mm": int(m.group(1)) * 10}, src))
        if "rabat handlowy" in low:
            product.rules.append(Rule("rabat_handlowy", text, {}, src))
        m = re.search(r"do wymiaru wnęki standardowo dodajemy\s*(\d+)\s*mm", text, re.I)
        if m:
            product.rules.append(Rule("dodatek_do_wneki", text, {"mm": int(m.group(1))}, src))
        if "należy podać" in low:
            product.rules.append(Rule("wymiar_zamowienia", text, {}, src))
        if "tolerancji" in low:
            product.rules.append(Rule("tolerancja", text, {}, src))

    if not has_rounding:
        issues.append(Issue(Severity.BLOCKING, "Brak zasady wyceny wymiarów pośrednich – kalkulator nie wyceni wymiarów spoza siatki.", pc, product.page))
