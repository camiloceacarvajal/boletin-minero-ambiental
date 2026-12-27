"""Capa curada: lo que no se puede volver a raspar.

Los datos del boletín son de dos clases:

  RASPADO   rol, carátula, fecha, región, enlaces. Se vuelve a pedir al tribunal
            en cada corrida y siempre está fresco. No se versiona.

  CURADO    la doctrina y el resumen redactados a mano, más lo que se extrajo
            del PDF (normas, artículos, rastro de la Corte Suprema). Cuesta
            horas de trabajo y descargas de cientos de megas. Se versiona.

Sin esta separación, las doctrinas viven solo en un SQLite que git ignora
—se pierden con el archivo— y la integración continua no puede reconstruir la
página sin bajar 182 MB de PDFs y correr OCR.
"""
import json
from pathlib import Path

from . import faenas

RUTA = Path("datos/curado.json")

# Lo que se guarda. Clave: (fuente, rol).
CAMPOS = ("titular", "resumen", "destacada", "normas", "articulos",
          "submaterias", "corte_sup", "resuelve_inf", "estado_texto",
          "empresa", "mineral", "faena")

# Se recalculan en cada corrida con la carátula y el resumen, pero muchas veces
# solo el PDF los dice. Se guarda ese caso; lo demás sale solo.
DEL_TEXTO = ("empresa", "mineral", "faena")


def exportar(con, ruta=RUTA, raspado=None):
    """Guarda lo que no se puede volver a raspar.

    El titular y el resumen del 1TA son los de su propia noticia: vienen en cada
    corrida. Copiarlos aquí los congelaba, y una corrección del tribunal —o
    nuestra— no llegaba nunca al sitio. Solo se guardan si alguien los reescribió.
    """
    if raspado is None:
        raspado = {(r["fuente"], r["rol"]): r for f in ("1ta", "2ta", "3ta")
                   for r in (leer_raspado(f) or [])}
    filas = con.execute(
        "SELECT * FROM sentencias "
        "WHERE titular IS NOT NULL OR normas IS NOT NULL OR corte_sup IS NOT NULL "
        "ORDER BY fuente, rol").fetchall()
    ruta = Path(ruta)
    previas = {(r["fuente"], r["rol"]): r for r in
               (json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else [])}
    datos = {}
    for f in filas:
        clave = (f["fuente"], f["rol"])
        original = raspado.get(clave, {})
        reg = {c: f[c] for c in CAMPOS
               if f[c] is not None and not (c in ("titular", "resumen") and f[c] == original.get(c))}
        sin_pdf = faenas.ficha({**dict(f), "texto": None})
        for c in DEL_TEXTO:
            if reg.get(c) == sin_pdf[c]:
                reg.pop(c, None)
        # Las submaterias, la marca de destacada y el rol de la Corte Suprema se calculan
        # del propio listado en cada corrida: solos no justifican una entrada nueva.
        if set(reg) - {"submaterias", "destacada", "corte_sup"} or clave in previas:
            datos[clave] = {"fuente": f["fuente"], "rol": f["rol"], **reg}
    # Lo curado de una causa que el tribunal ya no lista se conserva: es la única copia.
    en_base = {(r[0], r[1]) for r in con.execute("SELECT fuente, rol FROM sentencias")}
    for clave, reg in previas.items():
        if clave not in en_base:
            datos.setdefault(clave, reg)
    datos = [datos[k] for k in sorted(datos)]
    ruta.parent.mkdir(parents=True, exist_ok=True)
    # sort_keys + indent para que el diff de git sea legible línea a línea.
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")
    return len(datos)


def detalle(ruta=RUTA):
    """{(fuente, rol): {empresa, mineral, faena}} de lo que solo dice el PDF."""
    ruta = Path(ruta)
    if not ruta.exists():
        return {}
    return {(r["fuente"], r["rol"]): {c: r[c] for c in DEL_TEXTO if c in r}
            for r in json.loads(ruta.read_text(encoding="utf-8"))}


def importar(con, ruta=RUTA):
    """Vuelca el curado sobre lo raspado. Solo escribe lo que trae el archivo."""
    ruta = Path(ruta)
    if not ruta.exists():
        return 0, 0
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    puestas = huerfanas = 0
    for reg in datos:
        campos = {c: reg[c] for c in CAMPOS if c in reg}
        if not campos:
            continue
        if "titular" in campos or "resumen" in campos:
            # Escrito para el boletín, no copiado del tribunal: el sitio lo dice.
            campos["origen_texto"] = "propio"
        sets = ", ".join(f"{c} = ?" for c in campos)
        n = con.execute(f"UPDATE sentencias SET {sets} WHERE fuente = ? AND rol = ?",
                        (*campos.values(), reg["fuente"], reg["rol"])).rowcount
        if n:
            puestas += 1
        else:
            # La causa está curada pero ya no aparece en el listado del tribunal:
            # o cambió de rol, o la retiraron. Conviene saberlo, no callarlo.
            huerfanas += 1
    con.commit()
    return puestas, huerfanas


# --- respaldo del raspado --------------------------------------------------
# Si un tribunal no responde —bloquea la IP de integración continua, se cae, o
# cambia la página—, sin respaldo sus sentencias desaparecen del sitio, porque
# la base se rehace en cada corrida. Se guarda el último raspado bueno y se usa
# como red: mejor publicar un listado de la semana pasada que ninguno.
DIR_RASPADO = Path("datos/raspado")


def guardar_raspado(fuente, registros, carpeta=DIR_RASPADO):
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{fuente}.json"
    ruta.write_text(json.dumps(registros, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")
    return ruta


def leer_raspado(fuente, carpeta=DIR_RASPADO):
    ruta = Path(carpeta) / f"{fuente}.json"
    if not ruta.exists():
        return None
    return json.loads(ruta.read_text(encoding="utf-8"))
