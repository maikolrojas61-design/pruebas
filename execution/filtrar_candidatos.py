"""Aplica los filtros en código de la directiva radar_juguetes (sección 5, v3)
a resultados de get_products (MCP keppa_prueba) guardados en un transcript.

Filtros:
  - listedSince entre 12 y 30 meses atrás
  - precio de Amazon hoy <= 1.05 x referencia (referencia = mayor entre LISTPRICE y AMAZON avg180)
  - Amazon sin stock entre 5% y 60% en 90 días (intermitente, no ausente)
  - monthlySold >= 100
  - deduplicar por parentAsin (se queda el de mejor ranking)

Uso: python3 execution/filtrar_candidatos.py <transcript.jsonl> [salida_dir]
Salida: <salida_dir>/candidatos.json y candidatos.md
"""
import json
import sys
from datetime import date, datetime
from pathlib import Path

MESES_MIN, MESES_MAX = 12, 30
OOS_MIN, OOS_MAX = 5, 60
VENTAS_MIN = 100
TOPE_PRECIO = 1.05


def usd(x):
    if not x:
        return None
    return float(str(x).split()[0])


def productos_del_transcript(src):
    usos, vistos = set(), {}
    for linea in Path(src).open():
        d = json.loads(linea)
        c = d.get("message", {}).get("content")
        if not isinstance(c, list):
            continue
        for b in c:
            if b.get("type") == "tool_use" and b.get("name", "").endswith("get_products"):
                usos.add(b["id"])
            elif b.get("type") == "tool_result" and b.get("tool_use_id") in usos:
                cont = b.get("content")
                textos = [cont] if isinstance(cont, str) else [x.get("text", "") for x in cont or [] if isinstance(x, dict)]
                for t in textos:
                    try:
                        r = json.loads(t)
                    except json.JSONDecodeError:
                        continue
                    for p in r.get("products", []):
                        vistos[p["asin"]] = p
    return list(vistos.values())


def evaluar(p, hoy):
    pr = p.get("prices", {})
    amz = pr.get("AMAZON", {})
    lista = usd(pr.get("LISTPRICE", {}).get("current"))
    ref = max(v for v in (lista, usd(amz.get("avg180")), 0) if v is not None)
    actual = usd(amz.get("current"))
    listed = datetime.fromisoformat(p["listedSince"].replace("Z", "+00:00")).date() if p.get("listedSince") else None
    meses = (hoy - listed).days / 30.44 if listed else None
    oos = amz.get("outOfStockPercentage90")
    motivos = []
    if meses is None or not (MESES_MIN <= meses <= MESES_MAX):
        motivos.append(f"edad {meses:.0f}m" if meses else "sin listedSince")
    if not actual or not ref or actual > TOPE_PRECIO * ref:
        motivos.append("precio Amazon alto o sin oferta")
    if oos is None or not (OOS_MIN <= oos <= OOS_MAX):
        motivos.append(f"Amazon sin stock {oos}%")
    if (p.get("monthlySold") or 0) < VENTAS_MIN:
        motivos.append("ventas bajas")
    return {
        "asin": p["asin"],
        "titulo": p.get("title", "")[:80],
        "marca": p.get("brand"),
        "parent": p.get("parentAsin"),
        "meses": round(meses, 1) if meses else None,
        "amazon_hoy": actual,
        "referencia": ref,
        "amazon_sin_stock_90d": oos,
        "vendedores": p.get("offerCounts", {}).get("new"),
        "ventas_mes": p.get("monthlySold"),
        "ranking": p.get("salesRank"),
        "new_max_historico": usd(pr.get("NEW", {}).get("allTimeHigh", {}).get("value")),
        "pasa": not motivos,
        "motivos": motivos,
    }


def main():
    src = sys.argv[1]
    out = Path(sys.argv[2] if len(sys.argv) > 2 else ".tmp")
    out.mkdir(parents=True, exist_ok=True)
    hoy = date.today()
    res = [evaluar(p, hoy) for p in productos_del_transcript(src)]
    res.sort(key=lambda r: r["ranking"] or 10**9)
    vistos, finales = set(), []
    for r in res:
        if r["pasa"]:
            if r["parent"] and r["parent"] in vistos:
                r["pasa"], r["motivos"] = False, ["duplicado de familia"]
            elif r["parent"]:
                vistos.add(r["parent"])
        finales.append(r)
    (out / "candidatos.json").write_text(json.dumps(finales, ensure_ascii=False, indent=1))
    filas = ["| ASIN | Producto | Meses | Amazon hoy / ref | Sin stock 90d | Vend. | Ventas/mes | Pico NEW histórico |", "|---|---|---|---|---|---|---|---|"]
    for r in finales:
        if r["pasa"]:
            filas.append(f"| {r['asin']} | {r['titulo'][:45]} | {r['meses']} | ${r['amazon_hoy']} / ${r['referencia']} | {r['amazon_sin_stock_90d']}% | {r['vendedores']} | {r['ventas_mes']} | ${r['new_max_historico']} |")
    descartes = {}
    for r in finales:
        for m in r["motivos"]:
            clave = m.split()[0]
            descartes[clave] = descartes.get(clave, 0) + 1
    md = "\n".join(filas) + f"\n\nPasan {sum(r['pasa'] for r in finales)} de {len(finales)}. Descartes por motivo: {descartes}\n"
    (out / "candidatos.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
