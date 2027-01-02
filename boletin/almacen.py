"""Almacén SQLite. Una fila por sentencia, idempotente por (fuente, rol)."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS sentencias (
    id           INTEGER PRIMARY KEY,
    fuente       TEXT NOT NULL,          -- '2ta', 'cs', ...
    rol          TEXT NOT NULL,          -- 'R-574-2025'
    materia      TEXT,                   -- sala / tipo de procedimiento
    caratulado   TEXT,                   -- partes
    descripcion  TEXT,                   -- texto crudo del listado
    region       TEXT,
    fecha_fallo  TEXT,                   -- ISO 8601
    resuelve     TEXT,                   -- 'rechaza' | 'acoge' | ... (lo publica el tribunal)
    resuelve_inf TEXT,                   -- deducido del PDF cuando el tribunal no lo publica
    url_pdf      TEXT,
    url_expediente TEXT,
    ruta_pdf     TEXT,                   -- copia local
    texto        TEXT,                   -- texto extraído del PDF
    estado_texto TEXT,                   -- ok | escaneado | ocr | ocr_fallido
    titular      TEXT,                   -- el resumen de una línea
    resumen      TEXT,                   -- párrafo
    destacada    INTEGER DEFAULT 0,      -- entra al boletín
    minero       INTEGER DEFAULT 0,      -- clasificador de boletin.minero
    puntaje_min  INTEGER DEFAULT 0,      -- cuántas señales mineras distintas
    normas       TEXT,                   -- leyes citadas, separadas por |
    articulos    TEXT,                   -- artículos más invocados
    submaterias  TEXT,                   -- sancionatorio / evaluación / ...
    corte_sup    TEXT,                   -- anexada · N Sala | citada | NULL
    redactor     TEXT,                   -- ministro/a que redactó (solo 3TA)
    competencia  TEXT,                   -- numeral del art. 17 Ley 20.600 (solo 3TA)
    video        TEXT,                   -- audiencia de alegatos (solo 3TA)
    url_noticia  TEXT,                   -- nota de prensa del fallo (solo 1TA)
    empresa      TEXT,                   -- grupo minero (boletin.faenas)
    mineral      TEXT,                   -- cobre|litio|... separados por |
    faena        TEXT,                   -- relaves|agua y salares|... separados por |
    proyecto     TEXT,                   -- nombre del proyecto evaluado
    comuna       TEXT,
    region_n     TEXT,                   -- región normalizada, para ordenar N-S
    decision     TEXT,                   -- sentencia|conciliacion|autorizacion|... (boletin.noticias)
    resultado    TEXT,                   -- resuelve en vocabulario cerrado (boletin.resultados)
    hitos        TEXT,                   -- JSON: las otras decisiones de la causa (solo 1TA)
    origen_texto TEXT,                   -- tribunal | propio: quién escribió titular y resumen
    visto_en     TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (fuente, rol)
);
CREATE INDEX IF NOT EXISTS idx_fecha ON sentencias (fecha_fallo DESC);
CREATE INDEX IF NOT EXISTS idx_minero_fecha ON sentencias (minero, fecha_fallo DESC);
CREATE INDEX IF NOT EXISTS idx_pend  ON sentencias (titular) WHERE titular IS NULL;
"""


# Columnas añadidas después de la primera versión: CREATE TABLE IF NOT EXISTS no
# las agrega a una base que ya existe, así que se suman a mano.
NUEVAS = ("url_noticia", "empresa", "mineral", "faena", "proyecto", "comuna", "region_n",
          "decision", "resultado", "hitos", "origen_texto")


def _migrar(con):
    tiene = {r[1] for r in con.execute("PRAGMA table_info(sentencias)")}
    for col in NUEVAS:
        if col not in tiene:
            con.execute(f"ALTER TABLE sentencias ADD COLUMN {col} TEXT")


@contextmanager
def abrir(ruta="boletin.db", timeout=30):
    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    # timeout: un paso largo (bajar, ocr) puede tener la base tomada.
    con = sqlite3.connect(ruta, timeout=timeout)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA temp_store=MEMORY")
    con.execute("PRAGMA cache_size=-16000")
    con.executescript(ESQUEMA)
    _migrar(con)
    try:
        yield con
        con.commit()
    finally:
        con.close()


# Lo que se vuelve a leer del tribunal en cada corrida. Si la causa ya estaba, se
# refresca: una admisión a trámite de marzo puede ser una sentencia en octubre.
RASPADOS = ("materia", "caratulado", "descripcion", "region", "fecha_fallo", "resuelve",
            "url_pdf", "url_expediente", "redactor", "competencia", "video",
            "url_noticia", "decision", "hitos")


def guardar(con, reg):
    """Inserta la causa o refresca lo raspado. Devuelve True si era nueva.

    Titular y resumen propios no se pisan, salvo que la decisión sea otra (cambió
    la fecha del fallo): el texto viejo contaría una noticia que ya no es la ficha.
    """
    v = {k: reg.get(k) for k in ("fuente", "rol", "titular", "resumen", *RASPADOS)}
    v["hitos"] = json.dumps(v["hitos"], ensure_ascii=False) if v["hitos"] else None
    nueva = con.execute("SELECT 1 FROM sentencias WHERE fuente = ? AND rol = ?",
                        (v["fuente"], v["rol"])).fetchone() is None
    columnas = ", ".join(v)
    con.execute(
        f"""INSERT INTO sentencias ({columnas}) VALUES ({", ".join(":" + k for k in v)})
            ON CONFLICT (fuente, rol) DO UPDATE SET
            {", ".join(f"{k} = excluded.{k}" for k in RASPADOS)},
            {", ".join(f"""{k} = CASE WHEN fecha_fallo IS excluded.fecha_fallo
                           THEN COALESCE({k}, excluded.{k}) ELSE COALESCE(excluded.{k}, {k}) END"""
                       for k in ("titular", "resumen"))}""", v)
    return nueva


def pendientes(con, campo="titular", limite=50):
    return con.execute(
        f"SELECT * FROM sentencias WHERE {campo} IS NULL AND url_pdf IS NOT NULL"
        " ORDER BY fecha_fallo DESC LIMIT ?", (limite,)).fetchall()


def actualizar(con, id_, commit=True, **campos):
    """Actualiza columnas de una sentencia.

    Por defecto confirma de inmediato (útil en pasos largos como bajar/ocr).
    En lotes rápidos (`clasificar`, `indexar`) conviene `commit=False` y confirmar
    una sola vez al cerrar la conexión para evitar cientos de fsync por corrida.
    """
    sets = ", ".join(f"{k} = ?" for k in campos)
    con.execute(f"UPDATE sentencias SET {sets} WHERE id = ?",
                (*campos.values(), id_))
    if commit:
        con.commit()


def exportar_pendientes(con, limite=40):
    """Sentencias con texto pero sin titular, con su tabla de contenidos."""
    from boletin.controversias import extraer
    filas = con.execute(
        "SELECT id, rol, resuelve, region, descripcion, texto FROM sentencias "
        "WHERE titular IS NULL AND texto IS NOT NULL "
        "ORDER BY fecha_fallo DESC LIMIT ?", (limite,)).fetchall()
    return [{
        "id": f["id"], "rol": f["rol"], "resuelve": f["resuelve"],
        "region": f["region"], "descripcion": (f["descripcion"] or "")[:400],
        "controversias": extraer(f["texto"]),
    } for f in filas]
