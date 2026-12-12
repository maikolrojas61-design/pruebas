"""Backtest de la "huella" previa a una subida de precio.

Lee historiales de Keepa (formato de get_price_history, en data/backtest/raw/)
y para cada ASIN:
  1. Encuentra la fecha del salto T: primer día en que el precio NEW >= 1.4 x lista
     y la mediana de NEW de los 60 días siguientes sigue >= 1.3 x lista.
     Se ignoran los primeros 90 días de datos (picos de lanzamiento) y la
     temporada navideña (15 nov a 15 ene), que imita escasez.
  2. Mide cómo se veía el producto 90 y 180 días antes de T.
  3. Mide la ventana de compra: último día con precio <= 1.05 x lista antes de T.

Uso: python3 execution/backtest_huella.py [raw_dir] [salida_dir]
Salidas: <salida_dir>/backtest_huella.json y backtest_huella.md
Las series vienen submuestreadas (~80 puntos), así que los % son aproximados.
"""
import json
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

UMBRAL_SALTO = 1.4
UMBRAL_SOSTENIDO = 1.3
UMBRAL_COMPRA = 1.05
DIAS_SOSTENIDO = 60
DIAS_LANZAMIENTO = 90  # se ignoran picos de preventa/lanzamiento


def es_navidad(dia):
    return dia.month == 12 or (dia.month == 11 and dia.day >= 15) or (dia.month == 1 and dia.day <= 15)


def d(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).date()


def escalon(points):
    """Convierte puntos [{date,value}] en lista ordenada [(date, value)]."""
    return sorted(((d(p["date"]), p["value"]) for p in points), key=lambda t: t[0])


def valor_en(serie, dia):
    """Valor vigente en `dia` (función escalón). None si no hay dato o sin oferta."""
    v = None
    for f, x in serie:
        if f > dia:
            break
        v = x
    return v


def rango(inicio, fin):
    dia = inicio
    while dia <= fin:
        yield dia
        dia += timedelta(days=1)


def pct_con_stock(serie, fin, dias):
    ini = fin - timedelta(days=dias)
    if not serie or ini < serie[0][0]:
        ini = max(ini, serie[0][0]) if serie else ini
    total = con = 0
    for dia in rango(ini, fin):
        total += 1
        if valor_en(serie, dia) is not None:
            con += 1
    return round(100 * con / total) if total else None


def analizar(r, hoy):
    s = {k: escalon(v["points"]) for k, v in r["series"].items()}
    lista_vals = [x for _, x in s.get("LISTPRICE", []) if x]
    new, amz = s.get("NEW", []), s.get("AMAZON", [])
    # Lección v1: LISTPRICE suele estar viejo. Referencia = mayor entre LISTPRICE
    # y la mediana del precio de Amazon cuando tenía stock.
    amz_vals = [x for _, x in amz if x is not None]
    candidatos = [v for v in (lista_vals[-1] if lista_vals else None,
                              statistics.median(amz_vals) if amz_vals else None) if v]
    lista = round(max(candidatos), 2) if candidatos else None
    if not lista:
        return {"asin": r["asin"], "error": "sin precio de referencia"}
    sellers, sold = s.get("COUNT_NEW", []), s.get("MONTHLY_SOLD", [])
    # inicio = primera oferta NEW real (aprox. de listedSince; tope de 3 años de datos)
    inicio = min(f for f, x in new if x is not None)

    salto = None
    pico_reciente = False
    for dia in rango(new[0][0], hoy):
        v = valor_en(new, dia)
        if v is None or v < UMBRAL_SALTO * lista:
            continue
        if (dia - inicio).days < DIAS_LANZAMIENTO or es_navidad(dia):
            continue
        fin = dia + timedelta(days=DIAS_SOSTENIDO)
        if fin > hoy:
            pico_reciente = True
            break
        ventana = [valor_en(new, x) for x in rango(dia, fin)]
        ventana = [x for x in ventana if x is not None]
        if ventana and statistics.median(ventana) >= UMBRAL_SOSTENIDO * lista:
            salto = dia
            break

    res = {
        "asin": r["asin"],
        "titulo": r.get("title", "")[:70],
        "lista": lista,
        "new_hoy": r["series"]["NEW"].get("current"),
        "multiplo_hoy": round((r["series"]["NEW"].get("current") or 0) / lista, 2),
        "inicio_datos": str(inicio),
        "fecha_salto": str(salto) if salto else None,
        "solo_pico_reciente": salto is None and pico_reciente,
    }
    ultimo_amz = max((f for f, x in amz if x is not None), default=None)
    res["ultimo_dia_amazon_con_stock"] = str(ultimo_amz) if ultimo_amz else None
    if not salto:
        return res

    ultimo_barato = None
    for dia in rango(inicio, salto):
        precios = [p for p in (valor_en(amz, dia), valor_en(new, dia)) if p is not None]
        if precios and min(precios) <= UMBRAL_COMPRA * lista:
            ultimo_barato = dia
    res["ultimo_dia_barato_en_amazon"] = str(ultimo_barato) if ultimo_barato else None
    res["dias_ventana_hasta_salto"] = (salto - ultimo_barato).days if ultimo_barato else None
    res["edad_al_salto_dias"] = (salto - inicio).days

    pico = max(((f, x) for f, x in sellers if x is not None and f <= salto), key=lambda t: t[1], default=(None, None))
    res["vendedores_pico"] = pico[1]
    res["fecha_vendedores_pico"] = str(pico[0]) if pico[0] else None
    res["vendedores_en_salto"] = valor_en(sellers, salto)

    for k in (90, 180):
        dia = salto - timedelta(days=k)
        if dia < inicio:
            res[f"T-{k}"] = None
            continue
        v_ahora = valor_en(sellers, dia)
        v_antes = valor_en(sellers, dia - timedelta(days=60))
        p_new = valor_en(new, dia)
        res[f"T-{k}"] = {
            "fecha": str(dia),
            "amazon_con_stock_90d_pct": pct_con_stock(amz, dia, 90),
            "vendedores": v_ahora,
            "vendedores_hace_60d": v_antes,
            "cambio_vendedores_pct": round(100 * (v_ahora - v_antes) / v_antes) if v_ahora and v_antes else None,
            "new_vs_lista": round(p_new / lista, 2) if p_new else None,
            "ventas_mes": valor_en(sold, dia),
            "edad_dias": (dia - inicio).days,
        }
    return res


def tabla_md(resultados):
    filas = [
        "| ASIN | Producto | Lista | Hoy (x lista) | Salto | Último barato en Amazon | Días ventana | Vend. pico → salto | T-90: Amazon stock % / vend. Δ60d / ventas | T-180: Amazon stock % / vend. Δ60d / ventas |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in resultados:
        if r.get("error"):
            filas.append(f"| {r['asin']} | {r['error']} |")
            continue

        def snap(x):
            if not x:
                return "sin datos"
            return f"{x['amazon_con_stock_90d_pct']}% / {x['cambio_vendedores_pct']}% / {x['ventas_mes']}"

        salto = r["fecha_salto"] or ("solo pico de hoy" if r["solo_pico_reciente"] else "no")
        filas.append(
            f"| {r['asin']} | {r['titulo'][:38]} | ${r['lista']} | {r['multiplo_hoy']}x | {salto} | "
            f"{r.get('ultimo_dia_barato_en_amazon') or '-'} | {r.get('dias_ventana_hasta_salto', '-')} | "
            f"{r.get('vendedores_pico', '-')} → {r.get('vendedores_en_salto', '-')} | {snap(r.get('T-90'))} | {snap(r.get('T-180'))} |"
        )
    return "\n".join(filas)


def main():
    raw = Path(sys.argv[1] if len(sys.argv) > 1 else "data/backtest/raw")
    out = Path(sys.argv[2] if len(sys.argv) > 2 else ".tmp")
    out.mkdir(parents=True, exist_ok=True)
    hoy = date.today()
    resultados = [analizar(json.loads(p.read_text()), hoy) for p in sorted(raw.glob("*.json"))]
    (out / "backtest_huella.json").write_text(json.dumps(resultados, ensure_ascii=False, indent=1))
    md = tabla_md(resultados)
    (out / "backtest_huella.md").write_text(md + "\n")
    print(md)


if __name__ == "__main__":
    main()
