"""Lo que el sitio entrega además de las páginas: datos abiertos, RSS y mapa del sitio.

Quien quiera cruzar los fallos con otra cosa (una planilla, un SIG, un panel)
no debería tener que raspar el boletín. Aquí sale lo mismo que se ve en la
página, en CSV y JSON, con el vocabulario común de resultados.
"""
import csv
import json
import re
from datetime import date, datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

from boletin import fuentes, resultados

SITIO = "https://camiloceacarvajal.github.io/boletin-minero-ambiental/"
TRIBUNAL = {"1ta": "Primer Tribunal Ambiental", "2ta": "Segundo Tribunal Ambiental",
            "3ta": "Tercer Tribunal Ambiental"}
BASE_FUENTE = {"1ta": fuentes.API_1TA, "2ta": fuentes.URL_2TA, "3ta": fuentes.URL_3TA}

# Columnas públicas, en este orden. El texto íntegro y las rutas locales no salen.
COLUMNAS = ("tribunal", "rol", "fecha_fallo", "materia", "caratula", "resultado", "decision",
            "empresa", "mineral", "faena", "proyecto", "comuna", "region", "corte_suprema",
            "normas", "titular", "resumen", "origen_texto", "url_expediente", "url_sentencia",
            "url_noticia", "url_ficha")


def ancla(fuente, rol):
    """'2ta', 'R-1-2020' -> '2ta-r-1-2020': el id de la ficha.

    Va el rol entero, acumuladas incluidas: el 2.º T.A. lista D-26-2016 (sentencia
    de 2018) y 'D-26-2016 acumula D-27-2016' (avenimiento de 2026) como dos fichas.
    """
    return re.sub(r"[^a-z0-9]+", "-", f"{fuente} {rol}".lower()).strip("-")


def _fila(s):
    res = s.get("resultado") or resultados.normalizar(s.get("resuelve") or s.get("resuelve_inf"))
    base = BASE_FUENTE.get(s["fuente"])
    return {
        "tribunal": TRIBUNAL.get(s["fuente"], s["fuente"]),
        "rol": s["rol"],
        "fecha_fallo": s.get("fecha_fallo"),
        "materia": s.get("materia"),
        "caratula": s.get("caratulado"),
        "resultado": resultados.nombre(res) if res else "Sin dato",
        "decision": s.get("decision"),
        "empresa": s.get("empresa"),
        "mineral": (s.get("mineral") or "").replace("|", "; ") or None,
        "faena": (s.get("faena") or "").replace("|", "; ") or None,
        "proyecto": s.get("proyecto"),
        "comuna": s.get("comuna"),
        "region": s.get("region_n") or s.get("region"),
        "corte_suprema": s.get("corte_sup"),
        "normas": (s.get("normas") or "").replace("|", "; ") or None,
        "titular": s.get("titular"),
        "resumen": s.get("resumen"),
        "origen_texto": s.get("origen_texto"),
        "url_expediente": fuentes.limpiar_url(s.get("url_expediente"), base),
        "url_sentencia": fuentes.limpiar_url(s.get("url_pdf"), base),
        "url_noticia": fuentes.limpiar_url(s.get("url_noticia"), base),
        "url_ficha": f"{SITIO}veta.html#{ancla(s['fuente'], s['rol'])}",
    }


def datos_abiertos(filas, carpeta):
    """fallos-mineros.csv y .json, con la fecha de generación y la licencia."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    filas = sorted(filas, key=lambda s: (s.get("fecha_fallo") or "", s["rol"]), reverse=True)
    tabla = [_fila(s) for s in filas]
    # utf-8-sig: Excel en español abre bien los tildes solo con la marca BOM.
    with open(carpeta / "fallos-mineros.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(tabla)
    (carpeta / "fallos-mineros.json").write_text(json.dumps({
        "generado": date.today().isoformat(),
        "fuente": SITIO,
        "licencia": "Código MIT. Las sentencias y noticias son de cada tribunal; "
                    "los textos marcados 'propio' no tienen revisión de un abogado.",
        "total": len(tabla),
        "fallos": tabla,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(tabla)


def rss(filas, destino, n=40):
    """Los últimos fallos mineros, para seguirlos desde un lector de feeds."""
    filas = sorted((s for s in filas if s.get("fecha_fallo")),
                   key=lambda s: s["fecha_fallo"], reverse=True)[:n]
    items = []
    for s in filas:
        f = _fila(s)
        cuando = datetime.fromisoformat(s["fecha_fallo"]).replace(hour=12, tzinfo=timezone.utc)
        detalle = " · ".join(x for x in (f["tribunal"], f["rol"], f["resultado"], f["empresa"],
                                         f["region"]) if x)
        cuerpo = f"{detalle}. {f['resumen'] or ''}".strip()
        items.append(
            "<item>"
            f"<title>{escape(f['titular'] or f['caratula'] or f['rol'])}</title>"
            f"<link>{escape(f['url_ficha'])}</link>"
            f"<guid isPermaLink=\"false\">{escape(s['fuente'] + ':' + s['rol'])}</guid>"
            f"<pubDate>{format_datetime(cuando)}</pubDate>"
            f"<description>{escape(cuerpo)}</description>"
            "</item>")
    xml = ('<?xml version="1.0" encoding="utf-8"?>\n'
           '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
           "<title>La Veta — fallos minero-ambientales de Chile</title>"
           f"<link>{SITIO}veta.html</link>"
           f'<atom:link href="{SITIO}feed.xml" rel="self" type="application/rss+xml"/>'
           "<description>Las sentencias de los tres tribunales ambientales sobre minería, "
           "a medida que se publican.</description>"
           "<language>es-cl</language>"
           + "".join(items) + "</channel></rss>\n")
    Path(destino).write_text(xml, encoding="utf-8")
    return len(items)


def mapa_del_sitio(carpeta, paginas):
    """sitemap.xml y robots.txt: que los buscadores encuentren las fichas."""
    carpeta = Path(carpeta)
    hoy = date.today().isoformat()
    urls = "".join(f"<url><loc>{SITIO}{'' if p == 'index.html' else p}</loc><lastmod>{hoy}</lastmod></url>"
                   for p in paginas)
    (carpeta / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n',
        encoding="utf-8")
    (carpeta / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITIO}sitemap.xml\n",
                                        encoding="utf-8")
