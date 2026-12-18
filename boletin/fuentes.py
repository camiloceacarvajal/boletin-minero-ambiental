"""Fuentes de sentencias.

Cada fuente es una función que devuelve dicts normalizados. Añadir un tribunal
es escribir una función más y registrarla en FUENTES; nada más cambia.

Sólo se raspa lo que robots.txt permite. juris.pjud.cl NO está aquí a propósito:
su robots.txt es `Disallow: /` para todo agente y la búsqueda va tras reCAPTCHA.
"""
import re
import time
import unicodedata
from urllib.parse import urlparse
from datetime import date

import requests
from bs4 import BeautifulSoup

# Un User-Agent que se identifica y deja dónde reclamar, sin exponer un correo
# personal en un repositorio público. Algunos servidores rechazan agentes que no
# parecen navegador; ahí está NAVEGADOR, que solo se usa como reintento.
CABECERAS = {
    "User-Agent": "boletin-jurisprudencia/1.0 "
                  "(+https://github.com/camiloceacarvajal/boletin-minero-ambiental)",
    "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-CL,es;q=0.9",
}
NAVEGADOR = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-CL,es;q=0.9",
}
PAUSA = 1.0  # segundos entre peticiones: cortesía con el servidor


def _get(url, **kw):
    """Pide la página identificándose. Si el servidor responde 403 o 429 al
    agente propio —pasa desde las IP de integración continua—, reintenta una vez
    con un User-Agent de navegador antes de darse por vencido."""
    time.sleep(PAUSA)
    r = requests.get(url, headers=CABECERAS, timeout=45, **kw)
    if r.status_code in (403, 406, 429):
        time.sleep(PAUSA * 2)
        r = requests.get(url, headers=NAVEGADOR, timeout=45, **kw)
    r.raise_for_status()
    return r


def _limpiar(s):
    s = unicodedata.normalize("NFKC", s or "")
    return re.sub(r"\s+", " ", s).strip()


def _fecha_iso(txt):
    """'25-8-2026' | '25-08-2026' -> '2026-08-25'."""
    m = re.search(r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})", txt or "")
    if not m:
        return None
    d, mes, a = (int(x) for x in m.groups())
    try:
        return date(a, mes, d).isoformat()
    except ValueError:
        return None


# --- Segundo Tribunal Ambiental -------------------------------------------
URL_2TA = "https://tribunalambiental.cl/sentencias-e-informes/sentencias/"

# Las 4 tablas TablePress de la página, en orden de aparición.
MATERIAS_2TA = {
    "tablepress-28": "Reclamaciones",
    "tablepress-29": "Daño ambiental",
    "tablepress-30": "Consultas SMA",
    "tablepress-31": "Solicitudes SMA",
}


def segundo_tribunal_ambiental():
    """Listado público de sentencias del 2TA (Santiago). robots.txt: permitido."""
    soup = BeautifulSoup(_get(URL_2TA).text, "lxml")

    for tabla in soup.select("table.tablepress"):
        materia = MATERIAS_2TA.get(tabla.get("id"), "Otras")

        for fila in tabla.select("tbody tr"):
            celdas = fila.find_all("td")
            if len(celdas) < 2:
                continue

            rol = _limpiar(celdas[0].get_text())
            if not re.match(r"^[A-Z]-\d+-\d{4}", rol):
                continue

            desc_celda = celdas[1]
            texto = _limpiar(desc_celda.get_text(" "))

            # Ojo: la mayoría de los enlaces a PDF dicen solo "ver", no "ver
            # sentencia". Filtrar por el texto perdía 297 de 494. Se toma
            # cualquier .pdf, prefiriendo el que se anuncia como sentencia.
            pdfs, otros = [], []
            for a in desc_celda.find_all("a", href=True):
                etiqueta = _limpiar(a.get_text()).lower()
                (pdfs if a["href"].lower().endswith(".pdf") else otros).append(
                    (etiqueta, a["href"]))

            pdf = next((u for k, u in pdfs if "sentencia" in k), None) \
                or (pdfs[0][1] if pdfs else None)
            expediente = next((u for k, u in otros
                               if "expediente" in k or k == "ver"), None) \
                or (otros[0][1] if otros else None)

            yield {
                "fuente": "2ta",
                "rol": rol,
                "materia": materia,
                # 'X en contra de Y. Relacionado con: ...' o sin el punto.
                "caratulado": re.split(r"\.?\s*Relacionado con:?", texto)[0][:300],
                "descripcion": texto,
                "region": _campo(texto, "Región"),
                # Las solicitudes (S-) y algunas consultas rotulan la fecha como
                # "Fecha Resolución" en vez de "Fecha del fallo".
                "fecha_fallo": _fecha_iso(_campo(texto, "Fecha del fallo")
                                          or _campo(texto, "Fecha Resoluci[óo]n")
                                          or _campo(texto, "Fecha de la resoluci[óo]n")),
                "resuelve": (_campo(texto, "Resuelve") or "").rstrip(".").lower() or None,
                "url_pdf": pdf,
                "url_expediente": expediente,
            }


def _campo(texto, etiqueta):
    """Extrae 'Región: Metropolitana.' -> 'Metropolitana'."""
    m = re.search(rf"{etiqueta}\s*:\s*([^.]*(?:\.[^ ]|[^.])*?)\s*(?:\.|$)", texto)
    return _limpiar(m.group(1)) if m else None


FUENTES = {
    "2ta": segundo_tribunal_ambiental,
}


def descargar_pdf(url, destino):
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists() and destino.stat().st_size > 0:
        return destino
    destino.write_bytes(_get(url).content)
    return destino


# --- Primer Tribunal Ambiental (Antofagasta: el norte minero) --------------
# No publica una tabla de sentencias, pero cada fallo sale como entrada de
# noticia con titular y resumen YA REDACTADOS por el tribunal. Para un boletín
# eso es materia prima terminada, gratis y sin modelo.
API_1TA = "https://1ta.cl/wp-json/wp/v2/posts"

# El cuerpo de una noticia de sentencia siempre abre declarándolo.
ES_SENTENCIA = re.compile(
    r"en sentencia dictada|dict[óo] (una )?sentencia|sentencia del (primer )?tribunal|"
    r"(rechaz|acogi|ratific|confirm|desestim|anul|invalid)[óo]\b|"
    r"se (rechaza|acoge|ratifica|confirma|desestima|anula)\b|"
    r"(rechaza|acoge|ratifica|confirma|desestima) (la|el|reclamo|reclamaci)", re.I)

# Trámite, audiencia o aviso: hay noticia pero todavía no hay fallo.
NO_ES_FALLO = re.compile(
    r"a tr[áa]mite\b|a tramitaci[óo]n\b|admit\w*|acog\w* a tr|"
    r"en audiencia|audiencia de (vista|conciliaci)|reclama\w* (ante|en contra)|"
    r"\bpresenta(n|ron|ba)?\b|present[óo]|interpone(n)?|interpusieron|interpuso|"
    r"reclaman contra|recurren ante|se realizar[áa]|convoca|alegatos|"
    r"queda en acuerdo|en estudio|inicia (el )?estudio", re.I)

ROL_1TA = re.compile(r"\b([RDSC])[\s\-]*N?[°º]?\s*(\d{1,4})[\s\-]+(\d{4})\b")

REGIONES = ("Arica y Parinacota", "Tarapacá", "Antofagasta", "Atacama", "Coquimbo")


def _sin_html(s):
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s or "")
    # El 1TA usa WPBakery y, en lo antiguo, Divi: el texto real va entre
    # shortcodes [vc_row ...] / [et_pb_image src="..." _builder_version=...],
    # algunos de más de 200 caracteres. Fuera todos, y fuera las URL sueltas.
    s = re.sub(r"\[/?[a-z][a-z0-9_]*(?:\s[^\]]*)?\]", " ", s)
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    s = re.sub(r"https?://\S+|\S+\.(?:jpe?g|png|webp)\b\S*", " ", s)
    import html as _h
    return _limpiar(_h.unescape(s))


# El cuerpo de la noticia enlaza la causa en el portal del tribunal: de ahí sale
# el rol con certeza, también cuando el texto no lo menciona.
ROL_PORTAL = re.compile(r"ver-causa\.html\?rol=([RDSC])-(\d{1,4})-(\d{4})", re.I)

# Un titular que anuncia una decisión es un fallo, aunque diga 'reclamación en
# contra' o 'presentada': el filtro viejo descartaba por esas palabras fallos
# como 'Se rechaza reclamación en contra del proyecto minero Playa Verde'.
DECISION_TITULO = re.compile(
    r"\b(rechaz(?:a|ó|an|aron)|acog(?:e|en|ió|ieron)|dicta(?:n)?\s+sentencia|"
    r"ratific\w*|confirm(?:a|ó|an)|anul(?:a|ó)|invalid(?:a|ó)|desestim\w*|respalda|"
    r"conden(?:a|ó)|aprueba(?:n)?\s+(?:la\s+)?conciliaci)\b", re.I)
# ...salvo que lo que se cuente sea un trámite: el ingreso, una audiencia, o que
# la decisión rechazada sea de la SMA y no del tribunal ('reclama ante...').
TRAMITE_TITULO = re.compile(
    r"a\s+tr[áa]mite|a\s+tramitaci|(?<!in)admisib|en\s+audiencia|audiencia\s+de|"
    r"reclama(?:n|ron)?\s+ante|reclam[óo]\s+(?:ante|en\s+contra)|"
    r"present(?:a|an|ó|aron)\s+(?:una\s+|la\s+)?(?:reclamaci|demanda)|"
    r"interpone|interpus|se\s+realizar|convoca|alegatos|queda\s+en\s+acuerdo|"
    r"en\s+estudio|inicia|revisa\s+avance|cumplimiento\s+de\s+(?:la\s+)?sentencia|"
    # Resoluciones de trámite, no sentencias: reposiciones, excepciones,
    # suspensiones, cronogramas de conciliación, avisos. Las cautelares y
    # medidas provisionales SÍ quedan: son decisiones con doctrina propia.
    r"reposici[óo]n|excepci[óo]n\s+de|suspende|"
    r"cronograma|verifica\s+avance|\brecibe\b|\bintegra\b|homolog|ministr[oa]\s+suplente", re.I)
_TRIBUNAL_SEDE = re.compile(r"(Primer\s+)?Tribunal\s+Ambiental(\s+de|\s+con\s+sede\s+en)?\s+Antofagasta", re.I)


def _es_fallo_1ta(titulo, cuerpo):
    if TRAMITE_TITULO.search(titulo):
        return False
    if DECISION_TITULO.search(titulo):
        return True
    if NO_ES_FALLO.search(titulo):
        return False
    return bool(ES_SENTENCIA.search(titulo + " " + cuerpo[:900]))


def _recorte(t, n=900):
    """Corta en el último punto antes de `n`, no a mitad de palabra."""
    if len(t) <= n:
        return t
    corte = t.rfind(". ", 0, n)
    if corte > n * 0.5:
        return t[:corte + 1]
    return t[:n].rsplit(" ", 1)[0] + "…"


def primer_tribunal_ambiental(paginas=None, por_pagina=100):
    """Noticias del 1TA que anuncian un fallo, una ficha por causa.

    robots.txt: permitido. Se leen TODAS las páginas de la API —antes solo las
    8 primeras, así que nada anterior a 2022 entraba— y, cuando una causa tiene
    varias noticias (el fallo, y meses después la Corte Suprema), la ficha es la
    del fallo: la noticia más antigua. Las demás quedan como rastro.
    """
    noticias, pag, total = [], 1, paginas
    while total is None or pag <= total:
        r = _get(API_1TA, params={
            "per_page": por_pagina, "page": pag, "orderby": "date", "order": "desc",
            "_fields": "id,date,link,title,content"})
        if total is None:
            total = min(int(r.headers.get("X-WP-TotalPages", 1)), 60)
        lote = r.json()
        if not lote:
            break
        noticias.extend(lote)
        pag += 1

    por_rol = {}
    for p in noticias:
        crudo = p["content"]["rendered"]
        titulo = _sin_html(p["title"]["rendered"])
        cuerpo = _sin_html(crudo)
        if not _es_fallo_1ta(titulo, cuerpo):
            continue
        # El rol escrito en la noticia manda: el enlace al portal a veces lleva
        # a una causa relacionada (la noticia del cierre de Alcaparrosa, D-22-2022,
        # enlaza la D-22-2023). El enlace solo sirve cuando el texto no da rol.
        m = ROL_1TA.search(cuerpo) or ROL_1TA.search(titulo) or ROL_PORTAL.search(crudo)
        # 'D-095-2017' y 'D-95-2017' son la misma causa.
        rol = (f"{m.group(1).upper()}-{int(m.group(2))}-{m.group(3)}" if m
               else f"1TA-{p['id']}")
        por_rol.setdefault(rol, []).append((p, titulo, cuerpo))

    for rol, grupo in por_rol.items():
        grupo.sort(key=lambda g: g[0]["date"])
        p, titulo, cuerpo = grupo[0]
        sin_sede = _TRIBUNAL_SEDE.sub(" ", cuerpo)
        region = next((g for g in REGIONES if g.lower() in sin_sede.lower()), None)
        descripcion = cuerpo[:1500]
        # Una noticia posterior de la Corte Suprema sobre la misma causa es el
        # único rastro de la casación que el 1TA publica.
        cs = next((t for _, t, _ in grupo if "corte suprema" in t.lower()), None)
        if cs:
            descripcion += f" | Corte Suprema: {cs}"
        yield {
            "fuente": "1ta",
            "rol": rol,
            "materia": ("Daño ambiental" if rol.startswith("D-") else
                        "Solicitudes SMA" if rol.startswith("S-") else
                        "Consultas SMA" if rol.startswith("C-") else "Reclamaciones"),
            "caratulado": titulo,
            "descripcion": descripcion,
            "region": region,
            # Es la fecha de la noticia, que el 1TA publica el día del fallo o
            # pocos días después: no tiene otra.
            "fecha_fallo": p["date"][:10],
            "resuelve": _resultado(titulo + " " + cuerpo[:400]),
            # El titular ya viene escrito por el tribunal.
            "titular": titulo,
            "resumen": _recorte(cuerpo),
            "url_pdf": None,
            # Con rol, la ficha de la causa en el portal público del tribunal.
            "url_expediente": (p["link"] if rol.startswith("1TA-") else
                               f"https://www.portaljudicial1ta.cl/sgc-web/ver-causa.html?rol={rol}"),
            "url_noticia": p["link"],
            "id_noticia": p["id"],
            "otras_noticias": [g[0]["id"] for g in grupo[1:]],
        }


def _resultado(t):
    t = t.lower()
    if re.search(r"\bacogi[óo]\b|se acoge|acoge la reclamaci", t):   return "acoge"
    if re.search(r"rechaz[óo]|se rechaza|desestim", t):              return "rechaza"
    if re.search(r"ratific|confirm|mantuvo|se confirma", t):         return "confirma"
    if re.search(r"anul[óo]|dej[óo] sin efecto|invalid", t):         return "anula"
    return None


FUENTES["1ta"] = primer_tribunal_ambiental


# --- Tercer Tribunal Ambiental (Valdivia: sur austral) --------------------
# Su tabla es la más rica de las tres: además de rol, carátula, fecha y PDF,
# publica quién redactó el fallo y bajo qué numeral del artículo 17 de la
# Ley 20.600 se conoció la causa. Ninguno de los otros dos tribunales lo hace.
URL_3TA = "https://3ta.cl/sentencias/"

MESES = {m: i for i, m in enumerate(
    "enero febrero marzo abril mayo junio julio agosto "
    "septiembre octubre noviembre diciembre".split(), 1)}

# 'de' antes del año es opcional: las conciliaciones escriben '18 de marzo 2026'.
_FECHA_LARGA = re.compile(r"(\d{1,2})\s+de\s+([a-záéíóú]+)\s+(?:del?\s+)?(\d{4})", re.I)


def _fecha_larga(txt):
    """'10 de septiembre de 2026' -> '2026-09-10'."""
    m = _FECHA_LARGA.search(txt or "")
    if not m:
        return None
    mes = MESES.get(unicodedata.normalize("NFKD", m.group(2).lower())
                    .encode("ascii", "ignore").decode()
                    .replace("setiembre", "septiembre"))
    if not mes:
        mes = MESES.get(m.group(2).lower())
    if not mes:
        return None
    try:
        return date(int(m.group(3)), mes, int(m.group(1))).isoformat()
    except ValueError:
        return None


def _competencia(txt):
    """'17N°3', '17 N°8 Ley 20.600.' -> '17 N°3', '17 N°8'."""
    m = re.search(r"17\s*N?\s*[°º]?\s*(\d{1,2})", _limpiar(txt))
    return f"17 N°{m.group(1)}" if m else None


# Seis listados, cada uno con sus columnas. Antes solo se leía el primero: las
# demandas por daño, las solicitudes y consultas de la SMA, las inadmisibilidades
# y las conciliaciones quedaban fuera. El orden importa: si un rol aparece en dos
# listados, manda el primero.
LISTADOS_3TA = (
    ("sentencias/", "Reclamaciones", None),
    ("sentencias/demandas/", "Daño ambiental", None),
    ("sentencias/solicitudes/", "Solicitudes SMA", None),
    ("sentencias/consultas/", "Consultas SMA", None),
    ("conciliaciones/", "Conciliación", "conciliación"),
    ("sentencias/inadmisibilidades/", "Inadmisibilidad", "inadmisible"),
)
_SOBRAS_3TA = ("Video Audiencia de Alegatos", "Síntesis", "Expediente electrónico",
               "Descarga", "Resolución", "Sentencia")


def _columnas(tabla):
    """Índice de cada columna según su encabezado, que cambia de un listado a otro."""
    cab = [_limpiar(th.get_text(" ")).lower() for th in tabla.select("thead th")]
    def col(*claves, defecto=None):
        return next((i for i, c in enumerate(cab) if any(k in c for k in claves)), defecto)
    rol = col("rol", defecto=1)
    return {"rol": rol,
            "caratula": col("carátula", "caratula", defecto=rol + 1),
            "fecha": col("fecha", defecto=rol + 2),
            "redactor": col("redactor"),
            "materia": col("materia"),
            "tipo": col("tipo de causa")}


_VIDEO = ("youtube.com", "youtu.be")


def _es_video(url):
    """Enlace a YouTube por su dominio, no por el texto: 'evil.com/?youtube.com' no cuenta."""
    host = (urlparse(url).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in _VIDEO)


def tercer_tribunal_ambiental(listados=LISTADOS_3TA):
    """Listados públicos de sentencias del 3TA (Valdivia). robots.txt: permitido."""
    vistos = set()
    for ruta, materia, resuelve in listados:
        soup = BeautifulSoup(_get(URL_3TA.replace("sentencias/", "") + ruta).text, "lxml")
        tabla = soup.find("table", class_="tablepress")
        if not tabla:
            continue
        c = _columnas(tabla)
        for fila in tabla.select("tbody tr"):
            celdas = fila.find_all("td")
            if len(celdas) <= max(v for v in (c["rol"], c["caratula"], c["fecha"]) if v is not None):
                continue
            # El 3TA alterna 'R-68-2022' y 'R 68-2022': se normaliza el separador.
            crudo = _limpiar(celdas[c["rol"]].get_text(" "))
            m = re.match(r"^([A-Z])\s*[-\s]\s*(\d+)\s*-\s*(\d{4})\b", crudo)
            if not m:
                continue
            rol = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
            if rol in vistos:
                continue
            vistos.add(rol)

            # Carátula + enlace a la sentencia + a veces vídeo de los alegatos.
            celda = celdas[c["caratula"]]
            pdf = video = None
            for a in celda.find_all("a", href=True):
                h = a["href"]
                if h.lower().endswith(".pdf") and not pdf:
                    pdf = h
                elif _es_video(h):
                    video = h
            if not pdf:   # las conciliaciones dejan el acta en la columna del rol
                pdf = next((a["href"] for a in celdas[c["rol"]].find_all("a", href=True)
                            if a["href"].lower().endswith(".pdf")), None)
            caratula = _limpiar(celda.get_text(" ")).replace("Sentencia " + rol, " ")
            # 'Rol Corte Suprema: 90-2024' es rastro de casación: va a la
            # descripción, no a la carátula.
            cs = re.search(r"Rol\s+Corte\s+Suprema:?\s*\d[\d.]*-\d{4}", caratula)
            caratula = re.sub(r"\s*Rol\s+Corte\s+Suprema.*$|\s*Video\s+Audiencia.*$", " ", caratula)
            for sobra in _SOBRAS_3TA:
                caratula = caratula.replace(sobra, " ")
            # El rol repetido al final ('... S-2-2014 renovación S-2-2014').
            caratula = _limpiar(re.sub(r"\s+[RDSC][\s-]\d{1,4}-\d{4}\b.*$", " ", caratula))
            expediente = next((a["href"] for a in celdas[c["rol"]].find_all("a", href=True)
                               if not a["href"].lower().endswith(".pdf")), None)
            def celda_txt(clave):
                i = c[clave]
                return _limpiar(celdas[i].get_text(" ")) if i is not None and i < len(celdas) else ""

            yield {
                "fuente": "3ta",
                "rol": rol,
                "materia": materia,
                "caratulado": caratula[:300],
                "descripcion": ((f"{celda_txt('tipo')}. " if c["tipo"] is not None else "") + caratula
                                + (f" | {cs.group(0)}" if cs else "")),
                "region": None,               # el 3TA no lo publica en la tabla
                "fecha_fallo": _fecha_larga(celda_txt("fecha")),
                # El 3TA no publica el resultado, salvo donde el listado mismo lo
                # dice: una inadmisibilidad o una conciliación.
                "resuelve": resuelve,
                "url_pdf": pdf,
                "url_expediente": expediente,
                "redactor": celda_txt("redactor") or None,
                "competencia": _competencia(celda_txt("materia")) if c["materia"] is not None else None,
                "video": video,
            }


FUENTES["3ta"] = tercer_tribunal_ambiental
