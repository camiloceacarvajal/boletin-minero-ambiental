"""Índice de normas citadas, extraído del texto íntegro de la sentencia.

Esta es la ventaja estructural sobre un boletín redactado a mano: quien resume
teclea las normas que recuerda; quien tiene el PDF las extrae todas. Permite
preguntar "qué fallos aplican el art. 17 N°3 de la Ley 20.600" y responder.
"""
import re
from collections import Counter

# Leyes chilenas por número, con o sin 'N°'. 'Decreto Ley 3.557' no es una ley:
# lo cuenta DL, y sin el lookbehind se contaba dos veces.
LEY = re.compile(r"(?<!Decreto )\bLey\s*(?:N\s*[°º]?\s*)?(\d{1,3}\.?\d{3})\b", re.I)
# Los D.L. van de 1 a 3.xxx y se escriben con punto de miles: '3.557' era 'D.L. 3'.
DL = re.compile(r"\b(?:D\.?L\.?|Decreto\s+Ley)\s*(?:N\s*[°º]?\s*)?(\d\.\d{3}|\d{1,4})\b", re.I)
DS = re.compile(r"\b(?:D\.?S\.?|Decreto\s+Supremo)\s*(?:N\s*[°º]?\s*)?(?!0\b)(\d{1,4})\s*(?:/\s*(\d{4}))?", re.I)
# 'artículo 17', 'artículos 17 y 18', y también la abreviatura 'art. 17' / 'arts. 17',
# que es como más se cita en los fallos y antes no se contaba.
ART = re.compile(r"\b(?:art[íi]culos?|arts?\.)\s*(\d{1,4})\s*(?:(bis|ter|qu[áa]ter)\b)?"
                 r"(?:\s*N\s*[°º]?\s*(\d{1,2}))?", re.I)

# A qué cuerpo legal pertenece el artículo: lo que viene justo después,
# 'de la Ley N° 20.600', 'de la LOSMA', 'del Código de Aguas'... Sin esto el
# art. 17 de la Ley 20.600 y el de la Ley 19.300 se sumaban como uno solo.
_DE_QUE_LEY = re.compile(
    r"^[\s\w°º,]{0,40}?\b(?:de\s+la|del)\s+(?:"
    r"Ley\s*(?:N\s*[°º]?\s*)?(?P<ley>\d{1,3}\.?\d{3})|"
    r"(?P<losma>LOSMA|Ley\s+Org[áa]nica\s+de\s+la\s+Superintendencia)|"
    r"(?P<cod>C[óo]digo\s+(?:de\s+Aguas|de\s+Miner[íi]a|Civil|de\s+Procedimiento\s+Civil|Penal))|"
    r"(?P<cpr>Constituci[óo]n)|"
    r"(?P<rseia>Reglamento\s+del\s+(?:SEIA|Sistema\s+de\s+Evaluaci[óo]n)|RSEIA))", re.I)
_COD_CORTO = {"aguas": "C. de Aguas", "miner": "C. de Minería", "civil": "C. Civil",
              "procedimiento": "CPC", "penal": "C. Penal"}


def _ley_del_articulo(cola):
    m = _DE_QUE_LEY.search(cola)
    if not m:
        return None
    if m.group("ley"):
        return f"Ley {_norm(m.group('ley'))}"
    if m.group("losma"):
        return "LOSMA"
    if m.group("cpr"):
        return "Constitución"
    if m.group("rseia"):
        return "RSEIA"
    cod = m.group("cod").lower()
    return next((v for k, v in _COD_CORTO.items() if k in cod), m.group("cod"))

# Cuerpos legales por nombre corto -> etiqueta canónica
CUERPOS = {
    r"c[óo]digo civil": "Código Civil",
    r"c[óo]digo de procedimiento civil|\bcpc\b": "CPC",
    r"c[óo]digo procesal penal|\bcpp\b": "CPP",
    r"c[óo]digo penal": "Código Penal",
    r"c[óo]digo del trabajo": "Código del Trabajo",
    r"c[óo]digo de aguas": "Código de Aguas",
    r"c[óo]digo de miner[íi]a": "Código de Minería",
    r"c[óo]digo tributario": "Código Tributario",
    r"constituci[óo]n pol[íi]tica": "Constitución",
    # Los fallos la nombran una vez por su número y después solo por la sigla.
    r"\blosma\b|ley org[áa]nica de la superintendencia": "Ley 20.417 · LOSMA",
}

# Las leyes que de verdad importan en lo ambiental-minero
CONOCIDAS = {
    "19.300": "Ley 19.300 · Bases del Medio Ambiente",
    "20.600": "Ley 20.600 · Tribunales Ambientales",
    "20.417": "Ley 20.417 · LOSMA",
    "19.880": "Ley 19.880 · Bases de Procedimiento Administrativo",
    "18.575": "Ley 18.575 · Bases de la Administración",
    "20.920": "Ley 20.920 · Ley REP",
    "19.253": "Ley 19.253 · Ley Indígena",
    "21.600": "Ley 21.600 · SBAP",
    "18.248": "Ley 18.248 · Código de Minería",
    "18.097": "Ley 18.097 · Concesiones Mineras",
    "21.210": "Ley 21.210 · Modernización Tributaria",
    "19.496": "Ley 19.496 · Protección al Consumidor",
}


def _norm(n):
    """'20600' y '20.600' son la misma ley."""
    n = n.replace(".", "")
    return f"{n[:-3]}.{n[-3:]}" if len(n) > 3 else n


# El OCR casi nunca lee el '°': 'Ley N” 20.600', 'Ley N*% 19,300', 'art. 17 N* 3'.
_GRADO_OCR = re.compile(r"\bN\s?[°º*”“\"%?'’]{1,3}\s?(?=\d)")
_LEY_COMA = re.compile(r"(\bLey\s+(?:N°\s*)?\d{2}),(?=\d{3}\b)", re.I)


def _sin_ruido_ocr(texto):
    return _LEY_COMA.sub(r"\1.", _GRADO_OCR.sub("N° ", texto))


def extraer(texto, minimo=None):
    """Normas citadas al menos `minimo` veces, de la más citada a la menos.

    En una sentencia larga se piden dos menciones, para no indexar una ley que
    solo aparece de paso; una resolución de pocas páginas las nombra una vez.
    """
    if not texto:
        return []
    if minimo is None:
        minimo = 2 if len(texto) > 25_000 else 1
    texto = _sin_ruido_ocr(texto)
    cuenta = Counter()

    for m in LEY.finditer(texto):
        n = _norm(m.group(1))
        cuenta[CONOCIDAS.get(n, f"Ley {n}")] += 1
    for m in DL.finditer(texto):
        cuenta[f"D.L. {m.group(1)}"] += 1
    # 'D.S. 30/2012' la primera vez y 'D.S. 30' después: es el mismo decreto.
    decretos = [m.groups() for m in DS.finditer(texto)]
    anios = {}
    for num, anio in decretos:
        if anio:
            anios.setdefault(num, Counter())[anio] += 1
    for num, anio in decretos:
        if not anio and len(anios.get(num, ())) == 1:
            anio = next(iter(anios[num]))
        cuenta[f"D.S. {num}/{anio}" if anio else f"D.S. {num}"] += 1
    for patron, etiqueta in CUERPOS.items():
        n = len(re.findall(patron, texto, re.I))
        if n:
            cuenta[etiqueta] += n

    return [n for n, c in cuenta.most_common(12) if c >= minimo]


def articulos(texto, tope=8):
    """Los artículos más invocados, como 'art. 17 N° 3 · Ley 20.600'.

    Un fallo nombra la ley completa la primera vez ('artículo 17 N° 3 de la Ley
    N° 20.600') y después abrevia ('el artículo 17 N° 3'). Se cuentan todas las
    menciones y se les atribuye la ley con que más veces apareció ese artículo
    en el mismo documento.
    """
    if not texto:
        return []
    texto = _sin_ruido_ocr(texto)
    cuenta, leyes = Counter(), {}
    for m in ART.finditer(texto):
        num, suf, ordinal = m.group(1), m.group(2), m.group(3)
        et = f"art. {num}"
        if suf: et += f" {suf.lower()}"
        if ordinal: et += f" N° {ordinal}"
        cuenta[et] += 1
        ley = _ley_del_articulo(texto[m.end(): m.end() + 90])
        if ley:
            leyes.setdefault(et, Counter())[ley] += 1
    salida = []
    for et, c in cuenta.most_common(tope):
        if c < 3:
            break
        ley = leyes.get(et)
        salida.append(f"{et} · {ley.most_common(1)[0][0]}" if ley else et)
    return salida


# --- rastro de la Corte Suprema -------------------------------------------
# Algunos PDF del 2TA traen anexado el fallo de casación de la CS sobre la
# propia sentencia. Es la única vía legítima que tenemos a texto de la Corte:
# juris.pjud.cl está cerrado por robots.txt y reCAPTCHA.
_CS_ANEXADO = re.compile(
    r"Pronunciad[oa] por la (Primera|Segunda|Tercera|Cuarta) Sala de la Corte Suprema", re.I)
_CS_CITADA = re.compile(
    r"Corte Suprema[^.]{0,80}?\bRol\b[^.]{0,40}?(\d{1,6})[\s\-]+(\d{4})", re.I)


# El propio listado del 2TA rotula la causa cuando la Corte ya falló, y a veces
# con el rol de la casación. Sale gratis y no necesita el PDF ni OCR.
_CS_LISTADO = re.compile(
    r"[Ss]entencia de la (Excma?\.?|Excelent[íi]sima) Corte Suprema"
    r"(?:[^.]{0,90}?rol\s*N?[°º]?\s*([\d.]{1,9})\s*[-–]?\s*(\d{4}))?", re.I)


# Del rastro más rico al más pobre. El curado puede traer 'anexada' —sale del
# PDF, que en integración continua no está— y el listado solo 'casación rol';
# hay que quedarse con el mejor de los dos, no con el último que se calculó.
_RANGO_CS = ("anexada", "casación rol", "resuelta en casación", "citada")


def _rango_cs(v):
    if not v:
        return len(_RANGO_CS)
    return next((i for i, p in enumerate(_RANGO_CS) if v.startswith(p)), len(_RANGO_CS) - 1)


def mejor_cs(a, b):
    """El más informativo de dos rastros de la Corte Suprema."""
    return a if _rango_cs(a) <= _rango_cs(b) else b


def corte_suprema(texto, descripcion=None):
    """Rastro de la Corte Suprema sobre esta causa.

    'anexada' -> el fallo de casación viene dentro del PDF
    'confirmada en casación' -> el tribunal lo anuncia en su listado
    'citada' -> solo se invoca jurisprudencia de la Corte
    """
    if texto:
        m = _CS_ANEXADO.search(texto)
        if m:
            return f"anexada · {m.group(1)} Sala"
    # El 1TA no tiene listado: el raspador anota la noticia de la Corte.
    if "| Corte Suprema:" in (descripcion or ""):
        return "resuelta en casación"
    # El 3TA publica el rol de la Corte junto a la carátula.
    m = re.search(r"Rol\s+Corte\s+Suprema:?\s*(\d[\d.]*)-(\d{4})", descripcion or "")
    if m:
        return f"casación rol {m.group(1)}-{m.group(2)}"
    m = _CS_LISTADO.search(descripcion or "")
    if m:
        if m.group(2):
            rol = m.group(2).strip(".").replace(".", "")   # '117.379.' -> '117379'
            return f"casación rol {_norm(rol) if len(rol) > 3 else rol}-{m.group(3)}"
        return "resuelta en casación"
    if texto and _CS_CITADA.search(texto):
        return "citada"
    return None
