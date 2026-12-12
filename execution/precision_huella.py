"""Precisión de la huella: ¿cuántas veces apareció la señal sin que viniera un salto?

Recorre cada historial (formato get_price_history) día por día, cada 15 días.
Señal en el día D cuando:
  - D está fuera de Navidad (15 nov a 15 ene) y a más de 365 días del inicio,
  - los vendedores en D cayeron >= 30% desde su máximo de los 120 días previos,
  - el precio NEW en D sigue comprable (<= 1.15 x referencia).
  Variante "+amazon": además Amazon tuvo stock entre 20% y 80% de los 90 días previos.
Acierto: dentro de los 180 días siguientes hay un día con NEW >= 1.4 x ref
cuya mediana de 60 días sigue >= 1.3 x ref (misma regla que backtest_huella.py).
Tras una señal se saltan 90 días para no contar el mismo episodio dos veces.

Uso: python3 -I execution/precision_huella.py <raw_dir> <salida_dir> [ASIN ...]
Si se pasan ASINs, sólo analiza esos. Salida: <salida_dir>/precision_huella.json
"""
import json
import statistics
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from backtest_huella import escalon, es_navidad, valor_en, rango, pct_con_stock  # noqa: E402

CAIDA_MIN = 0.30
VENTANA_PICO = 120
HORIZONTE = 180
PASO = 15
COMPRABLE = 1.15


def referencia(s):
    lista = [x for _, x in s.get("LISTPRICE", []) if x]
    amz = [x for _, x in s.get("AMAZON", []) if x is not None]
    c = [v for v in (lista[-1] if lista else None, statistics.median(amz) if amz else None) if v]
    return max(c) if c else None


def hay_salto(new, ref, desde, hoy):
    for dia in rango(desde, min(desde + timedelta(days=HORIZONTE), hoy)):
        v = valor_en(new, dia)
        if v is None or v < 1.4 * ref or es_navidad(dia):
            continue
        fin = dia + timedelta(days=60)
        if fin > hoy:
            return None  # no se puede saber todavía
        w = [x for x in (valor_en(new, y) for y in rango(dia, fin)) if x is not None]
        if w and statistics.median(w) >= 1.3 * ref:
            return dia
    return False


def analizar(r, hoy):
    s = {k: escalon(v["points"]) for k, v in r["series"].items()}
    new, amz, sel = s.get("NEW", []), s.get("AMAZON", []), s.get("COUNT_NEW", [])
    ref = referencia(s)
    if not ref or not new or not sel:
        return None
    inicio = min(f for f, x in new if x is not None)
    señales = []
    dia = inicio + timedelta(days=365)
    while dia <= hoy - timedelta(days=HORIZONTE + 60):
        v = valor_en(sel, dia)
        previos = [valor_en(sel, dia - timedelta(days=k)) for k in range(1, VENTANA_PICO)]
        previos = [x for x in previos if x]
        p = valor_en(new, dia)
        if (not es_navidad(dia) and v and previos and p and p <= COMPRABLE * ref
                and v <= (1 - CAIDA_MIN) * max(previos)):
            amz_pct = pct_con_stock(amz, dia, 90) if amz else 0
            salto = hay_salto(new, ref, dia, hoy)
            señales.append({
                "fecha": str(dia), "vendedores": v, "pico_120d": max(previos),
                "amazon_stock_90d_pct": amz_pct, "precio_vs_ref": round(p / ref, 2),
                "con_amazon": 20 <= (amz_pct or 0) <= 80,
                "salto": str(salto) if salto else salto,
            })
            dia += timedelta(days=90)
            continue
        dia += timedelta(days=PASO)
    return {"asin": r["asin"], "titulo": r.get("title", "")[:60], "ref": round(ref, 2),
            "señales": señales}


def main():
    raw, out = Path(sys.argv[1]), Path(sys.argv[2])
    filtro = set(sys.argv[3:])
    hoy = date.today()
    res = []
    for f in sorted(raw.glob("*.json")):
        if filtro and f.stem not in filtro:
            continue
        a = analizar(json.loads(f.read_text()), hoy)
        if a:
            res.append(a)
    out.mkdir(parents=True, exist_ok=True)
    (out / "precision_huella.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
    tot = [x for a in res for x in a["señales"]]
    for etiqueta, grupo in (("señal base", tot), ("señal +amazon", [x for x in tot if x["con_amazon"]])):
        aciertos = sum(1 for x in grupo if x["salto"] not in (False, None))
        print(f"{etiqueta}: {len(grupo)} señales, {aciertos} seguidas de salto")
    for a in res:
        for x in a["señales"]:
            print(a["asin"], a["titulo"][:35], x["fecha"], f'{x["pico_120d"]}->{x["vendedores"]}',
                  f'amz{x["amazon_stock_90d_pct"]}%', x["precio_vs_ref"], "SALTO " + x["salto"] if x["salto"] else "-")


if __name__ == "__main__":
    main()
