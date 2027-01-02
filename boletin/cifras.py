"""Las cifras del README salen de la base, no de la memoria de quien lo escribe.

`python3 cli.py cifras` reescribe los bloques del README que van entre
<!-- cifras:NOMBRE --> y <!-- /cifras:NOMBRE -->. Lo demás del README no se toca.
Lo corre también el workflow diario, así que el README no envejece.
"""
import json
import re
import sqlite3
from collections import Counter

from boletin import resultados

# La Quinta Sala, reporte semanal N.º 47 (leído el 18-12-2026). Es un dato fijo:
# no se vuelve a pedir.
LQS = {"sentencias": "88 (una semana)", "doctrina": "88/88", "resumen": "88/88",
       "largo_resumen": 740, "largo_doctrina": 124}

FUENTES = (("1ta", "**1.º T.A.** Antofagasta",
            "Titular y resumen **ya redactados por el tribunal** en su sala de prensa"),
           ("2ta", "**2.º T.A.** Santiago", "Tabla estructurada, resultado publicado y PDF íntegro"),
           ("3ta", "**3.º T.A.** Valdivia",
            "**Ministro redactor**, competencia del art. 17 y vídeo de los alegatos"))


def _hay(v):
    return bool(v) and v not in ("[]", "{}")


def _pct(a, b):
    return f"{round(100 * a / b)} %" if b else "—"


def calcular(con, n_pruebas=None):
    """Todo lo que el README dice en números, de una pasada por la base."""
    con.row_factory = sqlite3.Row
    todas = [dict(r) for r in con.execute("SELECT fuente, fecha_fallo, minero FROM sentencias")]
    ss = [dict(r) for r in con.execute("SELECT * FROM sentencias WHERE minero = 1")]
    n = len(ss)

    def cuenta(f):
        return sum(1 for s in ss if f(s))

    res = Counter()
    for s in ss:
        r = s.get("resultado") or resultados.normalizar(s.get("resuelve") or s.get("resuelve_inf"))
        c = resultados.color(r) if r else "sin-dato"
        res[c if c in ("acoge", "rechaza") else "otro"] += 1
    anios = sorted(s["fecha_fallo"][:4] for s in todas if s.get("fecha_fallo"))
    anio_mineras = min((s["fecha_fallo"][:4] for s in ss if s.get("fecha_fallo")), default="—")
    largo = lambda campo: round(sum(len(s[campo]) for s in ss if s.get(campo)) /
                                max(1, cuenta(lambda s: s.get(campo))))
    return {
        "total": len(todas), "mineras": n, "anio_min_mineras": anio_mineras,
        "anio_min": anios[0] if anios else "—", "anio_max": anios[-1] if anios else "—",
        "por_fuente": {f: (sum(1 for s in todas if s["fuente"] == f),
                           sum(1 for s in todas if s["fuente"] == f and s["minero"]))
                       for f, _, _ in FUENTES},
        "acoge": res["acoge"], "rechaza": res["rechaza"], "otro": res["otro"],
        "titular": cuenta(lambda s: s.get("titular")),
        "resumen": cuenta(lambda s: s.get("resumen")),
        "del_tribunal": cuenta(lambda s: s.get("origen_texto") == "tribunal"),
        "propio": cuenta(lambda s: s.get("origen_texto") == "propio"),
        "rol": cuenta(lambda s: not s["rol"].startswith("1TA-")),
        "fecha": cuenta(lambda s: s.get("fecha_fallo")),
        "region": cuenta(lambda s: s.get("region_n") or s.get("region")),
        "empresa": cuenta(lambda s: s.get("empresa")),
        "mineral": cuenta(lambda s: s.get("mineral")),
        "pdf": cuenta(lambda s: s.get("url_pdf")),
        "expediente": cuenta(lambda s: s.get("url_expediente")),
        "texto": cuenta(lambda s: s.get("estado_texto") in ("ok", "ocr")),
        "normas": cuenta(lambda s: _hay(s.get("normas"))),
        "articulos": cuenta(lambda s: _hay(s.get("articulos"))),
        "corte_sup": cuenta(lambda s: _hay(s.get("corte_sup"))),
        "redactor": cuenta(lambda s: s.get("redactor")),
        "video": cuenta(lambda s: s.get("video")),
        "historia": cuenta(lambda s: len(json.loads(s.get("hitos") or "[]")) > 1),
        "empresas": len({s["empresa"] for s in ss if s.get("empresa")}),
        "regiones": len({s.get("region_n") for s in ss if s.get("region_n")}),
        "largo_resumen": largo("resumen"), "largo_doctrina": largo("titular"),
        "pruebas": n_pruebas,
    }


def bloques(c):
    """Cada bloque del README, ya escrito, con las cifras de `calcular`."""
    n = c["mineras"]
    pruebas = f"{c['pruebas']}, más validación del dato curado en cada `push`" if c["pruebas"] else \
        "`python3 pruebas.py`"
    return {
        "portada": (
            f"**{n} fallos mineros, de {c['total']} sentencias revisadas**, cada uno con su empresa,\n"
            "mineral, región, resultado y, cuando la hubo, la historia de la causa. Se actualiza\n"
            "solo cada día, y los datos se descargan en CSV, JSON o RSS."),
        "english": (
            f"*La Veta* tracks the {n} mining-related rulings ({c['anio_min_mineras']}–{c['anio_max']}) of Chile's three\n"
            f"environmental courts, out of {c['total']} judgments it reads every day. Each ruling is tagged\n"
            "with company, mineral, region, outcome and the case history, and links back to the court's own\n"
            "file. Deterministic Python (regex, no LLM in the pipeline), SQLite, a daily GitHub Actions run\n"
            "and GitHub Pages: no server, no paid API. Open data: "
            "[CSV](https://camiloceacarvajal.github.io/boletin-minero-ambiental/datos/fallos-mineros.csv), "
            "[JSON](https://camiloceacarvajal.github.io/boletin-minero-ambiental/datos/fallos-mineros.json), "
            "[RSS](https://camiloceacarvajal.github.io/boletin-minero-ambiental/feed.xml)."),
        "tabla": "\n".join([
            "| | |", "|---|---|",
            "| Fuentes | 1.º T.A. Antofagasta · 2.º T.A. Santiago · 3.º T.A. Valdivia |",
            f"| Base | {c['total']} sentencias ({c['anio_min']}–{c['anio_max']}), {n} clasificadas como mineras |",
            f"| Resultado | acoge {c['acoge']} · rechaza {c['rechaza']} · otro {c['otro']} "
            "(conciliación, medida cautelar, desistimiento…) |",
            f"| Detalle minero | {c['empresas']} empresas o grupos, mineral, faena o proyecto, "
            f"{c['regiones']} regiones de norte a sur, tema del conflicto |",
            f"| Historia de la causa | {c['historia']} causas con sus cautelares, conciliaciones y lo que "
            "dijo la Corte Suprema, en una sola ficha |",
            ("| Salida | portada, boletín con mapa y seis gráficos que filtran las fichas, reporte imprimible, "
             "datos abiertos (CSV, JSON) y RSS |"),
            "| Coste | **cero**: ni API de pago ni servidor. GitHub Pages + Actions |",
            f"| Pruebas | {pruebas} |"]),
        "fuentes": "\n".join(
            ["| | Aporta | Sentencias | Mineras |", "|---|---|---|---|"]
            + [f"| {nombre} (`{f}`) | {aporta} | {c['por_fuente'][f][0]} | "
               f"{c['por_fuente'][f][1]} ({_pct(c['por_fuente'][f][1], c['por_fuente'][f][0])}) |"
               for f, nombre, aporta in FUENTES]),
        "comparacion": "\n".join([
            "| | La Quinta Sala | La Veta |", "|---|---|---|",
            f"| Sentencias | {LQS['sentencias']} | {n} mineras ({c['anio_min_mineras']}–{c['anio_max']}) |",
            f"| Doctrina de una línea | {LQS['doctrina']} | {c['titular']}/{n} |",
            f"| Resumen | {LQS['resumen']} | {c['resumen']}/{n} |",
            f"| Rol de la causa | **no** | {c['rol']} (en noticias antiguas del 1.º T.A. se dedujo; ver `datos/roles_1ta.json`) |",
            f"| Fecha del fallo | solo el rango semanal | {c['fecha']} |",
            f"| Región | **no** | {c['region']} |",
            f"| Empresa o grupo minero | **no** | {c['empresa']} |",
            f"| Mineral | **no** | {c['mineral']} |",
            f"| Enlace a la sentencia | **no** | {c['pdf']} |",
            f"| Enlace al expediente | **no** | {c['expediente']} |",
            f"| Historia de la causa | **no** | {c['historia']} |",
            f"| Normas citadas | a mano | del texto íntegro ({c['normas']}) |",
            f"| Artículos indexados | **no** | {c['articulos']} |",
            f"| Rastro de la Corte Suprema | **no** | {c['corte_sup']} |",
            f"| Ministro redactor | **no** | {c['redactor']} (solo 3.º T.A.) |",
            f"| Vídeo de los alegatos | **no** | {c['video']} |",
            "| Datos abiertos | **no** | CSV, JSON y RSS |",
            "| Mapa y gráficos | **no** | mapa por región y 6 gráficos, que filtran las fichas |",
            ("| Filtros | sala, resultado | tribunal, resultado, PDF, Corte Suprema, región, mineral, "
             "empresa, tema, año, 9 materias |")]),
        "profundidad": (
            f"- Sus resúmenes promedian **{LQS['largo_resumen']} caracteres**; los nuestros, "
            f"**{c['largo_resumen']}**.\n"
            "  Los suyos explican el razonamiento; los nuestros dicen qué se discutió y cómo terminó.\n"
            f"- Sus doctrinas promedian {LQS['largo_doctrina']} caracteres y las nuestras "
            f"{c['largo_doctrina']}, por la misma razón.\n"
            f"- De los {c['titular']} titulares, {c['del_tribunal']} los escribió el propio tribunal en su\n"
            f"  sala de prensa y {c['propio']} los redactó un modelo de lenguaje leyendo el fallo —o,\n  donde no hay PDF, lo que el tribunal publicó de él—, en una\n"
            "  sesión aparte y no en el flujo diario. Cada ficha dice cuál es cuál. Los propios están\n"
            "  anclados al resolutivo y no inventan, pero **no los revisó un abogado**, y los de La Quinta\n"
            "  Sala los escribe uno. Antes de que alguien litigue con esto delante, eso tiene que cambiar.\n\n"
            f"Eso no lo cierra más código. Lo que sí cierra el código es el otro hueco: {n - c['pdf']} de las\n"
            f"{n} causas no publican PDF —solo enlace al expediente o la noticia—, y por eso el índice de\n"
            f"normas llega a {c['normas']} y no a {n}."),
        "estado": "\n".join([
            f"**{n} sentencias mineras de {c['total']} en la base, {c['titular']} con doctrina y resumen.**",
            "", "| | |", "|---|---|",
            f"| doctrina + resumen | {c['titular']} / {n} |",
            f"| acoge / rechaza / otro | {c['acoge']} / {c['rechaza']} / {c['otro']} |",
            f"| con empresa / mineral / región | {c['empresa']} / {c['mineral']} / {c['region']} |",
            f"| texto íntegro | {c['texto']} |",
            f"| rastro de la Corte Suprema | {c['corte_sup']} |",
            f"| historia de la causa | {c['historia']} |",
            f"| artículos indexados | {c['articulos']} |",
            f"| con vídeo de alegatos | {c['video']} |"]),
    }


def reescribir(texto, bloques_):
    """Cambia el contenido de cada bloque marcado; avisa de los que no encuentra."""
    faltan = []
    for nombre, cuerpo in bloques_.items():
        patron = re.compile(rf"(<!-- cifras:{nombre} -->\n).*?(\n<!-- /cifras:{nombre} -->)", re.S)
        if not patron.search(texto):
            faltan.append(nombre)
            continue
        texto = patron.sub(lambda m: m.group(1) + cuerpo + m.group(2), texto)
    return texto, faltan
