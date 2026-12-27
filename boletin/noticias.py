"""Qué cuenta una noticia del Primer Tribunal Ambiental y qué se decidió.

El 1TA no publica una tabla de sentencias: publica noticias. Una misma causa
puede tener cinco (ingreso, cautelar, sentencia, casación, cumplimiento) y solo
una es el fallo. Aquí se decide cuál, sin red y sin modelo de lenguaje, para que
cada regla se pueda probar con el titular que la motivó (ver pruebas.py).
"""
import re

SENTENCIA, CONCILIACION, CAUTELAR = "sentencia", "conciliacion", "cautelar"
AUTORIZACION, DESISTIMIENTO = "autorizacion", "desistimiento"
SUPREMA, TRAMITE = "suprema", "tramite"

# De más a menos definitivo: la ficha de la causa es la decisión de mayor rango
# y, entre iguales, la más reciente. La Corte Suprema no compite: es un hito de
# la misma causa, no el fallo del tribunal.
RANGO = {SENTENCIA: 5, CONCILIACION: 4, DESISTIMIENTO: 3, AUTORIZACION: 2, CAUTELAR: 1}

_VERBO = (r"rechaz(?:a|ó|an|aron)|acog(?:e|en|ió|ieron)|ratific(?:a|ó|an|aron)|"
          r"confirm(?:a|ó|an|aron)|anul(?:a|ó|an|aron)|invalid(?:a|ó)|desestim(?:a|ó|an)|"
          r"conden(?:a|ó|an)|respald(?:a|ó)|dej(?:a|ó|an)\s+sin\s+efecto|"
          r"dict(?:a|ó|an)\s+(?:la\s+|una\s+)?sentencia|absuelve|revoc(?:a|ó)|valid(?:a|ó)|"
          r"descart(?:a|ó)|(?:fue|es|son|fueron)\s+(?:rechaz|acog|anul|desestim)\w+")
DECIDE = re.compile(rf"\b(?:{_VERBO})\b", re.I)

# Titulares que dan el resultado sin nombrarlo: 'no logra revertir el rechazo',
# 'deberá pagar multa', 'ordena la realización de una consulta indígena'.
_IMPLICITO = re.compile(r"\bno\s+logr(?:a|ó)\b|\bdeber[áa]n?\b|\bresuelve\s+reclamaci|"
                        r"\bordena\b(?!\s+(?:medida\s+para|cumplimiento|diligencia))", re.I)

# Titulares que cuentan un trámite aunque traigan un verbo de decisión: lo que
# se 'acoge' es la admisión, y lo que se 'rechaza' lo rechazó otro servicio.
_TRAMITE = re.compile(
    r"a\s+tr[áa]mite|a\s+tramitaci|\badmit\w+|(?<!in)admisib|en\s+audiencia|audiencia\s+de|"
    r"\bimpugnan?\b|buscan?\s+(?:impugnar|anular|invalidar|revertir)|"
    r"\brecurren?\s+(?:ante|en\s+contra|contra)|\breclam(?:a|an|ó|aron)\b|"
    r"\bpresent(?:a|an|ó|aron)\b|\bsolicit(?:a|an|ó|aron)\b|interpone|interpus|"
    r"\brevisar[áa]n?\b|\bescuch(?:a|ó)\b|se\s+realiz|convoca|alegatos|"
    r"en\s+acuerdo\b|en\s+estudio|\binicia\b|diligencia|en\s+terreno|"
    r"revis(?:a|ó)\s+(?:avance|medida)|avances?\b|cumplimiento\s+de\s+(?:la\s+)?(?:sentencia|conciliaci)|"
    r"ordena\s+cumplimiento|reposici[óo]n|excepci[óo]n\s+de|cronograma|bases\s+de\s+conciliaci|"
    r"\brecibe\b|\bintegra\b|homolog|ministr[oa]\s+suplente|bolet[íi]n|"
    r"suspende\s+audiencia|no\s+recurrieron|expert\w+\s|seminario|charla|\bjura\b", re.I)

_SUPREMA = re.compile(r"corte\s+suprema|m[áa]ximo\s+tribunal|\bcs\b", re.I)
_CONCILIA = re.compile(r"(?:aprueba|aprob[óo])\s+(?:la\s+|el\s+)?(?:acuerdo\s+(?:de\s+)?)?(?:conciliaci[óo]n|avenimiento)", re.I)
_CAUTELAR = re.compile(r"cautelar|medidas?\s+provisional|suspensi[óo]n\s+temporal|suspender\s+(?:las\s+)?obras|\bparaliza(?:r|ción)?\b", re.I)
# La medida la dicta un ministerio o la SMA, no el tribunal.
_AJENA = re.compile(r"^\W*(?:ministerio|superintendencia|sma\b|sea\b|gobierno)[^,;:]{0,60}"
                    r"\b(?:dicta|establece|aprueba|formula|ordena)", re.I)
# 'Acoge la solicitud de X y autoriza...' decide sobre una medida vigente.
_ALZA = re.compile(r"(?:acog|rechaz)\w+\s+(?:parcialmente\s+)?(?:la\s+)?(?:solicitud|petici[óo]n)", re.I)
_DISPONE = re.compile(
    rf"\b(?:{_VERBO}|decret(?:a|ó)|dict(?:a|ó)|mantiene|mantuvo|extiende|extendi[óo]|alza|alz[óo]|"
    r"levanta|ordena|orden[óo]|concede|renueva|modifica|impone)\b", re.I)
_CAUTELAR_CUERPO = re.compile(r"(?:decret|dict|orden|conced)\w+[^.]{0,80}medidas?\s+cautelar|"
                              r"medida\s+cautelar\s+que\s+(?:proh[íi]be|ordena|paraliza|suspende)", re.I)
_AUTORIZA = re.compile(r"\b(?:autoriz(?:a|ó)|aprueba|aprobar)\b.{0,60}\b(?:clausura|paraliza|detenci|suspensi|medida|desmantel)", re.I)
_DESISTE = re.compile(r"desist(?:e|en|i[óo]|imiento)|\bretir(?:a|ó)\s+(?:la\s+)?(?:demanda|reclamaci)", re.I)
_CUERPO_SENTENCIA = re.compile(
    r"en\s+(?:la\s+)?sentencia\s+dictada|dict[óo]\s+(?:una\s+|la\s+)?sentencia|"
    r"(?:mediante|a\s+trav[ée]s\s+de|por)\s+(?:una\s+)?sentencia|en\s+(?:un\s+)?fallo\s+(?:un[áa]nime|dividido)|"
    r"(?:rechaz|acogi|desestim)[óo]\s+(?:parcialmente\s+|en\s+parte\s+)?(?:la|el|una)s?\s+(?:reclam|demanda)|"
    r"sentencia\s+del\s+(?:primer\s+)?tribunal", re.I)


def tipo(titulo, cuerpo=""):
    """Qué clase de noticia es, por su titular; el cuerpo solo desempata."""
    if _AJENA.search(titulo):
        return TRAMITE
    if _SUPREMA.search(titulo):
        hay = DECIDE.search(titulo) or re.search(r"inadmisib|a\s+firme|desist", titulo, re.I)
        return SUPREMA if hay and not re.search(r"no\s+recurrieron|a\s+tr[áa]mite", titulo, re.I) else TRAMITE
    if _CONCILIA.search(titulo) or (re.match(r"\W*acuerdo\s+de\s+conciliaci", titulo, re.I)
                                    and re.search(r"aprob[óo]", cuerpo[:700], re.I)):
        return CONCILIACION
    # 'Se rechaza demanda ... pero se dictan medidas cautelares' es la sentencia.
    if re.search(r"(?:rechaz|acog)\w*\s+(?:parcialmente\s+)?(?:la\s+)?(?:demanda|reclamaci)", titulo, re.I) \
            and not _TRAMITE.search(titulo):
        return SENTENCIA
    if _AUTORIZA.search(titulo) and not _TRAMITE.search(titulo):
        return AUTORIZACION
    if _CAUTELAR.search(titulo) and not re.search(r"en\s+audiencia|audiencia\s+de|revisar[áa]|en\s+estudio|"
                                                  r"verificar|solicit(?:a|an|ó)\b", titulo, re.I):
        return CAUTELAR if _DISPONE.search(titulo) else TRAMITE
    if _ALZA.search(titulo) and re.search(r"medidas?\s+cautelar|paralizaci", cuerpo[:700], re.I):
        return CAUTELAR
    if re.search(r"\bresuelve\s+reclamaci", titulo, re.I):
        return SENTENCIA
    if _TRAMITE.search(titulo):
        return TRAMITE
    if _DESISTE.search(titulo):
        return DESISTIMIENTO
    if _IMPLICITO.search(titulo):
        # 'Ordena a X detener la extracción' es una cautelar si el cuerpo lo dice.
        return CAUTELAR if _CAUTELAR_CUERPO.search(cuerpo[:700]) else SENTENCIA
    if DECIDE.search(titulo) or re.search(r"\bsentencia\b", titulo, re.I):
        return SENTENCIA
    return SENTENCIA if _CUERPO_SENTENCIA.search(cuerpo[:700]) else TRAMITE


# --- Resultado ------------------------------------------------------------
_PARTE = re.compile(
    r"acog\w+\s+(?:parcialmente|en\s+parte|de\s+forma\s+parcial)|parcialmente\s+acogid|"
    r"(?:rechaz|anul|invalid)\w+\s+parcialmente|deja\s+sin\s+efecto\s+parcialmente", re.I)
_REGLAS = (
    ("acoge", re.compile(
        r"(?<!no )\bacog(?:e|en|ió|ieron|er|iendo)\b(?!\s+a\s+tr)|\bconden(?:a|ó|ar)\b|\banul(?:a|ó|ar)\b|"
        r"\bdej(?:a|ó|ar|ando)\s+sin\s+efecto\b|\binvalid(?:a|ó)\b|"
        r"(?:fue|es|son|fueron)\s+(?:acog|anul)\w+(?!\s+a\s+tr)", re.I)),
    ("rechaza", re.compile(
        r"\brechaz(?:a|ó|an|aron|ar|ando)\b|\bdesestim(?:a|ó|ar|ando)\b|no\s+acog(?:e|ió)\b|"
        r"\bdescart(?:a|ó)\b|(?:fue|es|son|fueron)\s+(?:rechaz|desestim)\w+|\bno\s+logr(?:a|ó)\b|"
        r"\bconfirm(?:a|ó|an|ar)\b|\bratific(?:a|ó|an|ar)\b|\brespald(?:a|ó)\b|\bvalid(?:a|ó)\b", re.I)),
)


def _primero(t):
    """La regla que aparece ANTES en el texto: 'rechazó la reclamación y dejó
    firme la multa que anuló...' es un rechazo, no una anulación."""
    if _PARTE.search(t):
        return "acoge en parte"
    halla = [(m.start(), n) for n, rx in _REGLAS if (m := rx.search(t))]
    return min(halla)[1] if halla else None


# Lo que importa de una casación es qué pasa con el fallo del tribunal, no si el
# recurso 'se rechaza': dicho así parecería que se rechazó la reclamación.
_CASACION = tuple((n, re.compile(p, re.I)) for n, p in (
    ("conciliación", r"conciliaci|avenimiento"),
    ("desistimiento", r"desist"),
    ("inadmisible", r"inadmisib"),
    ("revoca", r"\b(?:revoc|anul|invalid|deja\s+sin\s+efecto)"),
    ("confirma", r"ratific|confirm|respald|mantiene|a\s+firme|rechaz"),
))
_FALLO_RECURRIDO = re.compile(r"\b(?:que|cual)\s+(?:hab[íi]a\s+)?(no\s+)?(rechaz|acog|desestim|anul)\w+", re.I)


def fallo_recurrido(titulo, cuerpo=""):
    """Qué había decidido el 1TA, contado por la noticia de la casación."""
    m = _FALLO_RECURRIDO.search(f"{titulo} {cuerpo[:900]}")
    if not m:
        return None
    return "rechaza" if m.group(1) or m.group(2).lower() in ("rechaz", "desestim") else "acoge"


def resultado(titulo, cuerpo="", clase=SENTENCIA):
    """Qué decidió el tribunal, en un vocabulario cerrado (ver sitio.RESULTADOS)."""
    if clase == CONCILIACION:
        return "conciliación"
    if clase == AUTORIZACION:
        return "autoriza"
    if clase == CAUTELAR:
        return "cautelar"
    if clase == DESISTIMIENTO:
        return "desistimiento"
    if clase == SUPREMA:
        return next((n for n, rx in _CASACION if rx.search(titulo)), None)
    t = re.sub(r"\s+", " ", titulo)
    return _primero(t) or _primero(cuerpo[:700]) or None


# --- Rol -------------------------------------------------------------------
_ROL = re.compile(r"\b([RDSC])[\s\-]*N?[°º]?\s*0*(\d{1,4})[\s\-]+(\d{4})\b")
_ROL_PORTAL = re.compile(r"ver-causa\.html\?rol=([RDSC])-0*(\d{1,4})-(\d{4})", re.I)
# Los expedientes sancionatorios de la SMA usan la misma forma que los roles del
# tribunal ('Res. Ex. N° 12/Rol D-095-2017'): se reconocen por lo que los rodea.
_ES_DE_LA_SMA = re.compile(
    r"(?:res(?:oluci[óo]n)?\.?\s*(?:ex(?:enta)?\.?)?[^.]{0,30}/\s*(?:rol\s+)?|sancionatorio\s+(?:rol\s+)?|"
    r"expediente\s+(?:sancionatorio\s+)?(?:rol\s+)?|procedimiento\s+(?:sancionatorio\s+)?(?:rol\s+)?)$", re.I)


def _es_del_tribunal(letra, num, anno):
    """¿Rol del tribunal, o expediente sancionatorio de la SMA?

    La SMA numera los suyos igual ('Rol D-118-2021'). El tribunal abrió en 2017 y
    va en su demanda N.º 40 en 2026; la SMA pasa de cien cada año.
    """
    return int(anno) >= 2017 and (letra.upper() != "D" or int(num) <= 60)


def _norm(m):
    return f"{m.group(1).upper()}-{int(m.group(2))}-{m.group(3)}"


# Las noticias recientes cierran con 'Causa (Rol) R-147-2025': lo escribe el
# tribunal como ficha de la nota y manda sobre todo lo demás.
_CAUSA = re.compile(r"causa\s*\(?\s*rol\s*\)?\s*:?\s*(?:N[°º]\s*)?" + _ROL.pattern, re.I)


def roles(titulo, cuerpo, crudo=""):
    """(rol principal o None, todos los roles del tribunal que nombra).

    Manda el enlace al portal judicial: lo pone el tribunal y siempre es un rol
    suyo. El texto solo decide cuando no hay enlace, y descarta los expedientes
    de la Superintendencia.
    """
    portal = [_norm(m) for m in _ROL_PORTAL.finditer(crudo) if _es_del_tribunal(*m.groups())]
    texto = []
    for fuente in (titulo, cuerpo):
        for m in _ROL.finditer(fuente):
            r = _norm(m)
            cero = re.search(r"-0\d", m.group(0))
            if cero or not _es_del_tribunal(*m.groups()) or _ES_DE_LA_SMA.search(fuente[max(0, m.start() - 45):m.start()]):
                continue
            texto.append(r)
    todos = list(dict.fromkeys(portal + texto))
    al_final = list(_CAUSA.finditer(cuerpo[-400:]))
    if al_final and (r := _norm(al_final[-1])) in todos:
        principal = r
    elif portal:
        # Una nota sobre la causa de 2025 suele enlazar también la de 2021 que
        # la precede: manda el año más nuevo y, entre iguales (causas
        # acumuladas), la que el texto nombra primero.
        nuevo = max(r[-4:] for r in portal)
        del_ano = [r for r in portal if r.endswith(nuevo)]
        principal = next((r for r in texto if r in del_ano), del_ano[0])
    else:
        principal = texto[0] if texto else None
    return principal, todos
