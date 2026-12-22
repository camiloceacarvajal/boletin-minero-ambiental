"""Clasificador minero, determinista y sin coste.

Dos listas: términos que por sí solos bastan (titulares mineros, faenas,
minerales) y términos ambiguos que solo cuentan si van acompañados. Así 'oro'
en 'Santuario El Oro' no arrastra el caso al boletín.
"""
import re

FUERTE = re.compile(r"""
 \bminer[ao]s?\b|\bminer[íi]a\b|faena\ minera|concesi[óo]n\ minera|
 relave|tranque\ de\ relave|dep[óo]sito\ de\ relaves|
 pila\ de\ lixiviaci|planta\ de\ beneficio|sondajes?\ de\ prospecci|
 prospecci[óo]n\ minera|exploraci[óo]n\ minera|
 rajo\ (abierto|open)|pirquin|
 codelco|collahuasi|pelambres|caserones|
 anglo\ american|antofagasta\ minerals|barrick|kinross|albemarle|
 \bsqm\b|lundin|quebrada\ blanca|ministro\ hales|
 chuquicamata|radomiro\ tomic|lomas\ bayas|
 pascua\ lama|el\ teniente|los\ bronces|mantos\ blancos|
 proyecto\ candelaria|candelaria\ 20\d\d|
 # 'Andina' y 'Salvador' son divisiones de Codelco, pero también aparecen en
 # 'Aguas Andinas' o en topónimos: exigen el prefijo que las identifica.
 divisi[óo]n\ (andina|salvador|el\ teniente|ministro\ hales|radomiro\ tomic|
               chuquicamata|gabriela\ mistral|andes|ventanas|el\ salvador)|
 codelco\ (andina|salvador|norte|ventanas)|
 compa[ñn][íi]a\ minera|sociedad\ contractual\ minera|\bscm\b|
 cat[óo]dos\ de\ cobre|concentrado\ de\ cobre
""", re.I | re.X)

# 'Sernageomin' no basta: informa sobre cualquier falla geológica, y con él
# entraba el relleno sanitario Santa Inés. La 'trashumancia minera' es una
# costumbre que se alega contra parques solares, no una faena.
NO_CUENTA = re.compile(r"trashumancia\s+minera", re.I)

# Nombres de faena que también son apellidos, topónimos o palabras corrientes:
# 'Edificio Centinela' (una multa por ruidos en Providencia), 'quebrada
# Escondida', la comuna de Sierra Gorda, el apellido Zaldívar, un 'botadero' de
# basura o un 'sondaje' de agua potable. Solo cuentan con contexto minero.
AMBIGUO = re.compile(r"""
 \bescondida\b|\bcandelaria\b|zald[íi]var|\bspence\b|\bcentinela\b|\bel\ abra\b|
 sierra\ gorda|gabriela\ mistral|\bteck\b|botadero|sondaje|salmuera
""", re.I | re.X)
CONTEXTO_MINERO = re.compile(
    r"\b(miner[aoí]\w*|minas?|faenas?|yacimiento|mineral\w*|cobre|litio|oro|"
    r"concentrado|c[áa]todos?|lixiviaci\w+|rajo|relaves?|tronadura|"
    r"prospecci\w+|divisi[óo]n|sernageomin|scm)\b", re.I)

# Una razón social que ES el giro basta por sí sola: 'Canteras Lonco S.A.' o
# 'Áridos y Constructora San Vicente Ltda.' no traen ninguna otra palabra de
# contexto, y en el 3TA la carátula es todo lo que se publica.
RAZON_SOCIAL = re.compile(
    r"\b(canteras?|[áa]ridos?|minera|min[ei]ra|carb[óo]n|extractora|"
    r"p[ée]treos?|lixiviaci[óo]n|metal[úu]rgica)\b[^,.;]{0,60}?"
    r"\b(s\.?\s?a\.?|ltda\.?|limitada|spa\b|e\.?i\.?r\.?l\.?|y\s+c[íi]a)", re.I)

# 'explotación' estaba en las dos listas y bastaba sola: colaba la explotación
# forestal o acuícola. Queda solo como contexto.
DEBIL = re.compile(r"\b(cobre|oro|plata|litio|hierro|molibdeno|salar|"
                   r"[áa]ridos?|canteras?)\b", re.I)
# 'proyecto' no informa: está en casi todo lo que pasa por el SEIA, y con él
# 'Santuario El Oro' o 'Mar del Plata' entraban al boletín.
CONTEXTO = re.compile(r"\b(extracci[óo]n|yacimiento|mineral|explotaci[óo]n|"
                      r"faena|planta|proces[oóa]\w*)\w*", re.I)


def es_minero(texto):
    t = NO_CUENTA.sub(" ", texto or "")
    if FUERTE.search(t) or RAZON_SOCIAL.search(t):
        return True
    if AMBIGUO.search(t) and CONTEXTO_MINERO.search(AMBIGUO.sub(" ", t)):
        return True
    return bool(DEBIL.search(t) and CONTEXTO.search(t))


def puntaje(texto):
    """Cuántas señales fuertes distintas: sirve para ordenar por 'cuán minero'."""
    t = texto or ""
    n = len({m.group(0).lower() for m in FUERTE.finditer(t)})
    return n + (1 if RAZON_SOCIAL.search(t) else 0)
