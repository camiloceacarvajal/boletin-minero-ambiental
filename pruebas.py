#!/usr/bin/env python3
"""Pruebas del boletín. Corre con: python3 pruebas.py

No usa red salvo en las marcadas [red]. Cada prueba imprime ok/FALLA.
"""
import json
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from boletin import almacen, controversias, materias, minero, normas, sitio
from boletin.documentos import MINIMO_UTIL, _normalizar

FALLOS = []


def prueba(nombre, cond, detalle=""):
    print(f"  {'ok  ' if cond else 'FALLA'} {nombre}" + (f"  — {detalle}" if detalle and not cond else ""))
    if not cond:
        FALLOS.append(nombre)


print("\n== clasificador minero ==")
POSITIVOS = ["multa a Codelco por la SMA", "tranque de relaves El Torito",
             "prospección minera Campanario", "faena minera de Escondida",
             "extracción de áridos del río", "planta de beneficio de cobre",
             "sondajes mineros de prefactibilidad", "SQM salar de Llamara",
             "Compañía Minera del Pacífico", "pila de lixiviación"]
# Regresión: 'Andina' (por Codelco División Andina) hacía match dentro de
# 'Aguas Andinas' y colaba la planta de tratamiento del Mapocho al boletín.
POSITIVOS += ["Codelco División Andina depósito de lastre", "Codelco División El Salvador",
              # El 3TA solo publica la carátula: la razón social tiene que bastar.
              "Canteras Lonco S.A con Superintendencia del Medio Ambiente",
              "Aridos y Constructora San Vicente LTDA.",
              "Sociedad Comercializadora de Carbón SpA"]
NEGATIVOS = ["Aguas Andinas S.A. planta de tratamiento",
             "Salmones Camanchaca S.A. con SMA",
             "Forestal Arauco S.A. con Servicio de Evaluación Ambiental",
             "Ilustre Municipalidad de Coronel con SEA",
             "la ciudad de El Salvador en Centroamérica",
             "cordillera andina y su fauna",
             "humedal urbano Tranque La Poza", "Santuario de la Naturaleza Río Sasso",
             "multa por ruidos a un restaurante", "planta fotovoltaica Quilicura",
             "Parque Nacional Torres del Paine", "caudal ecológico del río Mapocho",
             "emisión de ruidos de un pub", "aceites lubricantes usados Ley REP",
             # Regresión: 'centinela', 'explotación' y 'proyecto' bastaban solos.
             "multa por ruidos al proyecto Edificio Centinela en Providencia",
             "explotación forestal en la cordillera de Nahuelbuta",
             "proyecto inmobiliario junto al Santuario El Oro",
             "botadero de basura municipal"]
for t in POSITIVOS:
    prueba(f"minero: {t[:42]}", minero.es_minero(t))
for t in NEGATIVOS:
    prueba(f"NO minero: {t[:39]}", not minero.es_minero(t))
prueba("puntaje ordena por señales", minero.puntaje("Codelco relaves faena minera") > minero.puntaje("cobre extracción"))

print("\n== normalización de texto del PDF ==")
prueba("recompone tildes partidas", _normalizar("rechaz ó la acci ón") == "rechazó la acción",
       repr(_normalizar("rechaz ó la acci ón")))
prueba("no funde 'el órgano' ni 'la última'", _normalizar("el órgano y la última") == "el órgano y la última")
prueba("colapsa saltos de línea", "\n\n\n" not in _normalizar("a\n\n\n\n\nb"))

print("\n== tabla de contenidos -> titular ==")
TOC = """TABLA DE CONTENIDOS
VISTOS: .................................. 2
I. Antecedentes de la reclamación ......... 2
II. Del proceso de reclamación judicial ... 4
CONSIDERANDO: ............................ 6
I. Eventual ineficacia del procedimiento administrativo ... 9
III. Posibilidad de presentar PdC cuando la SMA impute cargos por daño ambiental ... 26
SE RESUELVE: ............................. 40"""
cs = controversias.extraer(TOC)
prueba("extrae las controversias", len(cs) == 2, f"obtuvo {cs}")
prueba("descarta 'Antecedentes'", not any("Antecedentes" in c for c in cs))
prueba("descarta 'VISTOS'", not any(c.upper().startswith("VISTOS") for c in cs))
prueba("sin números de página", not any(re.search(r"\d{1,3}$", c) for c in cs), str(cs))
t = controversias.titular_tentativo(TOC, "acoge")
prueba("titular lleva el resultado", t and t.endswith("— acoge"), str(t))
prueba("titular quita 'Eventual'", t and not t.lower().startswith("eventual"), str(t))
prueba("sin tabla devuelve None", controversias.titular_tentativo("texto cualquiera") is None)

print("\n== umbral de texto útil ==")
from boletin.documentos import es_escaneado
# Una resolución de una página ronda los 900 caracteres: el umbral fijo la
# descartaba como si fuera una imagen en blanco.
prueba("913 caracteres en 1 página sirven", not es_escaneado("x" * 913, 1))
prueba("913 caracteres en 40 páginas no", es_escaneado("x" * 913, 40))
prueba("vacío es escaneado siempre", es_escaneado("", 1) and es_escaneado(""))

# Regresión: Pascua Lama (R-143-2017) son 86 páginas en imagen, y solo la primera
# traía texto; sus 2.000 caracteres lo hacían pasar por legible.
prueba("2.000 caracteres en 86 páginas es un escaneado", es_escaneado("x" * 2000, 86))
prueba("un fallo largo con texto normal no lo es", not es_escaneado("x" * 90_000, 86))

print("\n== normas citadas ==")
TXT = ("conforme a los artículos 17 N° 3 y 18 de la Ley N° 20.600, y el artículo 53 "
       "de la Ley N° 19.880, en relación con la Ley 19.300 y el D.S. N° 40/2012. "
       "El artículo 17 N° 3 se aplica también según el Código de Aguas. "
       "Y de nuevo el Código de Aguas rige la materia. "
       "Ver artículo 17 N° 3 y artículo 53. Artículo 53 y artículo 53 otra vez. "
       "Ley N° 20.600 y Ley 20.600 y Ley N°20.600.")
ns = normas.extraer(TXT, minimo=2)
prueba("reconoce la Ley 20.600 por su nombre",
       any("20.600" in n and "Tribunales Ambientales" in n for n in ns), str(ns))
prueba("'20600' y '20.600' son la misma ley", normas._norm("20600") == "20.600")
prueba("detecta el Código de Aguas", "Código de Aguas" in ns, str(ns))
prueba("descarta lo citado una sola vez (D.S. 40/2012)", "D.S. 40/2012" not in ns, str(ns))
prueba("la Ley 19.880, citada una vez, tampoco entra",
       not any("19.880" in n for n in ns), str(ns))
arts = normas.articulos(TXT)
prueba("extrae 'art. 17 N° 3' con su ley", "art. 17 N° 3 · Ley 20.600" in arts, str(arts))
prueba("extrae 'art. 53' con su ley", "art. 53 · Ley 19.880" in arts, str(arts))
prueba("cuenta la abreviatura 'art.'", normas.articulos("art. 40 de la LOSMA, art. 40 y art. 40.") == ["art. 40 · LOSMA"])
prueba("D.L. con punto de miles", "D.L. 3.557" in normas.extraer("Decreto Ley 3.557 y D.L. 3.557", minimo=1))
prueba("el rastro anexado no se pierde ante el listado", normas.mejor_cs("anexada · Tercera Sala", "casación rol 1-2020").startswith("anexada"))
from boletin.fuentes import _es_video
prueba("el vídeo se reconoce por el dominio, no por el texto de la URL",
       _es_video("https://www.youtube.com/watch?v=x") and _es_video("https://youtu.be/x")
       and not _es_video("https://evil.com/?r=youtube.com")
       and not _es_video("https://youtube.com.evil.com/x"))
prueba("lee la ley aunque el OCR dañe el '°' o el punto",
       normas.extraer("Ley N” 20.600 y Ley N*% 19,300", minimo=1)
       == ["Ley 20.600 · Tribunales Ambientales", "Ley 19.300 · Bases del Medio Ambiente"],
       str(normas.extraer("Ley N” 20.600 y Ley N*% 19,300", minimo=1)))
prueba("la LOSMA por su sigla y por su número es una sola",
       normas.extraer("Ley N° 20.417 y la LOSMA", minimo=2) == ["Ley 20.417 · LOSMA"])
prueba("'D.S. 30' después de 'D.S. 30/2012' es el mismo decreto",
       normas.extraer("D.S. N° 30/2012 y luego D.S. N° 30", minimo=2) == ["D.S. 30/2012"])
prueba("un 'D.S. 0' del OCR no es un decreto", normas.extraer("D.S. N° 0 y D.S. 0", minimo=1) == [])
prueba("en un texto corto basta una mención", normas.extraer("Ley N° 19.300") != []
       and normas.extraer("Ley N° 19.300" + " x" * 13_000) == [])
prueba("texto vacío no revienta", normas.extraer(None) == [] and normas.articulos("") == [])

print("\n== rastro de la Corte Suprema ==")
prueba("detecta el fallo anexado",
       (normas.corte_suprema("Pronunciado por la Tercera Sala de la Corte Suprema") or "")
       .startswith("anexada"))
prueba("lee el rol de casación del listado",
       normas.corte_suprema(None, "ver Sentencia de la Excma. Corte Suprema rol N° 24.870-2018")
       == "casación rol 24.870-2018")
prueba("limpia el punto sobrante del rol",
       normas.corte_suprema(None, "Sentencia de la Excma. Corte Suprema rol N°117.379.-2020")
       == "casación rol 117.379-2020")
prueba("anuncio sin rol queda como 'resuelta en casación'",
       normas.corte_suprema(None, "ver Sentencia de la Excma. Corte Suprema") == "resuelta en casación")
prueba("el fallo anexado manda sobre el listado",
       (normas.corte_suprema("Pronunciada por la Tercera Sala de la Corte Suprema",
                             "ver Sentencia de la Excma. Corte Suprema") or "").startswith("anexada"))
prueba("sin rastro devuelve None", normas.corte_suprema("texto cualquiera", "otra cosa") is None)

print("\n== sub-materias ==")
prueba("multa en UTA es sancionatorio",
       "Sancionatorio SMA" in materias.clasificar("multa de 56 UTA por la SMA"))
prueba("RCA es evaluación",
       "Evaluación (SEIA)" in materias.clasificar("la resolución de calificación ambiental del proyecto"))
prueba("Convenio 169 es consulta indígena",
       "Consulta indígena" in materias.clasificar("aplicación del Convenio 169 a la comunidad"))
prueba("sin señales cae en 'Ambiental'", materias.clasificar("texto neutro") == ["Ambiental"])

print("\n== resultado deducido del fallo ==")
RESOLUTIVO = ("SE RESUELVE: 1. Rechazar la excepción de incompetencia opuesta por la "
              "demandada. 2. Rechazar la alegación de falta de legitimación activa. "
              "3. Acoger la demanda de reparación por daño ambiental interpuesta por "
              "el actor. 4. Cada parte pagará sus costas.")
prueba("lo accesorio no tapa el fondo", controversias.resultado(RESOLUTIVO) == "acoge",
       str(controversias.resultado(RESOLUTIVO)))
DISIDENTE = ("SE RESUELVE: 1. Rechazar la reclamación interpuesta. 2. Cada parte pagará "
             "sus costas. Acordada con el voto en contra del Ministro señor López, "
             "quien estuvo por acoger la reclamación.")
prueba("el voto disidente no invierte el resultado",
       controversias.resultado(DISIDENTE) == "rechaza", str(controversias.resultado(DISIDENTE)))
prueba("sin parte resolutiva devuelve None", controversias.resultado("texto cualquiera") is None)
prueba("texto vacío no revienta", controversias.resultado(None) is None)

print("\n== noticias del Primer Tribunal ==")
from boletin.fuentes import _peso_noticia, _resultado_1ta, _rol_1ta, _roles_a_mano, fichas_1ta


def noticia(id_, fecha, titulo, cuerpo):
    return {"id": id_, "date": fecha + "T10:00:00", "link": f"https://1ta.cl/{id_}",
            "title": {"rendered": titulo}, "content": {"rendered": f"<p>{cuerpo}</p>" + "<p>relleno </p>" * 40}}


for titulo, peso in (("Tribunal Ambiental rechaza reclamación de minera", 3),
                     ("Corte Suprema confirma sentencia del Tribunal", 1),
                     ("Corte Suprema recibe visita de estudiantes", 0),
                     ("Tribunal autoriza la clausura solicitada por la SMA", 2)):
    prueba(f"peso {peso}: {titulo[:44]}", _peso_noticia(titulo, "") == peso, str(_peso_noticia(titulo, "")))
for titulo, res in (("Tribunal autoriza clausura de planta", "acoge"),
                    ("Tribunal acoge parcialmente reclamación", "acoge parcialmente"),
                    ("Tribunal aprueba acuerdo de conciliación", "conciliación"),
                    ("Tribunal rechaza demanda por daño ambiental", "rechaza")):
    prueba(f"1TA {res}: {titulo[:40]}", _resultado_1ta(titulo, "") == res, str(_resultado_1ta(titulo, "")))
prueba("manda el rol del cierre, no el del fallo anterior que cita",
       _rol_1ta("Tribunal rechaza reclamación", "Tras lo resuelto en R-10-2020, se falló. Causa Rol R-147-2025")
       == "R-147-2025")
prueba("un expediente de la SMA no es un rol del tribunal",
       _rol_1ta("Tribunal rechaza reclamación", "en el sancionatorio Rol D-118-2021") is None)
N = [noticia(1, "2020-01-10", "Tribunal rechaza reclamación contra minera", "Causa Rol R-1-2019"),
     noticia(2, "2021-05-02", "Corte Suprema confirma fallo del Tribunal", "Causa Rol R-1-2019"),
     noticia(3, "2019-03-03", "Tribunal acoge reclamación de comunidad", "Sin rol a la vista")]
fs = {f["rol"]: f for f in fichas_1ta(N, a_mano={3: "R-7-2018"})}
prueba("agrupa por causa y usa el rol recuperado a mano", set(fs) == {"R-1-2019", "R-7-2018"}, str(set(fs)))
prueba("la ficha es la del fallo y la Suprema queda como rastro",
       fs["R-1-2019"]["id_noticia"] == 1 and "Corte Suprema: Corte Suprema confirma" in fs["R-1-2019"]["descripcion"])
prueba("sin rol, la ficha enlaza la noticia",
       next(fichas_1ta(N[2:], a_mano={}))["url_expediente"] == "https://1ta.cl/3")
# '1TA-…' no es un rol: solo junta dos noticias de una misma causa que no lo dicen.
prueba("cada rol recuperado a mano dice en qué se apoya",
       all(v["segun"] or v.get("nota") or v["rol"].startswith("1TA-") for v in
           json.loads(Path("datos/roles_1ta.json").read_text(encoding="utf-8")).values())
       and len(_roles_a_mano()) > 40)

print("\n== resultado y lugar ==")
prueba("'se rechaza íntegramente la demanda'",
       controversias.resultado("SE RESUELVE: Se rechaza íntegramente la demanda. Notifíquese.") == "rechaza")
from boletin import faenas
prueba("la razón social no arrastra saltos de línea",
       faenas.empresa("Compañía Minera Los\n\nQuillayes S.A.")[0] == "Minera Los Quillayes",
       str(faenas.empresa("Compañía Minera Los\n\nQuillayes S.A.")))
for texto, region in (("Terminal ATI, Antofagasta Terminal Internacional, acopio de concentrado", "Antofagasta"),
                      ("extracción de áridos en Canteras Lonco", "Biobío")):
    r = faenas.ficha({"caratulado": texto, "descripcion": ""})["region_n"]
    prueba(f"lugar: {texto[:40]} -> {region}", r == region, str(r))

print("\n== mapa de regiones ==")
GEO = json.loads(sitio.MAPA.read_text(encoding="utf-8"))
prueba("el contorno trae las 16 regiones con el nombre del boletín",
       set(GEO["regiones"]) == set(faenas.ORDEN_REGIONES), str(set(GEO["regiones"]) ^ set(faenas.ORDEN_REGIONES)))
prueba("el contorno declara su datum", "SIRGAS-Chile" in GEO["sistema"])
prueba("los tramos cortan donde dice la leyenda",
       [sitio._tramo(n) for n in (0, 1, 5, 6, 15, 16, 30, 31, 200)] == [0, 1, 1, 2, 2, 3, 3, 4, 4])
MAPA = sitio._svg_mapa([{"nombre": "Atacama", "n": 46}, {"nombre": "O'Higgins", "n": 1}, {"nombre": "Ñuble", "n": 0}])
prueba("solo filtra la región que tiene fallos",
       MAPA.count("data-filtro=") == 2 and 'data-valor="Atacama"' in MAPA and 'data-valor="Ñuble"' not in MAPA)
prueba("escapa el apóstrofo y concuerda el singular", 'data-tip="O&#x27;Higgins · 1 fallo"' in MAPA)
prueba("sin el contorno quedan las barras", sitio._svg_mapa([], ruta="no/existe.json") == "")

print("\n== capa curada ==")
from boletin import curado
import tempfile
with tempfile.TemporaryDirectory() as d, almacen.abrir(Path(d) / "c.db") as con:
    base = dict(materia="Reclamaciones", caratulado="X", descripcion="", region=None, fecha_fallo="2020-01-01",
                resuelve=None, url_pdf=None, url_expediente=None)
    for rol, tit in (("R-1-2020", "Titular del tribunal"), ("R-2-2020", "Reescrito a mano"), ("R-3-2020", None)):
        almacen.guardar(con, {**base, "fuente": "1ta", "rol": rol, "titular": tit, "resumen": None})
    almacen.actualizar(con, 3, corte_sup="casación rol 1-2021", submaterias="Agua")
    archivo = Path(d) / "curado.json"
    archivo.write_text(json.dumps([{"fuente": "1ta", "rol": "R-9-2019", "titular": "Ya no la listan"}]))
    crudo = {("1ta", "R-1-2020"): {"titular": "Titular del tribunal"}, ("1ta", "R-2-2020"): {"titular": "Original"}}
    curado.exportar(con, archivo, raspado=crudo)
    roles = [r["rol"] for r in json.loads(archivo.read_text(encoding="utf-8"))]
    prueba("guarda lo reescrito y no lo que vuelve con el raspado",
           "R-2-2020" in roles and "R-1-2020" not in roles, str(roles))
    prueba("lo que se recalcula solo no abre una entrada", "R-3-2020" not in roles, str(roles))
    prueba("conserva lo curado de una causa que el tribunal ya no lista", "R-9-2019" in roles, str(roles))
    almacen.guardar(con, {**base, "fuente": "2ta", "rol": "R-4-2020", "titular": "Codelco y sus relaves", "resumen": None})
    almacen.actualizar(con, 4, minero=1, empresa="Codelco", mineral="cobre", faena="Relaves|Glaciares")
    curado.exportar(con, archivo, raspado=crudo)
    prueba("del detalle minero guarda solo lo que decía el PDF",
           curado.detalle(archivo)[("2ta", "R-4-2020")] == {"faena": "Relaves|Glaciares"},
           str(curado.detalle(archivo)[("2ta", "R-4-2020")]))
    antes = archivo.read_bytes()
    curado.exportar(con, archivo, raspado=crudo)
    prueba("exportar dos veces da el mismo archivo", archivo.read_bytes() == antes)

print("\n== almacén ==")
tmp = Path("/tmp/prueba_boletin.db")
tmp.unlink(missing_ok=True)
REG = dict(fuente="2ta", rol="R-1-2020", materia="Reclamaciones", caratulado="X con Y",
           descripcion="minera", region="Atacama", fecha_fallo="2020-01-01",
           resuelve="acoge", url_pdf=None, url_expediente=None, titular="T", resumen="R")
with almacen.abrir(tmp) as con:
    prueba("primera inserción es nueva", almacen.guardar(con, REG))
    prueba("segunda es ignorada (idempotente)", not almacen.guardar(con, REG))
    prueba("guarda titular y resumen",
           con.execute("SELECT titular, resumen FROM sentencias").fetchone()[:2] == ("T", "R"))
    otro = {**REG, "rol": "R-2-2020"}
    almacen.guardar(con, otro)
    prueba("rol distinto sí entra",
           con.execute("SELECT COUNT(*) FROM sentencias").fetchone()[0] == 2)
    almacen.actualizar(con, 1, minero=1, puntaje_min=3)
    prueba("actualizar escribe columnas nuevas",
           con.execute("SELECT minero, puntaje_min FROM sentencias WHERE id=1").fetchone()[:2] == (1, 3))
tmp.unlink(missing_ok=True)

print("\n== base real ==")
db = Path("boletin.db")
if not db.exists():
    print("  (sin boletin.db: corre `python3 cli.py ingestar` primero)")
else:
    con = sqlite3.connect(db); con.row_factory = sqlite3.Row
    q = lambda s: con.execute(s).fetchone()[0]
    total, mineras = q("SELECT COUNT(*) FROM sentencias"), q("SELECT COUNT(*) FROM sentencias WHERE minero=1")
    from boletin.fuentes import FUENTES
    prueba("hay sentencias de cada fuente registrada",
           q("SELECT COUNT(DISTINCT fuente) FROM sentencias") == len(FUENTES),
           f"{q('SELECT COUNT(DISTINCT fuente) FROM sentencias')} fuentes con datos "
           f"de {len(FUENTES)} registradas")
    # Solo las reclamaciones y demandas publican redactor: consultas,
    # conciliaciones e inadmisibilidades no traen esa columna.
    prueba("el 3TA aporta redactor en reclamaciones y demandas",
           q("SELECT COUNT(*) FROM sentencias WHERE fuente='3ta' AND redactor IS NULL "
             "AND materia IN ('Reclamaciones', 'Daño ambiental')") == 0)
    prueba("el 3TA lee sus seis listados",
           q("SELECT COUNT(DISTINCT materia) FROM sentencias WHERE fuente='3ta'") >= 5)
    prueba("el 1TA cubre desde antes de 2020",
           q("SELECT COUNT(*) FROM sentencias WHERE fuente='1ta' AND fecha_fallo < '2020-01-01'") > 10)
    # El curado no se pierde al indexar sin PDF (el sitio publicado perdía las normas).
    prueba("el índice de normas sobrevive sin texto íntegro",
           q("SELECT COUNT(*) FROM sentencias WHERE normas IS NOT NULL") >= 30)
    prueba("las mineras traen detalle: empresa y región en la mayoría",
           q("SELECT COUNT(*) FROM sentencias WHERE minero=1 AND empresa IS NOT NULL") > mineras * 0.7
           and q("SELECT COUNT(*) FROM sentencias WHERE minero=1 AND region_n IS NOT NULL") > mineras * 0.8)
    prueba("hay sentencias mineras", mineras > 50, f"{mineras}")
    prueba("las mineras son minoría del total", mineras < total, f"{mineras}/{total}")
    prueba("no hay roles duplicados por fuente",
           q("SELECT COUNT(*) FROM (SELECT fuente,rol FROM sentencias GROUP BY fuente,rol HAVING COUNT(*)>1)") == 0)
    prueba("las fechas son ISO",
           q("SELECT COUNT(*) FROM sentencias WHERE fecha_fallo IS NOT NULL AND fecha_fallo NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'") == 0)
    # Un PDF escaneado no tiene capa de texto: debe quedar explicado, no en silencio.
    prueba("todo PDF descargado tiene texto o motivo",
           q("SELECT COUNT(*) FROM sentencias WHERE ruta_pdf IS NOT NULL "
             "AND texto IS NULL AND estado_texto IS NULL") == 0)
    prueba("todo estado_texto es un valor conocido",
           q("SELECT COUNT(*) FROM sentencias WHERE estado_texto IS NOT NULL "
             "AND estado_texto NOT IN ('ok','escaneado','ocr','ocr_fallido')") == 0)
    prueba("ningún texto guardado está vacío",
           q("SELECT COALESCE(MIN(LENGTH(TRIM(texto))),99999) FROM sentencias "
             "WHERE texto IS NOT NULL") > 0)
    # El 2TA publica el resultado; el 3TA no. Contrastar la heurística contra el
    # dato real del 2TA es la única forma de saber cuánto vale cuando se aplica
    # al 3TA a ciegas. Medido en 95%: si baja de 90, algo se rompió.
    aciertos = fallos = 0
    for f in con.execute("SELECT resuelve, texto FROM sentencias WHERE fuente='2ta' "
                         "AND texto IS NOT NULL AND resuelve IS NOT NULL"):
        d = controversias.resultado(f["texto"])
        if d is None:
            continue
        real = (f["resuelve"] or "").lower()
        if d.split()[0] in real or (d == "acoge parcialmente" and "parcial" in real):
            aciertos += 1
        else:
            fallos += 1
    muestras = aciertos + fallos
    if muestras < 10:
        # Sin PDFs descargados no hay nada que medir. Pasa en integración
        # continua, donde la base se rehace desde el raspado y el curado.
        print(f"  --   deducción del resultado: sin muestra ({muestras} casos con texto)")
    else:
        tasa = 100 * aciertos // muestras
        prueba(f"la deducción del resultado acierta >=95% ({tasa}%)", tasa >= 95,
               f"{aciertos}/{muestras}")

    prueba("el 1TA trae titular y resumen del tribunal",
           q("SELECT COUNT(*) FROM sentencias WHERE fuente='1ta' AND titular IS NULL") == 0)

print("\n== página generada ==")
p = Path("publico/veta.html")
if not p.exists():
    print("  (sin veta.html: corre `python3 cli.py veta`)")
else:
    h = p.read_text(encoding="utf-8")
    n = h.count("<article ")
    prueba("una ficha por sentencia minera", n == mineras, f"{n} fichas vs {mineras} mineras")
    prueba("define el tema claro en :root", ":root{" in h.replace("\n", "").replace(" ", ""))
    prueba("define el tema oscuro", "prefers-color-scheme:dark" in h)
    prueba("permite alternar tema a mano", '[data-theme=dark]' in h)
    # Solo cuenta lo que la página CARGA (src=, <link>), no los enlaces del texto.
    cargas = re.findall(r'src="([^"]+)"', h) + re.findall(r'<link[^>]+href="([^"]+)"', h)
    externas = [u for u in cargas
                if u.startswith(("http://", "//"))
                or (u.startswith("https://")
                    and not re.match(r"https://fonts\.(googleapis|gstatic)\.com", u))]
    prueba("no carga recursos externos salvo tipografías", not externas, str(externas))
    prueba("las tipografías tienen alternativa local",
           "Georgia" in h and "system-ui" in h)
    prueba("el mapa trae las 16 regiones", h.count("<path class=\"m") == 16, str(h.count("<path class=\"m")))
    internos = set(re.findall(r'href="#([\w-]+)"', h))
    portada = Path("publico/index.html")
    if portada.exists():
        internos |= set(re.findall(r'href="veta\.html#([\w-]+)"', portada.read_text(encoding="utf-8")))
    rotos = sorted(x for x in internos if f'id="{x}"' not in h)
    prueba("los accesos de la portada y del menú llegan a una sección", "mapa" in internos and not rotos, str(rotos))
    prueba("el buscador tiene índice en cada ficha", h.count("data-buscar=") == n)
    prueba("los enlaces a PDF son absolutos al tribunal",
           all(u.startswith("https://") for u in re.findall(r'href="([^"]*\.pdf)"', h)))
    prueba("el cuerpo pinta fondo propio", re.search(r"body\{[^}]*background:var\(--bg\)", h) is not None)
    # Cazó un ReferenceError real: 'materia' se usaba sin declarar.
    js = re.search(r"<script>(.*?)</script>", h, re.S)
    js = js.group(1) if js else ""
    declaradas = set(re.findall(r"\b(?:var|let|const|function)\s+(\w+)", js))
    declaradas |= set(re.findall(r",\s*(\w+)\s*=", js))
    declaradas |= set(re.findall(r"function\s*\(([^)]*)\)", js)[0].split(",")) if re.findall(r"function\s*\(([^)]*)\)", js) else set()
    usadas = {"activo", "materia", "fichas", "pintar", "conteo", "vacio"}
    faltan = sorted(u for u in usadas if u not in declaradas)
    prueba("toda variable del JS está declarada", not faltan, f"sin declarar: {faltan}")

print()
if FALLOS:
    print(f"FALLARON {len(FALLOS)}: " + ", ".join(FALLOS))
    sys.exit(1)
print("todas las pruebas pasaron")
