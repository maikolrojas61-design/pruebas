"""Extrae resultados de get_price_history (MCP keppa_prueba) desde un transcript
de Claude Code (.jsonl) y los guarda como data/backtest/raw/<ASIN>.json.

Puente temporal mientras no haya clave de la API de Keepa en .env.
Si hay varios resultados del mismo ASIN, se queda con el de mayor rangeDays
y, a igualdad, el más reciente.

Uso: python3 execution/extraer_historiales_transcript.py <transcript.jsonl> [salida_dir]
"""
import json
import sys
from pathlib import Path


def textos(content):
    if isinstance(content, str):
        yield content
    elif isinstance(content, list):
        for b in content:
            if isinstance(b, dict) and b.get("type") == "text":
                yield b.get("text", "")


def main():
    src = Path(sys.argv[1])
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "data/backtest/raw")
    out.mkdir(parents=True, exist_ok=True)
    usos = set()
    mejores = {}
    for linea in src.open():
        d = json.loads(linea)
        c = d.get("message", {}).get("content")
        if not isinstance(c, list):
            continue
        for b in c:
            if b.get("type") == "tool_use" and b.get("name", "").endswith("get_price_history"):
                usos.add(b["id"])
            elif b.get("type") == "tool_result" and b.get("tool_use_id") in usos:
                for t in textos(b.get("content")):
                    try:
                        r = json.loads(t)
                    except json.JSONDecodeError:
                        continue
                    if "asin" not in r or "series" not in r:
                        continue
                    previo = mejores.get(r["asin"])
                    if previo is None or r.get("rangeDays", 0) >= previo.get("rangeDays", 0):
                        mejores[r["asin"]] = r
    for asin, r in mejores.items():
        (out / f"{asin}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
        print(asin, r.get("rangeDays"), r.get("title", "")[:60])


if __name__ == "__main__":
    main()
