"""Correcciones verificadas a mano: lo que las reglas no pueden saber.

Viven en datos/correcciones.json, separadas del código y de los datos raspados,
y cada una dice en qué se apoya (`porque`). Dos secciones:

  noticias   por id de noticia del 1TA: a qué causa pertenece y qué cuenta.
             Se aplican al leer la fuente.
  fichas     por "fuente|rol": empresa, región, mineral... Se aplican al
             indexar, después de las reglas.

Una corrección que ya no calza con ninguna ficha es un aviso, no un error: la
fuente cambió y hay que mirarla.
"""
import json
from functools import lru_cache
from pathlib import Path

RUTA = Path(__file__).resolve().parent.parent / "datos" / "correcciones.json"
CAMPOS_FICHA = ("empresa", "mineral", "faena", "proyecto", "comuna", "region_n", "minero", "resultado")


@lru_cache(maxsize=None)
def _todo(ruta=RUTA):
    if not Path(ruta).exists():
        return {"noticias": {}, "fichas": {}}
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def noticias():
    return _todo()["noticias"]


def ficha(fuente, rol):
    """Campos corregidos de una causa, o {} si no hay nada que corregir."""
    c = _todo()["fichas"].get(f"{fuente}|{rol}", {})
    return {k: c[k] for k in CAMPOS_FICHA if k in c}


def claves():
    return set(_todo()["fichas"])
