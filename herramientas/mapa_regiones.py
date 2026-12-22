"""Genera datos/regiones.json: el contorno de las regiones para el mapa del panorama.

Se corre a mano y solo cuando cambia la división regional. El sitio se arma con
el JSON ya versionado, sin GDAL ni shapely, así que esto no corre en GitHub Actions.

Fuente: «División Político Administrativa 2023» de SUBDERE, escala 1:50.000.
https://ide.subdere.gov.cl/descargas-con-filtros/
Su metadato declara EPSG:5360 (SIRGAS-Chile 2002, geográficas) y el .prj coincide.

La capa pesa 260 MB: conviene bajarla y descomprimirla fuera del repositorio.

    python3 -m venv geo && geo/bin/pip install 'shapely>=2.1' pyogrio pyproj
    geo/bin/python herramientas/mapa_regiones.py …/REGIONES/REGIONES_v1.shp
"""
import json
import sys
from pathlib import Path

import numpy as np
import pyogrio
import pyproj
import shapely

ORIGEN, DESTINO = 5360, 5361      # geográficas -> UTM 19S, mismo datum
ALTO = 640                        # alto del dibujo, en unidades del viewBox
TOLERANCIA = 3500                 # metros; el dibujo queda a unos 6,7 km por unidad
ISLA_MINIMA = 150e6               # m²: bajo eso, a esta escala es un punto
OESTE = -77.0                     # deja fuera Juan Fernández, San Félix y Rapa Nui

# Código único territorial -> nombre con que el boletín llama a la región.
NOMBRE = {"15": "Arica y Parinacota", "01": "Tarapacá", "02": "Antofagasta", "03": "Atacama",
          "04": "Coquimbo", "05": "Valparaíso", "13": "Metropolitana", "06": "O'Higgins",
          "07": "Maule", "16": "Ñuble", "08": "Biobío", "09": "La Araucanía", "14": "Los Ríos",
          "10": "Los Lagos", "11": "Aysén", "12": "Magallanes"}


def leer(ruta):
    meta, _, geom, campos = pyogrio.raw.read(ruta, columns=["CUT_REG"])
    datum = pyproj.CRS(meta["crs"]).datum.name if meta["crs"] else None
    if not datum or "SIRGAS" not in datum:
        raise SystemExit(f"La capa declara el datum {datum!r}, y se esperaba SIRGAS-Chile.")
    regiones = dict(zip(campos[0], shapely.from_wkb(geom)))
    if set(regiones) != set(NOMBRE):
        raise SystemExit(f"Los códigos de región no calzan: {sorted(set(regiones) ^ set(NOMBRE))}")
    return regiones


def main(ruta, salida):
    regiones = leer(ruta)
    a_utm = pyproj.Transformer.from_crs(ORIGEN, DESTINO, always_xy=True)
    codigos = list(NOMBRE)
    capas = []
    for c in codigos:
        partes = shapely.get_parts(regiones[c])
        partes = partes[shapely.bounds(partes)[:, 0] > OESTE]
        partes = shapely.transform(partes, lambda xy: np.column_stack(a_utm.transform(xy[:, 0], xy[:, 1])))
        areas = shapely.area(partes)
        capas.append(shapely.multipolygons(partes[(areas >= ISLA_MINIMA) | (areas == areas.max())]))
    capas = np.array(capas)
    print("vértices de entrada:", shapely.get_num_coordinates(capas).sum(),
          "| cobertura válida:", shapely.coverage_is_valid(capas))
    # Simplifica la cobertura entera: el límite entre dos regiones se conserva
    # como una sola línea y no aparecen huecos ni traslapes entre ellas.
    simples = shapely.coverage_simplify(capas, TOLERANCIA)

    x0, y0, x1, y1 = shapely.total_bounds(simples)
    k = ALTO / (y1 - y0)
    dibujo = {}
    for c, g in zip(codigos, simples):
        trazos = []
        for p in shapely.get_parts(g):
            for anillo in [p.exterior, *p.interiors]:
                xy = np.round((shapely.get_coordinates(anillo) - (x0, y1)) * (k, -k), 1)
                xy = xy[np.r_[True, np.any(np.diff(xy, axis=0) != 0, axis=1)]][:-1]
                if len(xy) >= 3:
                    trazos.append("M" + "L".join(f"{x:g} {y:g}" for x, y in xy) + "Z")
        dibujo[NOMBRE[c]] = "".join(trazos)
    datos = {
        "fuente": "División Político Administrativa 2023, SUBDERE (escala 1:50.000)",
        "sistema": f"EPSG:{DESTINO} (SIRGAS-Chile 2002 / UTM 19S), desde EPSG:{ORIGEN}",
        "tolerancia_m": TOLERANCIA,
        "ancho": round((x1 - x0) * k, 1), "alto": ALTO,
        "regiones": dibujo,
    }
    Path(salida).write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("vértices de salida:", shapely.get_num_coordinates(simples).sum(),
          "| válidas:", bool(shapely.is_valid(simples).all()),
          "| cobertura:", shapely.coverage_is_valid(simples),
          "| km por unidad:", round(1 / k / 1000, 2),
          "| bytes:", Path(salida).stat().st_size, "| ancho:", datos["ancho"])
    antes, ahora = shapely.area(capas), shapely.area(simples)
    for c, a, b in zip(codigos, antes, ahora):
        print(f"  {NOMBRE[c]:20} {a/1e6:10.0f} km² -> {b/1e6:10.0f} km² ({100*(b/a-1):+.1f} %)")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else
         Path(__file__).resolve().parent.parent / "datos" / "regiones.json")
