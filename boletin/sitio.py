"""Genera el sitio estático. Sin servidor: HTML plano que se sube a cualquier sitio."""
import itertools
import json
import re
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from boletin import fuentes, resultados
from boletin.salidas import BASE_FUENTE, SITIO, ancla

MESES = ("enero febrero marzo abril mayo junio julio agosto "
         "septiembre octubre noviembre diciembre").split()


def _en_palabras(iso):
    if not iso:
        return "Sin fecha"
    a, m, d = (int(x) for x in iso.split("-"))
    return f"{d} de {MESES[m - 1]} de {a}"


def generar(filas, destino="publico/index.html", plantillas="plantillas",
            titulo="Boletín Ambiental", subtitulo="Sentencias del Segundo Tribunal Ambiental",
            fuente="tribunalambiental.cl"):
    env = Environment(loader=FileSystemLoader(plantillas),
                      autoescape=select_autoescape(["html"]))
    filas = sorted(filas, key=lambda r: (r["fecha_fallo"] or ""), reverse=True)
    por_fecha = [(_en_palabras(k), list(g))
                 for k, g in itertools.groupby(filas, key=lambda r: r["fecha_fallo"])]

    html = env.get_template("portada.html").render(
        titulo=titulo, subtitulo=subtitulo, fuente=fuente,
        por_fecha=por_fecha, total=len(filas),
        generado=_en_palabras(date.today().isoformat()),
    )
    salida = Path(destino)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(html, encoding="utf-8")
    return salida


def reporte(filas, destino, plantillas="plantillas", desde=None, hasta=None,
            titulo="Reporte semanal", fuente="Segundo Tribunal Ambiental"):
    """Reporte para suscriptores: solo lo resumido, con índice y listo para PDF."""
    env = Environment(loader=FileSystemLoader(plantillas),
                      autoescape=select_autoescape(["html"]))
    # Primero las destacadas, y dentro de cada bloque de la más reciente a la más antigua.
    filas = sorted((dict(f) for f in filas),
                   key=lambda r: (r.get("destacada") or 0, r["fecha_fallo"] or ""),
                   reverse=True)
    for f in filas:
        base = BASE_FUENTE.get(f.get("fuente"))
        f["fecha_larga"] = _en_palabras(f["fecha_fallo"])
        f["res_nombre"] = resultados.nombre(_res(f)) if _res(f) else "Sin dato"
        f["region_l"] = f.get("region_n") or f.get("region")
        f["url_pdf"] = fuentes.limpiar_url(f.get("url_pdf"), base)
        f["url_expediente"] = fuentes.limpiar_url(f.get("url_expediente"), base)
        f["url_noticia"] = fuentes.limpiar_url(f.get("url_noticia"), base)
        f["url_principal"] = f["url_pdf"] or f["url_expediente"] or f["url_noticia"]
        f["ancla"] = ancla(f["fuente"], f["rol"]) if f.get("fuente") and f.get("rol") else None

    html = env.get_template("reporte.html").render(
        titulo=titulo, fuente=fuente, sentencias=filas, total=len(filas),
        desde=_en_palabras(desde), hasta=_en_palabras(hasta))
    salida = Path(destino)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(html, encoding="utf-8")
    return salida


TRIBUNAL = {"1ta": "1.º T.A. · Norte", "2ta": "2.º T.A. · Centro", "3ta": "3.º T.A. · Sur"}
CLASES = ("acoge", "rechaza", "otro")
NOMBRE_CLASE = {"acoge": "Acoge", "rechaza": "Rechaza", "otro": "Otro resultado"}

# Latitud aproximada de cada capital regional: el eje del gráfico de norte a sur.
LATITUD = {"Arica y Parinacota": 18, "Tarapacá": 20, "Antofagasta": 24, "Atacama": 27,
           "Coquimbo": 30, "Valparaíso": 33, "Metropolitana": 33, "O'Higgins": 34,
           "Maule": 35, "Ñuble": 37, "Biobío": 37, "La Araucanía": 39, "Los Ríos": 40,
           "Los Lagos": 41, "Aysén": 46, "Magallanes": 53}


# Contorno simplificado de las regiones; lo genera herramientas/mapa_regiones.py.
MAPA = Path("datos/regiones.json")
# Tramos fijos: si dependieran del máximo, una región cambiaría de color porque
# creció otra. (desde, etiqueta), y el índice es el tono de la rampa.
TRAMOS = ((0, "0"), (1, "1–5"), (6, "6–15"), (16, "16–30"), (31, "31 o más"))


def _tramo(n):
    return max(i for i, (desde, _) in enumerate(TRAMOS) if n >= desde)


def _res(d):
    """Resultado en el vocabulario común; lo guardado por `indexar` manda."""
    return d.get("resultado") or resultados.normalizar(d.get("resuelve") or d.get("resuelve_inf"))


def _clase(res):
    """Color de la ficha y de los gráficos: acoge (también en parte), rechaza u otro."""
    c = resultados.color(res) if res else "sin-dato"
    return c if c in ("acoge", "rechaza") else "otro"


ORIGEN = {"tribunal": "Titular y resumen tomados de la noticia del propio tribunal.",
          "propio": "Titular y resumen redactados para este boletín leyendo el fallo; "
                    "sin revisión de un abogado."}


def _caratula(t):
    t = re.split(r"\.?\s*Relacionado con:?|\s+Regi[óo]n:|\s+Fecha del fallo", t or "")[0]
    t = re.sub(r"^(?:acumula|Acumula)(?:\s+causas?:?)?(?:\s+[RDSC]-\d+-\d{4})+\s*", "", t)
    return t.strip(" .")


def _asunto(desc):
    m = re.search(r"Relacionado con:?\s*(.+?)(?:\s+Regi[óo]n:|\s+Fecha del fallo|$)", desc or "")
    return m.group(1).strip(" .") if m else None


def _lista(v):
    return [x for x in (v or "").split("|") if x]


def _paso(maximo):
    """Paso 'limpio' para las marcas del eje: 1, 2, 5, 10, 20, 25, 50..."""
    for p in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500):
        if maximo / p <= 5:
            return p
    return 1000


def _svg_columnas(por_anio, ancho=940, alto=260):
    """Columnas apiladas por año (acoge / rechaza / otro), en SVG plano.

    Barras de hasta 24 px con el extremo redondeado y la base recta, 2 px de
    separación entre segmentos, rejilla en línea fina y sólida, y la cifra
    solo sobre el año máximo y el último: el resto lo dan el eje, el tooltip y
    la tabla.
    """
    from html import escape
    izq, der, sup, inf = 30, 8, 22, 24
    w, h = ancho - izq - der, alto - sup - inf
    n = max(len(por_anio), 1)
    banda = w / n
    grosor = min(24, banda * 0.62)
    tope = max([sum(a[c] for c in CLASES) for a in por_anio] + [1])
    paso = _paso(tope)
    tope = ((tope + paso - 1) // paso) * paso
    y = lambda v: sup + h - h * v / tope
    partes = [f'<svg class="g-col" viewBox="0 0 {ancho} {alto}" role="img" '
              f'aria-label="Fallos mineros por año, según resultado">']
    for v in range(0, tope + 1, paso):
        partes.append(f'<line class="rej" x1="{izq}" x2="{ancho - der}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
                      f'<text class="eje" x="{izq - 6}" y="{y(v) + 3.5:.1f}" text-anchor="end">{v}</text>')
    totales = [sum(a[c] for c in CLASES) for a in por_anio]
    rotular = {totales.index(max(totales)) if totales else -1, len(por_anio) - 1}
    for i, a in enumerate(por_anio):
        cx = izq + banda * i + banda / 2
        x0 = cx - grosor / 2
        total = totales[i]
        tip = f'{a["anio"]} · {total} fallo{"s" if total != 1 else ""}: ' + ", ".join(
            f'{a[c]} {NOMBRE_CLASE[c].lower()}' for c in CLASES if a[c])
        partes.append(f'<g class="col" tabindex="0" data-filtro="anio" data-valor="{a["anio"]}" '
                      f'data-tip="{escape(tip)}" aria-label="{escape(tip)}">'
                      f'<rect class="hit" x="{izq + banda * i:.1f}" y="{sup}" width="{banda:.1f}" height="{h}"/>')
        base = sup + h
        segs = [(c, a[c]) for c in CLASES if a[c]]
        for j, (c, v) in enumerate(segs):
            alto_seg = h * v / tope
            top = base - alto_seg
            gap = 2 if j < len(segs) - 1 else 0
            ys, hs = top + gap, max(alto_seg - gap, 0.8)
            if j == len(segs) - 1 and hs > 4:   # extremo de datos redondeado, base recta
                r = 4
                partes.append(f'<path class="s-{c}" d="M{x0:.1f},{base:.1f}V{ys + r:.1f}'
                              f'Q{x0:.1f},{ys:.1f} {x0 + r:.1f},{ys:.1f}H{x0 + grosor - r:.1f}'
                              f'Q{x0 + grosor:.1f},{ys:.1f} {x0 + grosor:.1f},{ys + r:.1f}V{base:.1f}Z"/>')
            else:
                partes.append(f'<rect class="s-{c}" x="{x0:.1f}" y="{ys:.1f}" width="{grosor:.1f}" height="{hs:.1f}"/>')
            base = top
        if i in rotular and total:
            partes.append(f'<text class="cifra-col" x="{cx:.1f}" y="{y(total) - 6:.1f}" text-anchor="middle">{total}</text>')
        etiqueta = a["anio"] if (n <= 16 or i % 2 == 0 or i == n - 1) else ""
        etiqueta = f"’{etiqueta[2:]}" if etiqueta and n > 10 else etiqueta
        partes.append(f'<text class="eje" x="{cx:.1f}" y="{alto - 7}" text-anchor="middle">{etiqueta}</text></g>')
    partes.append(f'<line class="base" x1="{izq}" x2="{ancho - der}" y1="{sup + h}" y2="{sup + h}"/></svg>')
    return "".join(partes)


def _compactar_path(d):
    """Redondea coordenadas del SVG a enteros y elimina vértices consecutivos repetidos.

    En el viewBox de ~150×640 (mostrado a ~120 px de ancho), 0.1 unidad es menos de
    0.08 px: redondear a entero ahorra ~12 KB sin cambio visual perceptible.
    """
    out = []
    for sub in d.split("Z"):
        if not sub:
            continue
        pts = re.findall(r"(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)", sub)
        limpios = []
        for xs, ys in pts:
            p = (round(float(xs)), round(float(ys)))
            if not limpios or limpios[-1] != p:
                limpios.append(p)
        if len(limpios) >= 3:
            if limpios[-1] == limpios[0]:
                limpios.pop()
            if len(limpios) >= 3:
                out.append("M" + "L".join(f"{x} {y}" for x, y in limpios) + "Z")
    return "".join(out)


def _svg_mapa(por_region, ruta=MAPA):
    """Mapa de regiones teñido por número de fallos, en SVG plano.

    Va como imagen, sin parada de teclado en cada región: la barra del lado dice
    y hace lo mismo. Si falta el archivo del contorno, quedan solo las barras.
    """
    from html import escape
    ruta = Path(ruta)
    if not ruta.exists():
        return ""
    geo = json.loads(ruta.read_text(encoding="utf-8"))
    partes = [f'<svg class="mapa" viewBox="-1 -1 {geo["ancho"] + 2} {geo["alto"] + 2}" role="img" '
              f'aria-label="Mapa de Chile por región, según el número de fallos mineros">']
    for r in por_region:
        d = geo["regiones"].get(r["nombre"])
        if not d:
            continue
        d = _compactar_path(d)
        nombre = escape(r["nombre"], quote=True)
        filtro = f' data-filtro="region" data-valor="{nombre}"' if r["n"] else ""
        partes.append(f'<path class="m{_tramo(r["n"])}" d="{d}" data-region="{nombre}"{filtro} '
                      f'data-tip="{nombre} · {r["n"]} fallo{"" if r["n"] == 1 else "s"}"/>')
    # El realce se dibuja al final para que las vecinas no le tapen el borde.
    partes.append('<path class="elegida"/><path class="realce"/></svg>')
    return "".join(partes)


def panorama(ss):
    """Las cifras y series de los gráficos, calculadas una vez desde las fichas."""
    from collections import Counter, defaultdict
    from boletin.faenas import ORDEN_REGIONES

    anios = [int(s["anio"]) for s in ss if s["anio"]]
    por_anio = []
    if anios:
        cuenta = defaultdict(Counter)
        for s in ss:
            if s["anio"]:
                cuenta[s["anio"]][s["clase"]] += 1
        for a in range(min(anios), max(anios) + 1):
            por_anio.append({"anio": str(a), **{c: cuenta[str(a)][c] for c in CLASES}})

    reg = Counter(s["region_n"] for s in ss)
    por_region = [{"nombre": r, "n": reg.get(r, 0), "lat": LATITUD.get(r)} for r in ORDEN_REGIONES]
    sin_region = reg.get(None, 0)

    def ranking(clave, tope=10):
        c = Counter(x for s in ss for x in s[clave])
        return [{"nombre": k, "n": v} for k, v in c.most_common(tope)]

    emp = defaultdict(Counter)
    for s in ss:
        if s["empresa"]:
            emp[s["empresa"]][s["clase"]] += 1
    por_empresa = sorted(({"nombre": k, "n": sum(v.values()), **{c: v[c] for c in CLASES}}
                          for k, v in emp.items()), key=lambda e: (-e["n"], e["nombre"]))[:10]
    normas = Counter(x for s in ss for x in s["normas_l"])
    return {
        "por_anio": por_anio, "svg_anios": _svg_columnas(por_anio) if por_anio else "",
        "por_region": por_region, "sin_region": sin_region,
        "svg_mapa": _svg_mapa(por_region), "tramos": [t for _, t in TRAMOS],
        "max_region": max([r["n"] for r in por_region] + [1]),
        "por_mineral": ranking("mineral_l"), "por_faena": ranking("faena_l"),
        "por_empresa": por_empresa, "max_empresa": max([e["n"] for e in por_empresa] + [1]),
        "normas_top": [{"nombre": k, "n": v} for k, v in normas.most_common(10)],
        "anio_min": min(anios) if anios else None, "anio_max": max(anios) if anios else None,
        "n_empresas": len(emp), "n_regiones": sum(1 for r in por_region if r["n"]),
    }


def _json_seguro(obj):
    """Serializa JSON compacto seguro para embeber dentro de <script>."""
    return (json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
            .replace("</", "<\\/")
            .replace("\u2028", "\\u2028")
            .replace("\u2029", "\\u2029"))


def minero(filas, destino, plantillas="plantillas", titulo="La Veta — jurisprudencia minero-ambiental",
           total_base=None):
    """Boletín minero: panorama con gráficos, filtros y fichas, en una sola página."""
    env = Environment(loader=FileSystemLoader(plantillas),
                      autoescape=select_autoescape(["html"]),
                      trim_blocks=True, lstrip_blocks=True)
    ss = []
    detalles = {}
    for f in filas:
        d = dict(f)
        base = BASE_FUENTE.get(d["fuente"])
        d["url_pdf"] = fuentes.limpiar_url(d.get("url_pdf"), base)
        d["url_expediente"] = fuentes.limpiar_url(d.get("url_expediente"), base)
        d["url_noticia"] = fuentes.limpiar_url(d.get("url_noticia"), base)
        d["video"] = fuentes.limpiar_url(d.get("video"), base)
        d["url_titulo"] = d["url_pdf"] or d["url_expediente"] or d["url_noticia"]
        # Si el tribunal no publica el resultado, se usa el deducido del PDF,
        # marcado como tal para no hacerlo pasar por dato oficial.
        d["inferido"] = not d.get("resuelve") and bool(d.get("resuelve_inf"))
        res = _res(d)
        d["res_nombre"] = resultados.nombre(res) if res else None
        d["res_def"] = resultados.RESULTADOS.get(res, resultados.RESULTADOS["otro"])[2] if res else None
        d["clase"] = _clase(res)
        # La causa contada noticia a noticia: cautelares, fallo, Corte Suprema.
        hitos = json.loads(d["hitos"]) if d.get("hitos") else []
        d["hitos_l"] = [{**h, "url": fuentes.limpiar_url(h.get("url"), base) or ""}
                        for h in hitos]
        d["origen_l"] = ORIGEN.get(d.get("origen_texto"))
        d["tribunal"] = TRIBUNAL.get(d["fuente"], d["fuente"])
        d["fecha_larga"] = _en_palabras(d.get("fecha_fallo"))
        d["anio"] = (d.get("fecha_fallo") or "")[:4] or None
        # Sin doctrina redactada, la carátula —limpia— hace de título y la
        # materia del listado ('Relacionado con: ...') de resumen. Se marca.
        d["sin_doctrina"] = not d.get("titular")
        if d["sin_doctrina"]:
            d["titular"] = _caratula(d.get("caratulado")) or d["rol"]
            if not d.get("resumen"):
                d["resumen"] = _asunto(d.get("descripcion"))
        # 'R-333-2022 acumula R-386-2023 ...': el rol es el primero.
        partes = d["rol"].split()
        d["rol_corto"] = "s/rol" if d["rol"].startswith("1TA-") else partes[0]
        d["ancla"] = ancla(d["fuente"], d["rol"])
        d["acumuladas"] = sum(1 for x in partes[1:] if re.match(r"[RDSC]-\d", x))
        d["cs"] = d.get("corte_sup")
        d["subs"] = [x for x in _lista(d.get("submaterias")) if x != "Ambiental"]
        d["normas_l"] = _lista(d.get("normas"))
        d["arts"] = _lista(d.get("articulos"))
        d["mineral_l"] = _lista(d.get("mineral"))
        d["faena_l"] = _lista(d.get("faena"))
        d["region_n"] = d.get("region_n")
        d["con_detalle"] = bool(d["normas_l"] or d["arts"] or d["cs"] or d["hitos_l"] or d["origen_l"]
                                or (d.get("redactor") and d["redactor"] != "-") or d.get("competencia"))
        d["lugar"] = ", ".join(x for x in (d.get("comuna"), d.get("region_n")) if x) or d.get("region")
        # Detalle compacto servido en un único JSON: se construye el DOM solo al abrir
        # la ficha y además alimenta el índice de búsqueda sin duplicar ~250 KB en HTML.
        det = {}
        if d["hitos_l"]:
            det["h"] = [[h.get("tipo") or "", h.get("fecha") or "", h.get("titular") or "", h.get("url") or ""]
                        for h in d["hitos_l"]]
        if d["normas_l"]:
            det["n"] = d["normas_l"]
        if d["arts"]:
            det["a"] = d["arts"]
        if d["cs"]:
            det["cs"] = d["cs"]
        if d.get("redactor") and d["redactor"] != "-":
            det["r"] = d["redactor"]
        if d.get("competencia"):
            det["c"] = d["competencia"]
        if d["origen_l"]:
            det["o"] = d.get("origen_texto")
        # Si la carátula o el rol completo aportan texto que no está visible en el titular,
        # se guarda solo lo mínimo para que el buscador siga encontrando partes y roles acumulados.
        extras = []
        if d["rol"] != d["rol_corto"]:
            extras.append(d["rol"])
        car = _caratula(d.get("caratulado"))
        if car and car.lower() not in (d["titular"] or "").lower():
            extras.append(car)
        if d.get("region") and d["region"] != d.get("region_n"):
            extras.append(d["region"])
        if extras:
            det["x"] = " ".join(extras)
        if det:
            detalles[d["ancla"]] = det
        ss.append(d)

    ss.sort(key=lambda r: (r.get("fecha_fallo") or ""), reverse=True)
    cuenta = lambda p: sum(1 for s in ss if p(s))
    from collections import Counter
    subs = Counter(x for s in ss for x in s["subs"])
    total = len(ss)
    pct = lambda n: round(100 * n / total) if total else 0
    n_acoge, n_rechaza = cuenta(lambda s: s["clase"] == "acoge"), cuenta(lambda s: s["clase"] == "rechaza")
    # 'Otro' junta cosas distintas: se dice cuáles, para no esconder nada.
    desglose_otro = Counter(s["res_nombre"] or "Sin dato" for s in ss if s["clase"] == "otro").most_common()

    html = env.get_template("minero.html").render(
        titulo=titulo, sentencias=ss, total=total, total_base=total_base,
        n_1ta=cuenta(lambda s: s["fuente"] == "1ta"),
        n_2ta=cuenta(lambda s: s["fuente"] == "2ta"),
        n_3ta=cuenta(lambda s: s["fuente"] == "3ta"),
        n_acoge=n_acoge, n_rechaza=n_rechaza, n_otro=total - n_acoge - n_rechaza,
        desglose_otro=desglose_otro,
        pct_acoge=pct(n_acoge), pct_rechaza=pct(n_rechaza),
        # El texto íntegro no viaja a integración continua: se cuenta por el
        # estado que guardó el curado, no por la columna texto.
        n_texto=cuenta(lambda s: s.get("estado_texto") in ("ok", "ocr")),
        n_cs=cuenta(lambda s: s.get("cs")),
        n_normas=cuenta(lambda s: s["normas_l"]),
        submaterias=[m for m, _ in subs.most_common(9)],
        p=panorama(ss),
        empresas=sorted({s["empresa"] for s in ss if s.get("empresa")}),
        minerales=sorted({m for s in ss for m in s["mineral_l"]}),
        faenas=sorted({m for s in ss for m in s["faena_l"]}),
        detalles_json=_json_seguro({"o": ORIGEN, "d": detalles}),
        nombre_clase=NOMBRE_CLASE, sitio=SITIO, pagina="veta.html",
        bajada="Fallos de los tres tribunales ambientales de Chile sobre faenas, "
               "concesiones y proyectos mineros: quién litigó, por qué mineral, dónde "
               "y cómo terminó. Cada ficha lleva al expediente del tribunal.",
        generado=_en_palabras(date.today().isoformat()))
    salida = Path(destino)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(html, encoding="utf-8")
    return salida


def portada_sitio(filas, destino, plantillas="plantillas", reporte="reporte.html", total_base=None):
    """Portada de GitHub Pages: la cifra, los últimos fallos y la entrada al boletín."""
    from collections import Counter
    env = Environment(loader=FileSystemLoader(plantillas),
                      autoescape=select_autoescape(["html"]))
    ss = [dict(f) for f in filas]
    for d in ss:
        d["clase"] = _clase(_res(d))
        d["res_nombre"] = resultados.nombre(_res(d)) if _res(d) else None
        d["tribunal"] = TRIBUNAL.get(d["fuente"], d["fuente"])
        d["fecha_larga"] = _en_palabras(d.get("fecha_fallo"))
        d["titular"] = d.get("titular") or _caratula(d.get("caratulado")) or d["rol"]
        d["ancla"] = ancla(d["fuente"], d["rol"])
    ss.sort(key=lambda r: r.get("fecha_fallo") or "", reverse=True)
    anios = sorted(int(d["fecha_fallo"][:4]) for d in ss if d.get("fecha_fallo"))
    mins = Counter(m for d in ss for m in _lista(d.get("mineral")))
    html = env.get_template("portada-sitio.html").render(
        titulo="La Veta — jurisprudencia minero-ambiental chilena",
        bajada=("Las sentencias de los tres tribunales ambientales de Chile sobre "
                "faenas, concesiones y proyectos mineros: clasificadas, resumidas, "
                "con su empresa, mineral y región, y enlazadas al expediente."),
        n_mineras=len(ss), total_base=total_base,
        n_doctrina=sum(1 for s in ss if s.get("titular")),
        n_cs=sum(1 for s in ss if s.get("corte_sup")),
        n_empresas=len({s["empresa"] for s in ss if s.get("empresa")}),
        anio_min=anios[0] if anios else None, anio_max=anios[-1] if anios else None,
        recientes=ss[:6], minerales=mins.most_common(6),
        reporte=reporte, hay_mapa=MAPA.exists(), sitio=SITIO, pagina="",
        generado=_en_palabras(date.today().isoformat()))
    salida = Path(destino)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(html, encoding="utf-8")
    return salida
