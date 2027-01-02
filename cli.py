#!/usr/bin/env python3
"""Boletín de jurisprudencia — línea de comandos.

  python3 cli.py ingestar            # raspa la fuente y guarda lo nuevo
  python3 cli.py bajar --n 20        # descarga los PDF pendientes
  python3 cli.py extraer             # PDF -> texto
  python3 cli.py ocr --minero --n 5  # rescata los PDF escaneados (lento)
  python3 cli.py clasificar          # marca las sentencias mineras
  python3 cli.py indexar             # normas citadas, artículos y sub-materia
  python3 cli.py preparar --auto     # titular desde la tabla de contenidos (gratis)
  python3 cli.py preparar            # vuelca a pendientes.json para redactarlo
  python3 cli.py cargar              # y lo devuelve a la base
  python3 cli.py resumir --n 10      # alternativa: API de pago
  python3 cli.py exportar            # guarda la capa curada, versionable en git
  python3 cli.py importar            # la restaura sobre lo recién raspado
  python3 cli.py sitio               # SITIO COMPLETO -> publico/ (GitHub Pages)
  python3 cli.py cifras              # reescribe las cifras del README desde la base
  python3 cli.py veta               # solo el boletín -> publico/veta.html
  python3 cli.py publicar            # boletín general -> publico/index.html
  python3 cli.py reportar --dias 7   # reporte del periodo, listo para PDF
"""
import argparse
import os
import re
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from boletin import almacen, documentos, fuentes, sitio

BASE = Path(__file__).parent
DB = BASE / "boletin.db"
# Cientos de megas: BOLETIN_PDFS permite dejarlos en otro disco.
PDFS = Path(os.environ.get("BOLETIN_PDFS") or BASE / "pdfs")


def ingestar(args):
    from boletin import curado
    try:
        registros = list(fuentes.FUENTES[args.fuente]())
        if not registros:
            raise RuntimeError("el listado vino vacío")
        curado.guardar_raspado(args.fuente, registros)
        origen = "la fuente"
    except Exception as e:
        registros = curado.leer_raspado(args.fuente)
        if registros is None:
            print(f"{args.fuente}: {type(e).__name__}: {e}", file=sys.stderr)
            sys.exit(f"{args.fuente} no responde y no hay respaldo en datos/raspado/")
        # No es un error fatal: se publica el último listado bueno y se avisa.
        print(f"::warning::{args.fuente} no responde ({type(e).__name__}), "
              f"se usa el respaldo de datos/raspado/", file=sys.stderr)
        origen = "el respaldo"

    nuevas = 0
    bases = {"1ta": fuentes.API_1TA, "2ta": fuentes.URL_2TA, "3ta": fuentes.URL_3TA}
    base = bases.get(args.fuente)
    with almacen.abrir(DB) as con:
        for reg in registros:
            for k in ("url_pdf", "url_expediente", "url_noticia", "video"):
                if reg.get(k):
                    reg[k] = fuentes.limpiar_url(reg[k], base)
            nuevas += almacen.guardar(con, reg)
    print(f"{len(registros)} sentencias en {origen}, {nuevas} nuevas")


def _nombre_pdf(fuente, rol):
    """Nombre de archivo válido también en exFAT, que no admite ':'.

    El 2TA escribe roles como 'R-51-2014 Acumula causas: R-55-2014 R-71-2015'.
    """
    return f"{fuente}_{re.sub(r'[^A-Za-z0-9.-]+', '_', rol)[:120]}.pdf"


def bajar(args):
    with almacen.abrir(DB) as con:
        pend = con.execute(
            "SELECT id, fuente, rol, url_pdf FROM sentencias "
            "WHERE ruta_pdf IS NULL AND url_pdf IS NOT NULL "
            + ("AND minero = 1 " if args.minero else "")
            + "ORDER BY puntaje_min DESC, fecha_fallo DESC LIMIT ?", (args.n,)).fetchall()
        for f in pend:
            # El rol se repite entre tribunales (D-11-2021 está en dos): sin la
            # fuente en el nombre, uno se quedaría con el PDF del otro.
            destino = PDFS / _nombre_pdf(f['fuente'], f['rol'])
            try:
                fuentes.descargar_pdf(f["url_pdf"], destino)
                almacen.actualizar(con, f["id"], ruta_pdf=str(destino))
                print(f"  ok  {f['rol']}")
            except Exception as e:
                print(f"  --  {f['rol']}: {type(e).__name__}", file=sys.stderr)
    print(f"{len(pend)} descargas intentadas")


def extraer(args):
    n = 0
    with almacen.abrir(DB) as con:
        pend = con.execute(
            "SELECT id, rol, ruta_pdf FROM sentencias "
            "WHERE texto IS NULL AND ruta_pdf IS NOT NULL LIMIT ?", (args.n,)).fetchall()
        for f in pend:
            try:
                t = documentos.texto_de_pdf(f["ruta_pdf"])
                if documentos.es_escaneado(t, documentos._paginas(f["ruta_pdf"])):
                    # PDF sin capa de texto: se marca para OCR en vez de guardar basura.
                    almacen.actualizar(con, f["id"], estado_texto="escaneado")
                    print(f"  ocr {f['rol']}  (escaneado, sin capa de texto)")
                    continue
                almacen.actualizar(con, f["id"], texto=t, estado_texto="ok")
                n += 1
                print(f"  ok  {f['rol']}  ({len(t):,} caracteres)")
            except Exception as e:
                print(f"  --  {f['rol']}: {e}", file=sys.stderr)
    print(f"{n} textos extraídos")


def resumir(args):
    from boletin import resumen
    if not resumen.hay_credenciales():
        sys.exit("sin credenciales: exporta ANTHROPIC_API_KEY o corre `ant auth login`")
    with almacen.abrir(DB) as con:
        pend = con.execute(
            "SELECT id, rol, texto FROM sentencias "
            "WHERE titular IS NULL AND texto IS NOT NULL LIMIT ?", (args.n,)).fetchall()
        for f in pend:
            r = resumen.resumir(f["rol"], documentos.trozos_relevantes(f["texto"]))
            almacen.actualizar(con, f["id"], titular=r["titular"], resumen=r["resumen"],
                               materia=r["materia"], destacada=int(r["interes"] >= 4))
            print(f"  [{r['interes']}] {f['rol']}  {r['titular']}")


def publicar(args):
    with almacen.abrir(DB) as con:
        filas = [dict(r) for r in con.execute(
            "SELECT * FROM sentencias WHERE fecha_fallo IS NOT NULL "
            "ORDER BY fecha_fallo DESC LIMIT ?", (args.n,)).fetchall()]
    ruta = sitio.generar(filas, destino=BASE / "publico" / "index.html",
                         plantillas=BASE / "plantillas")
    print(f"{len(filas)} sentencias -> {ruta}")


def reportar(args):
    """Reporte del periodo: solo sentencias ya resumidas."""
    from datetime import date, timedelta
    hasta = args.hasta or date.today().isoformat()
    desde = args.desde or (date.fromisoformat(hasta) - timedelta(days=args.dias)).isoformat()
    with almacen.abrir(DB) as con:
        filas = con.execute(
            "SELECT * FROM sentencias WHERE titular IS NOT NULL "
            "AND fecha_fallo BETWEEN ? AND ? ORDER BY fecha_fallo DESC",
            (desde, hasta)).fetchall()
    if not filas:
        sys.exit(f"nada resumido entre {desde} y {hasta}: corre `resumir` primero")
    ruta = sitio.reporte(filas, destino=BASE / "publico" / f"reporte-{hasta}.html",
                         plantillas=BASE / "plantillas", desde=desde, hasta=hasta)
    print(f"{len(filas)} sentencias -> {ruta}")


def clasificar(args):
    """Marca las sentencias mineras. Determinista, sin coste, reejecutable."""
    from boletin import correcciones
    from boletin.minero import es_minero, puntaje
    n = 0
    with almacen.abrir(DB) as con:
        for f in con.execute("SELECT id, fuente, rol, descripcion, caratulado, titular FROM sentencias"):
            campo = " ".join(filter(None, (f["descripcion"], f["caratulado"], f["titular"])))
            # Lo verificado a mano manda: un parque fotovoltaico que nombra a
            # una 'minera' vecina no es un fallo minero.
            m = correcciones.ficha(f["fuente"], f["rol"]).get("minero", es_minero(campo))
            almacen.actualizar(con, f["id"], commit=False, minero=int(m), puntaje_min=puntaje(campo))
            n += m
    print(f"{n} sentencias mineras marcadas")


def ocr(args):
    """Pasa OCR a los PDF escaneados. Lento: usar con --n bajo."""
    if not documentos.TIENE_OCR:
        sys.exit("falta OCR: sudo apt install tesseract-ocr-spa poppler-utils")
    n = 0
    # Un tesseract por documento y varios documentos a la vez: rinde mucho más
    # que dejar que cada uno abra sus propios hilos.
    os.environ.setdefault("OMP_THREAD_LIMIT", "1")

    def leer(f):
        t = documentos.ocr(f["ruta_pdf"])
        return t, documentos.es_escaneado(t, documentos._paginas(f["ruta_pdf"]))

    with almacen.abrir(DB) as con:
        pend = con.execute(
            "SELECT id, rol, ruta_pdf FROM sentencias WHERE estado_texto = 'escaneado' "
            + ("AND minero = 1 " if args.minero else "")
            + "ORDER BY fecha_fallo DESC LIMIT ?", (args.n,)).fetchall()
        with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as grupo:
            tareas = {grupo.submit(leer, f): f for f in pend}
            # La base se escribe solo desde este hilo, a medida que terminan.
            for tarea in as_completed(tareas):
                f = tareas[tarea]
                try:
                    t, vacio = tarea.result()
                except Exception as e:
                    print(f"  --  {f['rol']}: {type(e).__name__}", file=sys.stderr)
                    continue
                if vacio:
                    almacen.actualizar(con, f["id"], estado_texto="ocr_fallido")
                    print(f"  --  {f['rol']}: el OCR no sacó texto útil")
                    continue
                almacen.actualizar(con, f["id"], texto=t, estado_texto="ocr")
                n += 1
                print(f"  ok  {f['rol']}  ({len(t):,} caracteres por OCR)", flush=True)
    print(f"{n} sentencias rescatadas por OCR")


def indexar(args):
    """Extrae normas, artículos y sub-materias del texto. Gratis y reejecutable.

    Sin texto íntegro —en integración continua no se baja ningún PDF— no hay de
    dónde sacar normas, artículos ni el resultado deducido: esos campos vienen
    de la capa curada y aquí NO se tocan. Antes se pisaban con NULL y el sitio
    publicado perdía el índice de normas entero.
    """
    from boletin import (controversias, correcciones, curado, faenas, materias, normas,
                         resultados)
    del_pdf = curado.detalle()
    n = 0
    with almacen.abrir(DB) as con:
        filas = con.execute("SELECT * FROM sentencias").fetchall()
        for f in filas:
            largo = f["texto"] or ""
            corto = " ".join(filter(None, (f["titular"], f["resumen"], f["descripcion"],
                                           f["caratulado"])))
            campos = {}
            if largo:
                campos.update(
                    normas="|".join(normas.extraer(largo)) or None,
                    articulos="|".join(normas.articulos(largo)) or None,
                    submaterias="|".join(materias.clasificar(largo)),
                    # Solo se deduce cuando el tribunal no lo publica: el dato
                    # propio siempre manda sobre la heurística.
                    resuelve_inf=(controversias.resultado(largo)
                                  if not f["resuelve"] else None))
            elif not f["submaterias"]:
                campos["submaterias"] = "|".join(materias.clasificar(corto))
            cs = normas.mejor_cs(f["corte_sup"],
                                 normas.corte_suprema(largo or None, f["descripcion"]))
            if cs != f["corte_sup"]:
                campos["corte_sup"] = cs
            # Detalle minero: empresa, mineral, faena, proyecto y región. Sale de
            # lo raspado, así que se recalcula siempre, también sin PDF; lo que
            # solo decía el PDF lo pone la capa curada.
            campos.update(faenas.ficha({**dict(f), "texto": largo}))
            if f["minero"] and not largo:
                campos.update(del_pdf.get((f["fuente"], f["rol"]), {}))
            # Lo que publica el tribunal manda sobre lo deducido del PDF.
            campos["resultado"] = resultados.normalizar(
                f["resuelve"] or campos.get("resuelve_inf") or f["resuelve_inf"])
            # Después de las reglas, lo verificado a mano (datos/correcciones.json).
            arreglo = correcciones.ficha(f["fuente"], f["rol"])
            arreglo.pop("minero", None)
            campos.update(arreglo)
            if not f["origen_texto"] and f["titular"]:
                # Sin texto curado, el titular del 1TA es el de su noticia.
                campos["origen_texto"] = "tribunal" if f["fuente"] == "1ta" else None
            if campos:
                almacen.actualizar(con, f["id"], commit=False, **campos)
            n += 1
    print(f"{n} sentencias indexadas")


def preparar(args):
    """Vuelca lo pendiente a un JSON para redactar los titulares a mano o en
    una sesión de Claude Code, sin gastar API."""
    import json
    from boletin.controversias import titular_tentativo
    with almacen.abrir(DB) as con:
        items = almacen.exportar_pendientes(con, args.n)
        if args.auto:
            escritos = 0
            for it in items:
                f = con.execute("SELECT texto, resuelve FROM sentencias WHERE id=?",
                                (it["id"],)).fetchone()
                t = titular_tentativo(f["texto"], f["resuelve"])
                if not t:          # sentencia sin tabla de contenidos: se deja pendiente
                    continue
                almacen.actualizar(con, it["id"], titular=t)
                escritos += 1
            print(f"{escritos} titulares automáticos escritos "
                  f"({len(items) - escritos} sin tabla de contenidos, quedan pendientes)")
            return
    destino = BASE / "pendientes.json"
    destino.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(items)} sentencias -> {destino}")
    print("Redacta 'titular' y 'resumen' en ese archivo y luego: python3 cli.py cargar")


def cargar(args):
    """Lee pendientes.json ya redactado y lo guarda en la base."""
    import json
    ruta = Path(args.archivo)
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    n = 0
    with almacen.abrir(DB) as con:
        for it in datos:
            if not it.get("titular"):
                continue
            almacen.actualizar(con, it["id"], titular=it["titular"],
                               resumen=it.get("resumen"),
                               materia=it.get("materia", "ambiental"),
                               destacada=int(it.get("interes", 3) >= 4))
            n += 1
    print(f"{n} titulares cargados")


def veta(args):
    """Publica el boletín minero."""
    with almacen.abrir(DB) as con:
        filas = [dict(r) for r in con.execute(
            "SELECT * FROM sentencias WHERE minero = 1 "
            "ORDER BY fecha_fallo DESC").fetchall()]
        total_base = con.execute("SELECT COUNT(*) FROM sentencias").fetchone()[0]
    ruta = sitio.minero(filas, destino=BASE / "publico" / "veta.html",
                        plantillas=BASE / "plantillas", total_base=total_base)
    print(f"{len(filas)} sentencias mineras -> {ruta}")


def exportar(args):
    """Guarda la capa curada en datos/curado.json, versionable en git."""
    from boletin import curado
    with almacen.abrir(DB) as con:
        n = curado.exportar(con)
    print(f"{n} sentencias curadas -> {curado.RUTA}")


def importar(args):
    """Vuelca datos/curado.json sobre lo recién raspado."""
    from boletin import curado
    with almacen.abrir(DB) as con:
        puestas, huerfanas = curado.importar(con)
    print(f"{puestas} sentencias restauradas desde {curado.RUTA}")
    if huerfanas:
        print(f"  aviso: {huerfanas} curadas ya no aparecen en el listado del tribunal")


def sitio_completo(args):
    """Arma el sitio entero para GitHub Pages: portada, boletín y reporte."""
    from datetime import date, timedelta
    with almacen.abrir(DB) as con:
        mineras = [dict(r) for r in con.execute(
            "SELECT * FROM sentencias WHERE minero = 1 ORDER BY fecha_fallo DESC")]
        curadas = [dict(r) for r in con.execute(
            "SELECT * FROM sentencias WHERE titular IS NOT NULL AND minero = 1 "
            "AND fecha_fallo IS NOT NULL ORDER BY fecha_fallo DESC")]
        total_base = con.execute("SELECT COUNT(*) FROM sentencias").fetchone()[0]
    pub = BASE / "publico"
    sitio.minero(mineras, destino=pub / "veta.html", plantillas=BASE / "plantillas",
                 total_base=total_base)
    hasta = date.today().isoformat()
    sitio.reporte(curadas, destino=pub / "reporte.html", plantillas=BASE / "plantillas",
                  desde=min(c["fecha_fallo"] for c in curadas), hasta=hasta,
                  titulo="La Veta — jurisprudencia minero-ambiental")
    sitio.portada_sitio(mineras, destino=pub / "index.html",
                        plantillas=BASE / "plantillas", reporte="reporte.html",
                        total_base=total_base)
    from boletin import salidas
    n = salidas.datos_abiertos(mineras, pub / "datos")
    salidas.rss(mineras, pub / "feed.xml")
    salidas.mapa_del_sitio(pub, ["index.html", "veta.html", "reporte.html"])
    og = BASE / "plantillas" / "og.png"
    if og.exists():
        shutil.copyfile(og, pub / "og.png")
    # GitHub Pages salta los archivos y carpetas que empiezan con guion bajo.
    (pub / ".nojekyll").write_text("")
    print(f"sitio en {pub}/  ->  index.html · veta.html · reporte.html · "
          f"datos/ ({n} fallos) · feed.xml · sitemap.xml")


def cifras(args):
    """Reescribe las cifras del README desde la base (y cuenta las pruebas)."""
    import subprocess
    from boletin import cifras as cf
    n_pruebas = None
    if not args.sin_pruebas:
        r = subprocess.run([sys.executable, str(BASE / "pruebas.py")], cwd=BASE,
                           capture_output=True, text=True, timeout=300)
        n_pruebas = sum(1 for l in r.stdout.splitlines() if l.startswith(("  ok", "  FALLA")))
    with almacen.abrir(DB) as con:
        c = cf.calcular(con, n_pruebas)
    readme = BASE / "README.md"
    nuevo, faltan = cf.reescribir(readme.read_text(encoding="utf-8"), cf.bloques(c))
    if faltan:
        print("aviso: el README no tiene los bloques " + ", ".join(faltan))
    cambio = nuevo != readme.read_text(encoding="utf-8")
    readme.write_text(nuevo, encoding="utf-8")
    print(f"README: {c['mineras']} mineras de {c['total']}, {n_pruebas or '?'} pruebas"
          f" · {'actualizado' if cambio else 'sin cambios'}")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("ingestar"); a.add_argument("--fuente", default="2ta"); a.set_defaults(f=ingestar)
    a = sub.add_parser("bajar")
    a.add_argument("--n", type=int, default=20)
    a.add_argument("--minero", action="store_true", help="solo sentencias mineras")
    a.set_defaults(f=bajar)
    a = sub.add_parser("extraer");  a.add_argument("--n", type=int, default=20); a.set_defaults(f=extraer)
    a = sub.add_parser("resumir");  a.add_argument("--n", type=int, default=10); a.set_defaults(f=resumir)
    a = sub.add_parser("publicar"); a.add_argument("--n", type=int, default=60); a.set_defaults(f=publicar)
    a = sub.add_parser("clasificar"); a.set_defaults(f=clasificar)
    a = sub.add_parser("ocr")
    a.add_argument("--n", type=int, default=10)
    a.add_argument("--minero", action="store_true")
    a.set_defaults(f=ocr)
    a = sub.add_parser("indexar"); a.set_defaults(f=indexar)
    a = sub.add_parser("preparar")
    a.add_argument("--n", type=int, default=40)
    a.add_argument("--auto", action="store_true",
                   help="escribe titulares desde la tabla de contenidos, sin intervención")
    a.set_defaults(f=preparar)
    a = sub.add_parser("cargar")
    a.add_argument("--archivo", default=str(BASE / "pendientes.json"))
    a.set_defaults(f=cargar)
    a = sub.add_parser("exportar"); a.set_defaults(f=exportar)
    a = sub.add_parser("importar"); a.set_defaults(f=importar)
    a = sub.add_parser("veta"); a.set_defaults(f=veta)
    a = sub.add_parser("sitio"); a.set_defaults(f=sitio_completo)
    a = sub.add_parser("cifras"); a.add_argument("--sin-pruebas", action="store_true")
    a.set_defaults(f=cifras)
    a = sub.add_parser("reportar")
    a.add_argument("--dias", type=int, default=7)
    a.add_argument("--desde"); a.add_argument("--hasta")
    a.set_defaults(f=reportar)

    args = p.parse_args()
    args.f(args)


if __name__ == "__main__":
    main()
