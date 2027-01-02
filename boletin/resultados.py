"""Un solo vocabulario de resultados para los tres tribunales.

Cada tribunal escribe el resultado a su manera ('rechaza ver', 'autoriza por 30
días corridos', una frase entera en una noticia). Contarlos juntos exige llevarlos
al mismo puñado de nombres, y distinguir 'no lo dice la fuente' de 'es otra cosa'.
"""
import re

# clave -> (nombre visible, color de la ficha, qué significa)
RESULTADOS = {
    "acoge": ("Acoge", "acoge", "Da la razón a quien reclamó o demandó."),
    "acoge en parte": ("Acoge en parte", "acoge", "Da la razón solo en algunos puntos."),
    "rechaza": ("Rechaza", "rechaza", "Mantiene el acto reclamado o desecha la demanda."),
    "conciliación": ("Conciliación", "acuerdo", "Las partes acuerdan y el tribunal lo aprueba; vale como sentencia."),
    "autoriza": ("Autoriza medida", "medida", "Autoriza una medida urgente pedida por la SMA."),
    "cautelar": ("Medida cautelar", "medida", "Decide una medida provisoria; la causa sigue."),
    "desistimiento": ("Desistimiento", "otro", "Quien reclamó se retira; no hay pronunciamiento de fondo."),
    "inadmisible": ("Inadmisible", "otro", "No entra a revisar el fondo."),
    "confirma": ("Confirma el fallo", "otro", "La Corte Suprema deja en pie lo que decidió el tribunal."),
    "revoca": ("Revoca el fallo", "otro", "La Corte Suprema cambia lo que decidió el tribunal."),
    "otro": ("Otro", "otro", "Resultado que no calza en las categorías anteriores."),
    None: ("Sin dato", "sin-dato", "La fuente no publica el resultado en su listado."),
}

# El orden es la regla: lo específico antes que lo general ('acoge parcialmente'
# antes que 'acoge'; 'no acoge' antes que 'acoge').
_REGLAS = (
    ("otro", r"rechaza\s+(?:la\s+)?(?:excepci|extempor)\w+(?!.*acoge)"),
    ("conciliación", r"conciliaci|avenimiento|transacci|aprueba\s+(?:el\s+)?acuerdo"),
    ("desistimiento", r"desist|abandono"),
    ("inadmisible", r"inadmisib|incompetencia\s+absoluta|acoge\s+(?:la\s+)?(?:excepci|alegaci)\w+\s+de\s+incompeten"),
    ("acoge en parte", r"acog\w*\s+(?:\w+\s+){0,3}?(?:parcial|en\s+parte)|parcialmente"),
    ("rechaza", r"\bno\s+(?:acoge|ha\s+lugar|autoriza)|\brechaz|\bdesestim|\bconfirma\b"),
    ("acoge", r"\bacog|\banula|\binvalid|deja\s+sin\s+efecto|\bcondena\b"),
    ("autoriza", r"autoriz|^aprueba$|aprueba\s+(?:la\s+)?sanci|clausura|renovaci"),
    ("cautelar", r"cautelar|medida\s+provisional"),
)
_REGLAS = tuple((n, re.compile(p, re.I)) for n, p in _REGLAS)


def normalizar(txt):
    """'rechaza la reclamación, no condena en costas' -> 'rechaza'."""
    t = re.sub(r"\s+", " ", txt or "").strip()
    # 'ver' (el texto de un enlace) o una fecha suelta no son un resultado.
    if not t or t.lower() == "ver" or re.fullmatch(r"[\d/.\- ]+", t):
        return None
    if t in RESULTADOS:
        return t
    return next((n for n, rx in _REGLAS if rx.search(t)), "otro")


def nombre(clave):
    return RESULTADOS.get(clave, RESULTADOS["otro"])[0]


def color(clave):
    return RESULTADOS.get(clave, RESULTADOS["otro"])[1]
