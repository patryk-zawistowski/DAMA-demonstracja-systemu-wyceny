-- DAMA | System wycen moskitier – schemat początkowy
-- Zgodny z SQLite; typy dobrane tak, by migracja do PostgreSQL wymagała jedynie
-- zamiany INTEGER PRIMARY KEY AUTOINCREMENT -> BIGSERIAL i TEXT(json) -> JSONB.
-- Kwoty przechowujemy jako TEXT (dokładna reprezentacja dziesiętna, bez float).

CREATE TABLE price_list (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    file_name     TEXT NOT NULL,
    file_path     TEXT NOT NULL,
    file_hash     TEXT NOT NULL,
    page_count    INTEGER NOT NULL DEFAULT 0,
    version       INTEGER NOT NULL DEFAULT 1,
    parent_id     INTEGER REFERENCES price_list(id),
    status        TEXT NOT NULL DEFAULT 'robocza',      -- robocza | zatwierdzony | nieaktywny
    analysis_status TEXT NOT NULL DEFAULT 'odczytano',  -- odczytano | wymaga_weryfikacji | blad_odczytu | zatwierdzono
    import_report TEXT NOT NULL DEFAULT '{}',            -- json: raport stron
    imported_at   TEXT NOT NULL,
    imported_by   TEXT NOT NULL DEFAULT 'system',
    approved_at   TEXT,
    approved_by   TEXT
);

CREATE TABLE product (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    price_list_id INTEGER NOT NULL REFERENCES price_list(id) ON DELETE CASCADE,
    code          TEXT NOT NULL,
    name          TEXT NOT NULL,
    family        TEXT NOT NULL,
    model_label   TEXT NOT NULL,
    category      TEXT NOT NULL DEFAULT 'moskitiery',
    pricing_method TEXT NOT NULL DEFAULT 'tabela_szer_wys',
    page          INTEGER NOT NULL,
    unit          TEXT NOT NULL DEFAULT 'm',
    width_axis    TEXT NOT NULL,    -- json lista wartości (string dziesiętny, metry)
    height_axis   TEXT NOT NULL,
    axis_orientation TEXT NOT NULL,
    notes         TEXT NOT NULL DEFAULT '[]',
    info_lines    TEXT NOT NULL DEFAULT '[]',
    captions      TEXT NOT NULL DEFAULT '[]',
    sort_order    INTEGER NOT NULL DEFAULT 0,
    UNIQUE (price_list_id, code)
);

CREATE TABLE price_variant (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES product(id) ON DELETE CASCADE,
    code       TEXT NOT NULL,
    label      TEXT NOT NULL,
    colors     TEXT NOT NULL DEFAULT '[]',
    sort_order INTEGER NOT NULL DEFAULT 0,
    UNIQUE (product_id, code)
);

CREATE TABLE price_cell (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    variant_id INTEGER NOT NULL REFERENCES price_variant(id) ON DELETE CASCADE,
    row_idx    INTEGER NOT NULL,
    col_idx    INTEGER NOT NULL,
    amount     TEXT,                  -- NULL = brak ceny / błąd odczytu
    original_amount TEXT,             -- wartość odczytana z PDF (przed korektą)
    raw        TEXT,
    hatched    INTEGER NOT NULL DEFAULT 0,
    status     TEXT NOT NULL,         -- odczytano | wymaga_weryfikacji | zatwierdzono | blad_odczytu
    note       TEXT,
    page       INTEGER,
    bbox       TEXT,
    method     TEXT,
    UNIQUE (variant_id, row_idx, col_idx)
);

CREATE TABLE surcharge (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id  INTEGER NOT NULL REFERENCES product(id) ON DELETE CASCADE,
    code        TEXT NOT NULL,
    name        TEXT NOT NULL,
    amount      TEXT,
    original_amount TEXT,
    unit        TEXT NOT NULL,
    kind        TEXT NOT NULL,
    discountable INTEGER,           -- NULL = dokument nie określa
    applies_to_color TEXT,
    amount_is_minimum INTEGER NOT NULL DEFAULT 0,
    status      TEXT NOT NULL,
    source_text TEXT NOT NULL DEFAULT '',
    page        INTEGER,
    UNIQUE (product_id, code)
);

CREATE TABLE product_option (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES product(id) ON DELETE CASCADE,
    code       TEXT NOT NULL,
    label      TEXT NOT NULL,
    required   INTEGER NOT NULL DEFAULT 0,
    choices    TEXT NOT NULL,      -- json
    page       INTEGER,
    UNIQUE (product_id, code)
);

CREATE TABLE pricing_rule (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES product(id) ON DELETE CASCADE,
    code       TEXT NOT NULL,
    text       TEXT NOT NULL,
    params     TEXT NOT NULL DEFAULT '{}',
    origin     TEXT NOT NULL DEFAULT 'pdf',   -- pdf | recznie
    page       INTEGER,
    UNIQUE (product_id, code)
);

CREATE TABLE import_issue (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    price_list_id INTEGER NOT NULL REFERENCES price_list(id) ON DELETE CASCADE,
    product_id    INTEGER REFERENCES product(id) ON DELETE CASCADE,
    severity      TEXT NOT NULL,      -- info | ostrzezenie | blokujace
    message       TEXT NOT NULL,
    page          INTEGER,
    ref           TEXT,
    status        TEXT NOT NULL DEFAULT 'otwarte',  -- otwarte | zaakceptowane | rozwiazane
    comment       TEXT,
    resolved_by   TEXT,
    resolved_at   TEXT
);

CREATE TABLE quote (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    number      TEXT NOT NULL UNIQUE,
    created_at  TEXT NOT NULL,
    created_by  TEXT NOT NULL DEFAULT 'demo',
    customer    TEXT,
    note        TEXT,
    status      TEXT NOT NULL,        -- ok | ostrzezenie | do_weryfikacji
    total       TEXT,
    net         TEXT,
    vat         TEXT,
    engine_version TEXT NOT NULL,
    snapshot    TEXT NOT NULL         -- json: pełny wynik obliczeń (odtwarzalność)
);

CREATE TABLE quote_item (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    quote_id      INTEGER NOT NULL REFERENCES quote(id) ON DELETE CASCADE,
    position      INTEGER NOT NULL,
    product_id    INTEGER NOT NULL REFERENCES product(id),
    price_list_id INTEGER NOT NULL REFERENCES price_list(id),
    request       TEXT NOT NULL,      -- json: dane wejściowe
    result        TEXT NOT NULL,      -- json: wynik silnika
    line_total    TEXT
);

CREATE TABLE audit_log (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    at        TEXT NOT NULL,
    actor     TEXT NOT NULL,
    entity    TEXT NOT NULL,
    entity_id INTEGER,
    action    TEXT NOT NULL,
    details   TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX ix_product_pl ON product(price_list_id);
CREATE INDEX ix_variant_product ON price_variant(product_id);
CREATE INDEX ix_cell_variant ON price_cell(variant_id);
CREATE INDEX ix_issue_pl ON import_issue(price_list_id);
CREATE INDEX ix_quote_created ON quote(created_at);
