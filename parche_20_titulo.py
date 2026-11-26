import pathlib, re
p = pathlib.Path("app.py")
t = p.read_text(encoding="utf-8", errors="ignore")

# 1. Arreglar el titulo roto: cualquier cosa rara antes de LIQUIDACION
# Busca el h1 de liquidacion y lo deja limpio
t = re.sub(r"<h1>.*?LIQUIDACION - Pendientes</h1>", "<h1>LIQUIDACION - Pendientes</h1>", t)
t = re.sub(r"<h1>.*?LIQUIDACION Nro", "<h1>LIQUIDACION Nro", t)
# 2. Sacar cualquier caracter raro que haya quedado en ese bloque
# Reemplazar LIQUIDACIÓN con acento por sin acento en todo el archivo
t = t.replace("LIQUIDACIÓN", "LIQUIDACION").replace("Liquidación", "Liquidacion").replace("liquidación", "liquidacion")
t = t.replace("Autorización", "Autorizacion").replace("autorización", "autorizacion").replace("Autorizacion Nro", "Autorizacion Nro")

p.write_text(t, encoding="utf-8")
print("Titulo limpio OK")
