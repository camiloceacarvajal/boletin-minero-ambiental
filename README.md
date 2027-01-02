# La Veta — jurisprudencia minero-ambiental chilena

[![pruebas](https://github.com/camiloceacarvajal/boletin-minero-ambiental/actions/workflows/pruebas.yml/badge.svg)](https://github.com/camiloceacarvajal/boletin-minero-ambiental/actions/workflows/pruebas.yml)
[![publicar](https://github.com/camiloceacarvajal/boletin-minero-ambiental/actions/workflows/publicar.yml/badge.svg)](https://github.com/camiloceacarvajal/boletin-minero-ambiental/actions/workflows/publicar.yml)
[![codeql](https://github.com/camiloceacarvajal/boletin-minero-ambiental/actions/workflows/codeql.yml/badge.svg)](https://github.com/camiloceacarvajal/boletin-minero-ambiental/actions/workflows/codeql.yml)
[![licencia MIT](https://img.shields.io/badge/licencia-MIT-b45309)](LICENSE)

### → **[Ver el boletín en vivo](https://camiloceacarvajal.github.io/boletin-minero-ambiental/)**

Ingesta, clasifica, indexa y publica las sentencias de los tres tribunales
ambientales de Chile sobre faenas, concesiones y proyectos mineros.
<!-- cifras:portada -->
**144 fallos mineros, de 983 sentencias revisadas**, cada uno con su empresa,
mineral, región, resultado y, cuando la hubo, la historia de la causa. Se actualiza
solo cada día, y los datos se descargan en CSV, JSON o RSS.
<!-- /cifras:portada -->

[![Portada del boletín, con el total de fallos mineros y su resultado](docs/boletin.png)](https://camiloceacarvajal.github.io/boletin-minero-ambiental/veta.html)

### El mapa: dónde se litiga

[<picture><source media="(prefers-color-scheme: dark)" srcset="docs/mapa-oscuro.png"><img alt="Mapa de Chile por región, teñido según el número de fallos mineros, junto a las barras de cada región; Atacama encabeza con 46" src="docs/mapa-claro.png"></picture>](https://camiloceacarvajal.github.io/boletin-minero-ambiental/veta.html#mapa)

En el sitio, tocar una región deja solo sus fallos:
**[abrir el mapa](https://camiloceacarvajal.github.io/boletin-minero-ambiental/veta.html#mapa)**.
Imagen del 21 de diciembre de 2026; mapa esquemático y sin valor legal.

<!-- cifras:tabla -->
| | |
|---|---|
| Fuentes | 1.º T.A. Antofagasta · 2.º T.A. Santiago · 3.º T.A. Valdivia |
| Base | 983 sentencias (2013–2026), 144 clasificadas como mineras |
| Resultado | acoge 43 · rechaza 62 · otro 39 (conciliación, medida cautelar, desistimiento…) |
| Detalle minero | 56 empresas o grupos, mineral, faena o proyecto, 12 regiones de norte a sur, tema del conflicto |
| Historia de la causa | 10 causas con sus cautelares, conciliaciones y lo que dijo la Corte Suprema, en una sola ficha |
| Salida | portada, boletín con mapa y seis gráficos que filtran las fichas, reporte imprimible, datos abiertos (CSV, JSON) y RSS |
| Coste | **cero**: ni API de pago ni servidor. GitHub Pages + Actions |
| Pruebas | 185, más validación del dato curado en cada `push` |
<!-- /cifras:tabla -->

Mismo modelo de producto que [La Quinta Sala](https://laquintasala.cl) —boletín
de jurisprudencia por suscripción—, resuelto en Python y sin modelo de lenguaje
en el camino.

**In English.**
<!-- cifras:english -->
*La Veta* tracks the 144 mining-related rulings (2014–2026) of Chile's three
environmental courts, out of 983 judgments it reads every day. Each ruling is tagged
with company, mineral, region, outcome and the case history, and links back to the court's own
file. Deterministic Python (regex, no LLM in the pipeline), SQLite, a daily GitHub Actions run
and GitHub Pages: no server, no paid API. Open data: [CSV](https://camiloceacarvajal.github.io/boletin-minero-ambiental/datos/fallos-mineros.csv), [JSON](https://camiloceacarvajal.github.io/boletin-minero-ambiental/datos/fallos-mineros.json), [RSS](https://camiloceacarvajal.github.io/boletin-minero-ambiental/feed.xml).
<!-- /cifras:english -->

## Para quién es

- **Consultoras ambientales y equipos de permisos**, que necesitan saber cómo se ha
  fallado antes un relave, un salar o una consulta indígena parecida a la suya.
- **Periodistas y ONG**, que siguen a una empresa o una región y quieren enterarse
  del fallo nuevo el día que sale (RSS) y cruzar los datos sin raspar nada (CSV).
- **Estudios jurídicos**, como punto de partida: cada ficha lleva al expediente y al
  PDF del tribunal, que es lo que se cita.

No reemplaza leer el fallo. Lo que ahorra es encontrarlo, y saber en qué terminó la
causa entera, no solo la sentencia.

## Datos abiertos

| | Qué trae |
|---|---|
| [`datos/fallos-mineros.csv`](https://camiloceacarvajal.github.io/boletin-minero-ambiental/datos/fallos-mineros.csv) | Una fila por fallo minero. UTF-8 con BOM, para que Excel lea bien los tildes |
| [`datos/fallos-mineros.json`](https://camiloceacarvajal.github.io/boletin-minero-ambiental/datos/fallos-mineros.json) | Lo mismo, con la fecha de generación y la nota de licencia |
| [`feed.xml`](https://camiloceacarvajal.github.io/boletin-minero-ambiental/feed.xml) | RSS con los 40 fallos más recientes; cada entrada lleva a su ficha |

Columnas: tribunal, rol, fecha, materia, carátula, resultado (con el vocabulario de
`boletin/resultados.py`), empresa, mineral, faena, proyecto, comuna, región, rastro
de la Corte Suprema, normas citadas, titular, resumen, de dónde sale el texto
(`tribunal` o `propio`) y los enlaces al expediente, a la sentencia, a la noticia y a
la ficha. Cada ficha tiene su ancla (`veta.html#2ta-r-1-2020`), así que se puede
enlazar un fallo suelto.

## Cómo se mantiene solo

Los datos son de dos clases, y esa separación es lo que permite que se publique
solo sin servidor ni base de datos:

| | Qué es | Dónde vive |
|---|---|---|
| **Raspado** | rol, carátula, fecha, región, enlaces | se vuelve a pedir al tribunal en cada corrida; copia de respaldo en `datos/raspado/` |
| **Curado** | doctrina y resumen redactados, normas y artículos extraídos del PDF, la empresa, el mineral y el tema que solo dice el PDF, rastro de la Corte Suprema | versionado en `datos/curado.json` |

Cada día, GitHub Actions raspa los tres tribunales, vuelca encima la capa curada,
clasifica, indexa y despliega en Pages. No descarga ni un PDF, porque todo lo que
sale de ellos ya está en el curado: `indexar` solo recalcula normas y artículos
cuando tiene el texto íntegro delante, y si no lo tiene deja intacto lo curado. Si un tribunal no
responde —el 1.º T.A. bloquea las IP de integración continua—, se publica su
último listado bueno y el registro queda con un aviso.

Si aparece una causa minera nueva sin doctrina, la corrida lo anuncia con un
`::warning::` y se redacta a mano; el resto del sitio se publica igual. Al final, la
misma corrida reescribe las cifras de este README (`cli.py cifras`), así que lo que
dice aquí es lo que hay en la base.

## Cinco problemas que hubo que resolver

**La fuente de la Corte Suprema está cerrada.** `juris.pjud.cl` tiene
`Disallow: /` para todo agente y su buscador va tras reCAPTCHA. En vez de
forzarlo, el proyecto se apoya en los tribunales ambientales, que publican
abierto — y recupera rastro de la Corte por la puerta lateral: el rol de casación,
el fallo completo anexado al PDF del tribunal o la nota de prensa del 1.º T.A. sobre
lo que resolvió la Corte.

**Cada tribunal publica una cosa distinta.** El 1.º T.A. redacta titular y
resumen en su sala de prensa; el 2.º publica el resultado y el PDF; el 3.º es el
único que dice quién redactó el fallo, pero no cómo se resolvió. Ese último dato
se deduce de la parte resolutiva con un **98 % de acierto**, medido contra los
50 casos donde el 2.º T.A. sí lo publica — y se muestra marcado como inferido,
nunca mezclado con el dato oficial.

**Los fallos anteriores a 2019 son imágenes escaneadas.** Se rescatan con OCR,
pero pasar las 140 páginas de cada uno a 200 ppp toma diez minutos por sentencia.
Rasterizar solo las puntas —doce páginas del principio y ocho del final, donde
viven los VISTOS y lo resolutivo— lo baja a 51 segundos sin perder nada útil.

**El índice de normas se borraba en cada publicación.** `indexar` recalculaba
normas y artículos aunque no tuviera el PDF, y en CI nunca lo tiene: el sitio
publicado salía con cero normas indexadas. Ahora un campo solo se recalcula si
está el texto íntegro, y el rastro de la Corte se combina (`normas.mejor_cs`) en
vez de pisarse. Hay una prueba que falla si vuelve a pasar.

**Una noticia no es un fallo.** El 1.º T.A. no tiene listado de sentencias, así que
se leía su sala de prensa noticia por noticia, y cada una que nombraba un rol pasaba
por sentencia: la admisión a trámite de una demanda salía como fallo, y una misma
causa aparecía dos veces (la cautelar y la sentencia). Ahora cada noticia se
clasifica —admisión, cautelar, audiencia, conciliación, sentencia, Corte Suprema—,
se agrupan por rol y la causa da **una** ficha: la de la sentencia, o la de la
conciliación aprobada si terminó así. Lo demás queda como su historia, con fecha y
enlace. El resultado se dice con un solo vocabulario para los tres tribunales
(`boletin/resultados.py`), y las fichas que las reglas leen mal se corrigen a mano
en `datos/correcciones.json`, cada una con el motivo.

## Todo de una vez

```bash
pip install -r requirements.txt   # requests, beautifulsoup4, lxml, jinja2
./flujo.sh
```

La vía opcional de API de pago (`cli.py resumir`) necesita además
`pip install -r requirements-ia.txt`. El resto no la usa.

Tarda ~5 min la primera vez (descarga PDFs) y ~30 s las siguientes.
Salida: `publico/veta.html` (el boletín) y `publico/reporte-*.html` (imprimible a PDF).

## Paso a paso

```bash
python3 cli.py ingestar --fuente 1ta   # Primer T.A. (Antofagasta): el norte minero
python3 cli.py ingestar --fuente 2ta   # Segundo T.A. (Santiago)
python3 cli.py ingestar --fuente 3ta   # Tercer T.A. (Valdivia): seis listados
python3 cli.py importar                # vuelca la capa curada
python3 cli.py clasificar              # marca lo minero
python3 cli.py indexar                 # normas, artículos, empresa, mineral, región
python3 cli.py bajar --minero --n 120  # descarga los PDF de las mineras
python3 cli.py extraer                 # PDF -> texto
python3 cli.py ocr --minero --n 40     # rescata los escaneados (2013-2019)
python3 cli.py preparar --auto         # titular desde la tabla de contenidos
python3 cli.py sitio                   # portada, boletín, reporte, CSV, JSON y RSS en publico/
python3 cli.py cifras                  # reescribe las cifras de este README
python3 cli.py reportar --dias 7       # reporte del periodo
```

Cada paso es idempotente: se puede cortar y retomar sin duplicar nada.

## Las tres fuentes, y por qué estas

<!-- cifras:fuentes -->
| | Aporta | Sentencias | Mineras |
|---|---|---|---|
| **1.º T.A.** Antofagasta (`1ta`) | Titular y resumen **ya redactados por el tribunal** en su sala de prensa | 135 | 59 (44 %) |
| **2.º T.A.** Santiago (`2ta`) | Tabla estructurada, resultado publicado y PDF íntegro | 456 | 76 (17 %) |
| **3.º T.A.** Valdivia (`3ta`) | **Ministro redactor**, competencia del art. 17 y vídeo de los alegatos | 392 | 9 (2 %) |
<!-- /cifras:fuentes -->

El 1.º T.A. no tiene listado de sentencias: se lee el archivo completo de su sala
de prensa por la API pública de WordPress (`/wp-json/wp/v2/posts`, más de 1.600
noticias desde 2014), se clasifica cada noticia y se agrupan por rol.
El rol sale del texto de la noticia. Las más antiguas no lo traen: se recuperó a
mano cruzando partes, proyecto y fechas con los avisos y audiencias del propio
tribunal, y `datos/roles_1ta.json` guarda en qué noticias se apoya cada uno. Las
pocas que siguen sin rol se muestran como «s/rol». El enlace al expediente apunta a su portal judicial; el sistema
de tramitación en sí no se raspa.

Del 3.º T.A. se leen seis listados: reclamaciones, demandas por daño ambiental,
solicitudes y consultas de la SMA, conciliaciones e inadmisibilidades.

El 3.º T.A. aporta poco volumen minero —Valdivia es forestal y acuícola, y lo
suyo son canteras y áridos— pero es
el único que publica quién redactó cada fallo. A cambio no publica el resultado:
se deduce de la parte resolutiva del PDF (`controversias.resultado`, 98% de
acierto medido contra los 50 casos donde el 2.º T.A. sí lo publica) y se muestra
marcado como inferido, nunca mezclado con el dato oficial.

`juris.pjud.cl` (Corte Suprema) queda fuera: su `robots.txt` es `Disallow: /`
para todo agente y el buscador va tras reCAPTCHA.

## El detalle minero

`boletin/faenas.py` lee la carátula, el titular y el resumen de cada fallo
minero, y con reglas, sin modelo de lenguaje, saca:

- **Empresa o grupo**: unos 30 grupos con sus filiales y faenas (Maricunga y
  La Coipa → Kinross; Alcaparrosa → Lundin; Dominga → Andes Iron…), y si no
  calza ninguno, la razón social que aparezca en la carátula.
- **Mineral**: cobre, oro, litio, hierro, áridos… del texto, o el de la
  empresa cuando el texto no lo dice.
- **Tema minero**: relaves, agua y salares, rajo, fundición, exploración,
  cierre, transporte, áridos, pueblos indígenas, glaciares, flora y fauna,
  patrimonio.
- **Región y comuna**, normalizadas a las 16 regiones y ordenadas por latitud,
  y el **proyecto** cuando el tribunal lo nombra entre comillas.

Lo que las reglas leen mal no se arregla con otra regla más: se corrige la ficha en
`datos/correcciones.json` con el motivo, y una prueba revisa que cada corrección
siga calzando con una causa real.

Con eso el boletín abre con un panorama: fallos por año según el resultado, de
norte a sur, por mineral, por tema, las empresas más litigadas y las normas más
citadas. Cada barra filtra las fichas, y cada gráfico tiene su vista de tabla.

El de las regiones lleva además un mapa que filtra igual que las barras. El
contorno, `datos/regiones.json`, sale de la División Político Administrativa 2023
de SUBDERE (escala 1:50.000, SIRGAS-Chile), simplificada con una tolerancia de
3,5 km por `herramientas/mapa_regiones.py`. Es esquemático: no sirve para medir ni
tiene valor legal, y no dibuja las islas oceánicas ni el Territorio Chileno Antártico.

## Cómo se redacta el titular, sin pagar

1. **`preparar --auto`** — gratis y determinista. Las sentencias del 2.º T.A. abren
   con una TABLA DE CONTENIDOS donde el propio tribunal enumera las controversias;
   de ahí sale el titular. Las del 1.º T.A. ya vienen con titular escrito.
2. **`preparar` + `cargar`** — vuelca lo pendiente a `pendientes.json`, se redacta
   a mano (o en una sesión de Claude Code, que ya está pagada en la suscripción) y
   se devuelve a la base con `cargar`.
3. **`resumir`** — vía API de pago. Está implementada, pero **no hace falta**.

## Pruebas

```bash
python3 pruebas.py
```

Clasificador minero (con falsos positivos reales como «Edificio Centinela»), qué
es cada noticia del 1.º T.A. y cómo se agrupan por causa, el vocabulario de
resultados, empresa y comuna de las fichas, el mapa de regiones, normas y artículos con su ley, rastro de
la Corte Suprema, normalización de PDF, tabla de contenidos, idempotencia del
almacén, integridad de la base real (que el índice de normas sobreviva sin PDF, que
ninguna admisión a trámite salga como fallo, que cada corrección calce con una
causa) y la página generada (una ficha por fallo, cada una con su ancla, que el CSV,
el JSON y el RSS cuadren con las fichas). En un checkout limpio, sin base, corren
solo las unitarias.

## Añadir un tribunal

Una función en `boletin/fuentes.py` que rinda dicts con las claves de
`almacen.ESQUEMA`, registrada en `FUENTES`, y su respaldo en `datos/raspado/`.

## Comparación con La Quinta Sala (su reporte N° 47)

Su producto real no es la web: es un dashboard HTML autocontenido, embebido en un
iframe en `/reporte-semanal/`, con 88 sentencias de una semana. Campos: `sala`,
`desc`, `doctrina` (~124 car.), `resumen` (~740 car.), `materia`, `palabras`, `cat`.

<!-- cifras:comparacion -->
| | La Quinta Sala | La Veta |
|---|---|---|
| Sentencias | 88 (una semana) | 144 mineras (2014–2026) |
| Doctrina de una línea | 88/88 | 143/144 |
| Resumen | 88/88 | 143/144 |
| Rol de la causa | **no** | 144 (en noticias antiguas del 1.º T.A. se dedujo; ver `datos/roles_1ta.json`) |
| Fecha del fallo | solo el rango semanal | 143 |
| Región | **no** | 143 |
| Empresa o grupo minero | **no** | 135 |
| Mineral | **no** | 129 |
| Enlace a la sentencia | **no** | 80 |
| Enlace al expediente | **no** | 100 |
| Historia de la causa | **no** | 10 |
| Normas citadas | a mano | del texto íntegro (79) |
| Artículos indexados | **no** | 69 |
| Rastro de la Corte Suprema | **no** | 34 |
| Ministro redactor | **no** | 8 (solo 3.º T.A.) |
| Vídeo de los alegatos | **no** | 4 |
| Datos abiertos | **no** | CSV, JSON y RSS |
| Mapa y gráficos | **no** | mapa por región y 6 gráficos, que filtran las fichas |
| Filtros | sala, resultado | tribunal, resultado, PDF, Corte Suprema, región, mineral, empresa, tema, año, 9 materias |
<!-- /cifras:comparacion -->

**Dónde les ganamos: trazabilidad.** Ellos publican doctrina sin rol, sin fecha
individual, sin región y sin enlace al fallo — hay que creerles. Cada ficha nuestra
lleva de vuelta al expediente del tribunal, y cuenta la causa entera: si hubo
cautelar, si se concilió, qué dijo la Corte Suprema. Y como tenemos el PDF, el índice de
normas sale del texto y no de lo que el editor recordó teclear: se puede preguntar
qué fallos aplican el art. 17 N° 8 de la Ley 20.600 y obtener la respuesta.

**Dónde nos ganan: la profundidad del texto, y quién lo firma.**

La cobertura está pareja: casi todas las causas tienen doctrina y resumen, y la que
falta se muestra con su carátula y la marca «Doctrina pendiente». Lo que sigue sin
estar parejo es el fondo:

<!-- cifras:profundidad -->
- Sus resúmenes promedian **740 caracteres**; los nuestros, **492**.
  Los suyos explican el razonamiento; los nuestros dicen qué se discutió y cómo terminó.
- Sus doctrinas promedian 124 caracteres y las nuestras 100, por la misma razón.
- De los 143 titulares, 59 los escribió el propio tribunal en su
  sala de prensa y 84 los redactó un modelo de lenguaje leyendo el fallo —o,
  donde no hay PDF, lo que el tribunal publicó de él—, en una
  sesión aparte y no en el flujo diario. Cada ficha dice cuál es cuál. Los propios están
  anclados al resolutivo y no inventan, pero **no los revisó un abogado**, y los de La Quinta
  Sala los escribe uno. Antes de que alguien litigue con esto delante, eso tiene que cambiar.

Eso no lo cierra más código. Lo que sí cierra el código es el otro hueco: 64 de las
144 causas no publican PDF —solo enlace al expediente o la noticia—, y por eso el índice de
normas llega a 79 y no a 144.
<!-- /cifras:profundidad -->

## PDF escaneados

Los fallos del 2.º T.A. anteriores a ~2019 se publicaron como imagen, sin capa de
texto. `extraer` los detecta y los marca `estado_texto='escaneado'` en vez de
guardar una cadena vacía; `ocr` los rescata con tesseract en español. Es lento
(1-3 s por página), así que va como paso aparte y opcional.

## Las cifras de hoy

Las escribe `python3 cli.py cifras` desde la base, y el workflow diario las rehace.

<!-- cifras:estado -->
**144 sentencias mineras de 983 en la base, 143 con doctrina y resumen.**

| | |
|---|---|
| doctrina + resumen | 143 / 144 |
| acoge / rechaza / otro | 43 / 62 / 39 |
| con empresa / mineral / región | 135 / 129 / 143 |
| texto íntegro | 79 |
| rastro de la Corte Suprema | 34 |
| historia de la causa | 10 |
| artículos indexados | 69 |
| con vídeo de alegatos | 4 |
<!-- /cifras:estado -->
