"""Detalle minero de cada fallo: quién, qué mineral, qué faena, dónde.

Todo sale de lo que el tribunal publica en su listado —carátula, descripción,
titular— y, si está, del texto íntegro. Determinista y sin coste, como el
clasificador: un diccionario de empresas y faenas chilenas y unas pocas reglas.

  empresa   grupo minero normalizado ('Codelco', 'BHP', 'SQM'...). Si no es uno
            de los conocidos, la razón social tal como aparece ('Minera X').
  mineral   lo que se extrae: cobre, litio, oro, hierro, áridos...
  faena     de qué trata el conflicto: relaves, agua y salares, fundición...
  proyecto  el nombre del proyecto evaluado, si el listado lo trae entre comillas.
  comuna    la primera comuna reconocible.
  region_n  la región normalizada, para ordenar de norte a sur.
"""
import re
import unicodedata

# --- empresas ---------------------------------------------------------------
# (nombre canónico, patrón, mineral por defecto). El orden importa: gana el
# primero que aparece en el texto, no el primero de la lista.
EMPRESAS = [
    ("Codelco", r"codelco|corporaci[óo]n nacional del cobre|divisi[óo]n (?:andina|el teniente|"
                r"chuquicamata|radomiro tomic|ministro hales|gabriela mistral|el salvador|salvador|ventanas)",
     "cobre"),
    ("BHP", r"\bbhp\b|minera escondida|\bescondida\b(?= ?(?:ltda|limitada|minera))|minera spence|"
            r"pampa norte|cerro colorado", "cobre"),
    ("Antofagasta Minerals", r"antofagasta minerals|los pelambres|minera centinela|minera zald[íi]var|"
                             r"antucoya|minera esperanza|el tesoro", "cobre"),
    ("SQM", r"\bsqm\b|soquimich|sociedad qu[íi]mica y minera", "litio"),
    ("Albemarle", r"albemarle|rockwood", "litio"),
    ("Anglo American", r"anglo american|los bronces|el soldado|fundici[óo]n chagres", "cobre"),
    ("Collahuasi", r"collahuasi", "cobre"),
    ("Lundin Mining", r"lundin|minera candelaria|proyecto candelaria|candelaria 20\d\d|ojos del salado|"
                      r"alcaparrosa|caserones|minera lumina", "cobre"),
    # 'Maricunga' a secas es también el salar del litio: solo la minera cuenta.
    ("Kinross", r"kinross|minera maricunga|contra maricunga|pozos de maricunga|proyecto refugio|"
                r"la coipa|mantos de oro", "oro"),
    ("Barrick", r"barrick|pascua[ -]lama|minera nevada", "oro"),
    ("Teck", r"\bteck\b|quebrada blanca|carmen de andacollo", "cobre"),
    ("CAP · CMP", r"compa[ñn][íi]a minera del pac[íi]fico|\bcmp\b|cap miner[íi]a|cerro negro norte|"
                  r"minera hierro atacama|el romeral|los colorados", "hierro"),
    ("Capstone", r"capstone|mantos copper|mantos blancos|mantoverde|mantos verde", "cobre"),
    ("Sierra Gorda SCM", r"kghm|sierra gorda s\.?c\.?m|minera sierra gorda", "cobre"),
    ("Glencore", r"glencore|lomas bayas|altonorte|alto norte", "cobre"),
    ("Freeport", r"freeport|minera el abra|contractual minera el abra", "cobre"),
    ("Gold Fields", r"gold fields|salares norte", "oro"),
    ("Enami", r"\benami\b|empresa nacional de miner[íi]a|paipote|hern[áa]n videla lira", "cobre"),
    ("Andes Iron (Dominga)", r"andes iron|dominga", "hierro"),
    ("Minera Tres Valles", r"tres valles", "cobre"),
    ("Minera Florida", r"minera florida", "oro"),
    ("Fénix Gold", r"f[ée]nix gold", "oro"),
    ("Quiborax", r"quiborax", "boratos"),
    ("Minera Playa Verde", r"playa verde", "cobre"),
    ("Atacama Kozan", r"atacama kozan", "cobre"),
    ("Pampa Camarones", r"pampa camarones", "cobre"),
    ("Los Andes Copper", r"los andes copper|vizcachitas", "cobre"),
    ("NX Uno de Peine", r"\bnx uno\b|minera nx\b|nx de peine", "litio"),
    ("Sonami (gremio)", r"sociedad nacional de miner[íi]a|\bsonami\b", None),
    ("Comercializadora de Carbón", r"comercializadora de carb[óo]n", "carbón"),
    ("ATI (puerto de concentrados)", r"\bATI\b|antofagasta terminal internacional", None),
]
# 'ATI' es una sigla: en minúsculas sería parte de cualquier palabra.
_EMPRESAS = [(n, re.compile(p, 0 if "ATI" in p else re.I), m) for n, p, m in EMPRESAS]

# Razón social minera que no está en la lista: 'Minera Mantos de Oro',
# 'Sociedad Contractual Minera X', 'Canteras Lonco S.A.'. Con mayúscula, para no
# tomar 'minera' de una frase cualquiera.
_RAZON = re.compile(
    r"\b((?:Compa[ñn][íi]a|Sociedad(?: Contractual)?|Empresa)\s+Minera|Minera|Canteras?|"
    r"[ÁA]ridos)\s+((?:(?:de|del|y|la|los|las)\s+)?[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ\-]+"
    r"(?:\s+(?:(?:de|del|y|la|los|las)\s+)?[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ\-]+){0,3})")
_NO_EMPRESA = re.compile(r"^(?:Mina|Minera|Región|Regi[óo]n|Ley|Res|SMA|SEA|Tribunal|Corte|"
                         r"Superintendencia|Servicio|Comit[ée]|Comisi[óo]n|Primer|Segundo|Tercer)\b")

# --- minerales --------------------------------------------------------------
MINERALES = [
    ("cobre", r"\bcobre\b|cupr[íi]fer|c[áa]todos|concentrado de cobre|sulfuros|[óo]xidos de cobre"),
    ("litio", r"\blitio\b|carbonato de litio|salmuera"),
    ("oro", r"\boro\b|aur[íi]fer"),
    # 'Quebrada La Plata' es un lugar, no un mineral.
    ("plata", r"(?<![Ll]a\s)\bplata\b"),
    ("hierro", r"\bhierro\b|magnetita|hematita|pellets"),
    ("molibdeno", r"molibdeno"),
    ("yodo y nitratos", r"\byodo\b|nitrat|caliche"),
    ("carbón", r"\bcarb[óo]n\b(?! activado)"),
    ("áridos", r"[áa]ridos|canteras?\b|extracci[óo]n de (?:arena|ripio|grava)|\bripio\b"),
    ("boratos", r"borat|ulexita|b[óo]rax"),
    # '\bcaliza\b' con borde: sin él, 'fiscalización' contaba como caliza.
    ("no metálicos", r"\bcaliza\b|carbonato de calcio|\byeso\b|puzolana|diatomita|\bcaol[íi]n"),
]
_MINERALES = [(n, re.compile(p, re.I)) for n, p in MINERALES]

# --- faena / tema del conflicto ---------------------------------------------
FAENAS = [
    ("Relaves", r"relave|tranque|embalse de relaves"),
    ("Agua y salares", r"acu[íi]fero|extracci[óo]n de aguas?|aguas subterr[áa]neas|derechos de "
                       r"aprovechamiento|desalad|desaliniza|agua de mar|\bsalar|\bvegas?\b|bofedal|"
                       r"humedal|caudal|recurso h[íi]drico|napa"),
    ("Rajo y mina", r"\brajo\b|mina subterr[áa]nea|explotaci[óo]n minera|yacimiento|tronadura|"
                    r"botadero|lastre|expansi[óo]n de (?:la )?mina|continuidad operacional|"
                    r"\bmina\b"),
    ("Planta y procesos", r"planta de beneficio|concentradora|lixiviaci|chancado|flotaci|"
                          r"electro-?obtenci|sx-?ew|planta de (?:sulfuros|[óo]xidos|procesos)"),
    ("Fundición y emisiones", r"fundici[óo]n|refiner[íi]a|emisiones|di[óo]xido de azufre|\bso2\b|"
                              r"material particulado|ars[ée]nico|calidad del aire|\bmp10\b"),
    ("Exploración", r"prospecci|exploraci[óo]n|sondaje"),
    ("Cierre de faena", r"cierre de faena|plan de cierre|cierre definitivo|abandono"),
    ("Transporte y puertos", r"concentraducto|mineroducto|\bpuerto\b|portuari|terminal mar[íi]tim|"
                             r"embarque|ferrocarril|transporte de"),
    ("Áridos y cauces", r"[áa]ridos|cantera|extracci[óo]n de arena|\bcauce|lecho del r[íi]o"),
    ("Pueblos indígenas", r"ind[íi]gena|consulta ind[íi]gena|atacame[ñn]|licanantay|colla\b|"
                          r"diaguita|aymara|quechua|convenio 169"),
    ("Glaciares", r"glaciar|glaciares|permafrost|glaciaretes"),
    ("Flora y fauna", r"\bflora\b|\bfauna\b|vicu[ñn]a|chinchilla|flamenco|gaviot[íi]n|cact|"
                      r"especies? (?:en peligro|amenazad|protegid)"),
    ("Patrimonio", r"arqueol[óo]g|patrimonio|monumento nacional|geoglifo"),
]
_FAENAS = [(n, re.compile(p, re.I)) for n, p in FAENAS]

# --- regiones, de norte a sur -----------------------------------------------
# (nombre canónico, variantes para reconocer el texto, comunas que la delatan).
# Solo comunas cuyo nombre no es también apellido, palabra corriente o parte de
# otro topónimo: fuera 'Florida', 'Molina', 'Los Andes' (la cordillera),
# 'Paine' (Torres del Paine), 'San Vicente' (una razón social), 'Constitución'...
REGIONES = [
    ("Arica y Parinacota", ("arica y parinacota", "parinacota"),
     ("Arica", "Camarones", "Putre", "General Lagos")),
    ("Tarapacá", ("tarapaca",),
     ("Iquique", "Alto Hospicio", "Pozo Almonte", "Camiña", "Colchane", "Huara", "Pica")),
    ("Antofagasta", ("antofagasta",),
     ("Antofagasta", "Mejillones", "Taltal", "Calama", "Ollagüe", "San Pedro de Atacama",
      "Tocopilla", "María Elena", "Sierra Gorda")),
    ("Atacama", ("atacama",),
     ("Copiapó", "Caldera", "Tierra Amarilla", "Chañaral", "Diego de Almagro", "Vallenar",
      "Alto del Carmen", "Freirina", "Huasco")),
    ("Coquimbo", ("coquimbo",),
     ("La Serena", "Coquimbo", "Andacollo", "La Higuera", "Paihuano", "Paiguano", "Vicuña",
      "Illapel", "Canela", "Los Vilos", "Salamanca", "Ovalle", "Combarbalá", "Monte Patria",
      "Punitaqui", "Río Hurtado")),
    ("Valparaíso", ("valparaiso",),
     ("Valparaíso", "Viña del Mar", "Concón", "Quintero", "Puchuncaví", "Casablanca",
      "San Esteban", "Calle Larga", "Rinconada", "La Ligua", "Cabildo", "Papudo", "Petorca",
      "Zapallar", "Quillota", "La Calera", "Hijuelas", "Nogales", "Limache", "Olmué",
      "Villa Alemana", "Quilpué", "San Antonio", "Cartagena", "Algarrobo", "Catemu", "Llaillay",
      "Panquehue", "Putaendo", "San Felipe", "El Tabo", "El Quisco", "Santo Domingo")),
    ("Metropolitana", ("metropolitana", "region de santiago"),
     ("Lo Barnechea", "Las Condes", "Vitacura", "Providencia", "Ñuñoa", "Peñalolén",
      "Puente Alto", "Pirque", "San José de Maipo", "Lampa", "Tiltil", "Til Til", "Quilicura",
      "Pudahuel", "Maipú", "Cerrillos", "San Bernardo", "Buin", "Calera de Tango", "Talagante",
      "Colina", "Paine",
      "Peñaflor", "El Monte", "Isla de Maipo", "Melipilla", "Curacaví", "María Pinto", "Alhué",
      "Renca", "Huechuraba", "Recoleta", "Quinta Normal", "La Pintana")),
    ("O'Higgins", ("o'higgins", "ohiggins", "libertador"),
     ("Rancagua", "Machalí", "Codegua", "Graneros", "Mostazal", "Doñihue", "Coltauco",
      "Requínoa", "Malloa", "Pichidegua", "Peumo", "Las Cabras", "San Fernando", "Chimbarongo",
      "Nancagua", "Santa Cruz", "Pichilemu", "Marchigüe", "Litueche", "Paredones")),
    ("Maule", ("maule",),
     ("Talca", "Curicó", "Cauquenes", "San Javier", "Hualañé", "Licantén", "Vichuquén",
      "Pencahue", "Curepto", "Empedrado", "Colbún", "Longaví", "Pelluhue")),
    ("Ñuble", ("nuble",),
     ("Chillán", "Chillán Viejo", "San Carlos", "Quillón", "Coihueco", "Pemuco", "Ñiquén",
      "San Fabián", "Cobquecura", "Quirihue", "Ninhue", "Coelemu", "Trehuaco", "Ránquil")),
    ("Biobío", ("biobio", "bio bio", "bio-bio"),
     ("Concepción", "Talcahuano", "Hualpén", "San Pedro de la Paz", "Coronel", "Penco",
      "Chiguayante", "Hualqui", "Santa Juana", "Los Ángeles", "Nacimiento", "Mulchén",
      "Santa Bárbara", "Alto Biobío", "Quilaco", "Quilleco", "Yumbel", "Antuco", "Arauco",
      "Curanilahue", "Lebu", "Los Álamos", "Cañete", "Contulmo", "Tirúa")),
    ("La Araucanía", ("araucania",),
     ("Temuco", "Padre Las Casas", "Villarrica", "Pucón", "Angol", "Nueva Imperial", "Carahue",
      "Curarrehue", "Lonquimay", "Curacautín", "Collipulli", "Traiguén", "Lumaco", "Galvarino",
      "Perquenco", "Vilcún", "Melipeuco", "Pitrufquén", "Gorbea", "Loncoche", "Cholchol")),
    ("Los Ríos", ("los rios",),
     ("Valdivia", "Máfil", "Mariquina", "Paillaco", "Panguipulli", "La Unión", "Futrono",
      "Lago Ranco", "Río Bueno")),
    ("Los Lagos", ("los lagos",),
     ("Puerto Montt", "Puerto Varas", "Osorno", "Castro", "Ancud", "Quellón", "Calbuco",
      "Maullín", "Llanquihue", "Frutillar", "Fresia", "Los Muermos", "Cochamó", "Chaitén",
      "Futaleufú", "Hualaihué", "Purranque", "Puyehue", "Chonchi", "Dalcahue", "Quemchi",
      "Quinchao", "Puqueldón", "Queilén", "Chiloé")),
    ("Aysén", ("aysen", "aisen"),
     ("Coyhaique", "Puerto Aysén", "Cisnes", "Guaitecas", "Chile Chico", "Río Ibáñez",
      "Cochrane", "Tortel", "Lago Verde")),
    ("Magallanes", ("magallanes",),
     ("Punta Arenas", "Puerto Natales", "Porvenir", "Puerto Williams", "Cabo de Hornos",
      "Laguna Blanca", "San Gregorio", "Primavera", "Timaukel")),
]
ORDEN_REGIONES = [r[0] for r in REGIONES]


def _plano(s):
    """Minúsculas y sin tildes: 'Región de Ñuble' -> 'region de nuble'."""
    s = unicodedata.normalize("NFKD", (s or "").replace("’", "'").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


_COMUNA_DE = {c: (c, r) for r, _, cs in REGIONES for c in cs}
# Localidades que la prensa nombra en vez de su comuna.
LOCALIDADES = {
    "Ventanas": "Puchuncaví", "Caimanes": "Los Vilos", "Quilimarí": "Los Vilos",
    "Tongoy": "Coquimbo", "El Salvador": "Diego de Almagro", "Peine": "San Pedro de Atacama",
    "Cuncumén": "Salamanca", "El Molle": "Vicuña", "Chiu Chiu": "Calama",
    "Paiguano": "Paihuano", "Llay-Llay": "Llaillay", "Til Til": "Tiltil",
}
_REGION_DE = {c: r for r, _, cs in REGIONES for c in cs}
for _loc, _com in LOCALIDADES.items():
    _COMUNA_DE.setdefault(_loc, (_com, _REGION_DE[_com]))
# Una sola expresión regular combinada (más larga primero para que 'Chillán Viejo'
# gane a 'Chillán'): ~20× más rápida que recorrer ~250 patrones por cada fallo.
_COMUNAS_RE = re.compile(
    r"(?<![\wÁÉÍÓÚÑáéíóúñ])(?:"
    + "|".join(re.escape(k) for k in sorted(_COMUNA_DE, key=len, reverse=True))
    + r")(?![\wáéíóúñ])"
)
# Nombres que contienen una comuna sin ser esa comuna: 'Región de Antofagasta',
# 'Provincia del Huasco', 'Antofagasta Minerals', 'Comisión de Evaluación de
# Coquimbo' o la ciudad sede al pie de la sentencia ('En Antofagasta, a...').
_NO_COMUNA = re.compile(
    r"Regi[óo]n\s*:?\s*(?:de(?:l)?\s+)?[A-ZÁÉÍÓÚÑ][\w'’áéíóúñ]+(?:\s+y\s+Parinacota)?|"
    r"Provincia\s+(?:de(?:l)?\s+)?[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+|"
    r"Comisi[óo]n\s+de\s+Evaluaci[óo]n(?:\s+Ambiental)?\s+de(?:\s+la\s+Regi[óo]n\s+de)?\s+\w+|"
    r"Antofagasta\s+(?:Minerals|Terminal)|R[íi]o\s+[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+|"
    r"\bEn\s+(?:Antofagasta|Santiago|Valdivia),?\s+(?:con\s+fecha|a\b)")
_REGION_TXT = re.compile(r"\bRegi[óo]n\b(?:\s+de(?:l)?)?\s*[:.]?\s*([^.,;|\n]{3,60})", re.I)

# Faenas y salares cuyo nombre ya dice dónde están, aunque el listado no traiga
# región ni comuna: 'Pascua Lama', 'Los Pelambres', 'Salar de Surire'...
LUGARES = [
    ("Arica y Parinacota", r"surire|quiborax|pampa camarones"),
    ("Tarapacá", r"collahuasi|quebrada blanca|cerro colorado|lagunillas|llamara|pintados|"
                 r"pampa hermosa|salar del huasco|paguanta"),
    ("Antofagasta", r"salar de atacama|\bpeine\b|chuquicamata|escondida|zald[íi]var|spence|"
                    r"centinela|antucoya|lomas bayas|mantos blancos|ministro hales|radomiro tomic|"
                    r"el abra|gabriela mistral|sierra gorda|el tesoro|monturaqui|antofagasta terminal|tilopozo|punta negra"),
    ("Atacama", r"pascua[ -]lama|maricunga|la coipa|candelaria|caserones|mantoverde|mantos verde|"
                r"alcaparrosa|ojos del salado|cerro negro norte|\bel salvador\b|paipote|"
                r"salares norte|playa verde|f[ée]nix gold|atacama kozan|norte abierto|caspiche|salar de pedernales|minera maricunga"),
    ("Coquimbo", r"pelambres|caimanes|andacollo|el romeral|dominga|la higuera"),
    ("Valparaíso", r"divisi[óo]n andina|el soldado|chagres|ventanas|vizcachitas|putaendo"),
    ("Metropolitana", r"los bronces"),
    ("O'Higgins", r"el teniente"),
    ("Biobío", r"canteras lonco"),
]
_LUGARES = [(r, re.compile(p, re.I)) for r, p in LUGARES]
_TRIBUNAL_SEDE = re.compile(r"Tribunal(?:es)?\s+Ambiental(?:es)?[^.]{0,40}?(?:Antofagasta|Santiago|"
                            r"Valdivia)(?!\s+(?:Terminal|Minerals))|Corte\s+de\s+Apelaciones\s+de\s+\w+", re.I)


def normalizar_region(txt):
    """'Metropolitana de Santiago', 'O’Higgins', 'Bío Bío' -> nombre canónico."""
    p = _plano(txt)
    if not p:
        return None
    for nombre, variantes, _ in REGIONES:
        if any(v in p for v in variantes):
            return nombre
    return None


# Texto que nombra una región sin situar el conflicto en ella: la sede del
# tribunal, su jurisdicción (las cinco del norte, siempre en el mismo orden), la
# ciudad donde se firma, y 'Atacama' dentro de otro nombre.
_NO_SITUA = re.compile(
    r"jurisdicci[óo]n[^.]{0,40}regiones[^.]*|"
    r"\bEn\s+Antofagasta,?\s+(?:a|con|el)\b|Antofagasta\s+Minerals|"
    r"(?:ONG|agrupaci[óo]n)\s+Atacama\s+\w+|Atacama\s+Kozan|Universidad\s+(?:de|Cat[óo]lica)[^.,]{0,30}", re.I)
_ATACAMA_AJENA = re.compile(r"(?:San\s+Pedro|Salar|Desierto|Puna)\s+de\s+Atacama", re.I)


def lugar(titulo, cuerpo=""):
    """(región, comuna) de una noticia, por votos y no por la primera mención.

    Una noticia nombra varias regiones: la sede del tribunal, la de otra causa,
    'San Pedro de Atacama' (que es Antofagasta). Pesan más la 'Región de X'
    explícita y la faena conocida; las comunas suman de a una; lo que está en el
    titular vale triple.
    """
    votos, primera = {}, {}
    for texto, factor in ((titulo or "", 3), (cuerpo or "", 1)):
        faena = _TRIBUNAL_SEDE.sub(" ", texto)
        for r, pat in _LUGARES:
            if pat.search(faena):
                votos[r] = votos.get(r, 0) + 4 * factor
        limpio = _NO_SITUA.sub(" ", faena)
        vistas_com = set()
        for m in _COMUNAS_RE.finditer(limpio):
            c, r = _COMUNA_DE[m.group(0)]
            if (r, c) in vistas_com:
                continue
            # Antofagasta y Coquimbo son también el nombre de su región: ahí no
            # delatan la comuna.
            if re.search(r"Regi[óo]n\s+de\s+$", limpio[:m.start()]):
                continue
            vistas_com.add((r, c))
            votos[r] = votos.get(r, 0) + factor
            primera.setdefault((r, c), m.start() + (0 if factor == 3 else 10_000))
        limpio = _ATACAMA_AJENA.sub(" ", limpio)
        for m in _REGION_TXT.finditer(limpio):
            r = normalizar_region(m.group(1)[:25])
            if r:
                votos[r] = votos.get(r, 0) + 3 * factor
    if not votos:
        return None, None
    # A igualdad, la que va primero de norte a sur: da igual cuál, pero siempre la misma.
    region = max(votos, key=lambda r: (votos[r], -ORDEN_REGIONES.index(r)))
    comunas = sorted((pos, c) for (r, c), pos in primera.items() if r == region)
    return region, (comunas[0][1] if comunas else None)


def _region_y_comuna(reg, texto):
    limpio = _TRIBUNAL_SEDE.sub(" ", texto)
    sin_nombres = _NO_COMUNA.sub(" ", limpio)
    m_com = _COMUNAS_RE.search(sin_nombres)
    comuna = _COMUNA_DE[m_com.group(0)] if m_com else None
    region = normalizar_region(reg.get("region"))
    if not region:
        m = _REGION_TXT.search(limpio)
        region = normalizar_region(m.group(1)) if m else None
    if not region:
        region = next((r for r, pat in _LUGARES if pat.search(limpio)), None)
    if not region and comuna:
        region = comuna[1]
    return region, (comuna[0] if comuna else None)


# Solo dos fórmulas fiables: 'proyecto “X”' y la del listado del 2TA,
# 'Relacionado con: «X»'. Unas comillas sueltas en una noticia del 1TA suelen
# ser una cita del fallo, no un nombre de proyecto.
_PROYECTO = re.compile(
    r"[Pp]royecto\s*(?:denominado\s*)?[“\"«‘]\s*([^”\"»’]{3,110}?)\s*[”\"»’]|"
    r"Relacionado con:?\s*(?:el\s+)?(?:[Pp]royecto\s+)?[“\"«]\s*([^”\"»]{3,110}?)\s*[”\"»]")


def _proyecto(texto):
    m = _PROYECTO.search(texto or "")
    if not m:
        return None
    p = (m.group(1) or m.group(2)).strip(" .,;-–")
    p = re.sub(r"^[Pp]royecto\s+", "", p)
    return p[:1].upper() + p[1:] if len(p) > 2 else None


def empresa(texto):
    """Grupo minero conocido que aparece primero, o la razón social."""
    t = texto or ""
    mejor = None
    for nombre, pat, mineral in _EMPRESAS:
        m = pat.search(t)
        if m and (mejor is None or m.start() < mejor[2]):
            mejor = (nombre, mineral, m.start())
    if mejor:
        return mejor[0], mejor[1]
    for m in _RAZON.finditer(t):
        # La razón social termina en su tipo de sociedad, o donde empieza la
        # frase siguiente: 'Minera Norte Abierto Se...', '...Limitada Ilustre'.
        nombre = re.sub(r"\s+(?:S\.?A\.?|Ltda\.?|LTDA\.?|Limitada|SpA|Spa|SPA|S\.?C\.?M\.?|E\.?I\.?R\.?L\.?|ITE|"
                        r"Sociedad|Ilustre|Superintendencia|Solicitud|SMA|SEA|Se|En|El|La|Los|"
                        r"Las|Con|Contra)\b.*$", "", " ".join(m.group(2).split())).strip()
        if _NO_EMPRESA.match(nombre):
            continue
        tipo = m.group(1)
        if tipo.lower().startswith(("árido", "arido")):
            return f"Áridos {nombre}", "áridos"
        if tipo.lower().startswith("cantera"):
            return f"{tipo.capitalize()} {nombre}", "áridos"
        return f"Minera {nombre}", None
    return None, None


def minerales(texto, por_defecto=None):
    t = texto or ""
    hallados = [n for n, pat in _MINERALES if pat.search(t)]
    if por_defecto and por_defecto not in hallados:
        hallados.insert(0, por_defecto)
    return hallados[:3]


def faenas(texto, tope=3):
    t = texto or ""
    puntos = [(n, len(pat.findall(t))) for n, pat in _FAENAS]
    puntos = sorted((p for p in puntos if p[1]), key=lambda p: -p[1])
    return [n for n, _ in puntos[:tope]]


def ficha(reg):
    """Campos derivados de un registro de `sentencias` (dict con sus columnas).

    Empresa, mineral y faena solo se calculan para los fallos mineros: en el
    resto serían ruido. Región, comuna y proyecto sirven para todos.
    """
    corto = " ".join(filter(None, (reg.get("caratulado"), reg.get("descripcion"),
                                   reg.get("titular"), reg.get("resumen"))))
    largo = reg.get("texto") or ""
    region, comuna = _region_y_comuna(reg, corto)
    salida = {"region_n": region, "comuna": comuna, "proyecto": _proyecto(reg.get("descripcion"))}
    if reg.get("minero"):
        # Lo publicado manda; el texto íntegro solo desempata y completa.
        emp, mineral_emp = empresa(corto)
        if not emp and largo:
            emp, mineral_emp = empresa(largo[:6000])
        if emp == "SQM" and region == "Tarapacá":
            # En Tarapacá SQM saca yodo y nitratos del caliche; el litio es del Salar de Atacama.
            mineral_emp = "yodo y nitratos"
        mins = minerales(corto, mineral_emp) or minerales(largo[:20000])
        if mineral_emp == "yodo y nitratos":
            mins = [m for m in mins if m != "litio"]
        fs = faenas(corto + " " + largo[:20000])
        salida.update(empresa=emp, mineral="|".join(mins) or None, faena="|".join(fs) or None)
    else:
        salida.update(empresa=None, mineral=None, faena=None)
    return salida
