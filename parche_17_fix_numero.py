import pathlib, re
p = pathlib.Path("app.py")
t = p.read_text(encoding="utf-8")

# Solo arreglar dentro del bloque de liquidacion
inicio = t.find("# ===== PARCHE 12 LIQUIDACION")
fin = t.find("# ===== PARCHE 14", inicio)
if inicio == -1:
    print("No encontre bloque 12")
else:
    bloque = t[inicio:fin]
    # 1. id -> numero
    bloque = bloque.replace("ORDER BY id", "ORDER BY numero")
    bloque = bloque.replace("WHERE id=?", "WHERE numero=?")
    bloque = bloque.replace("r[0]", "r[0]") # numero ya es r[0], queda
    # 2. Troqueles correctos: antes usaba r[7] y r[11], ahora r[6] y r[10]
    bloque = bloque.replace("r[7] if len(r)>7 else ''", "r[6] if len(r)>6 else ''")
    bloque = bloque.replace("r[11] if len(r)>11 else ''", "r[10] if len(r)>10 else ''")
    # 3. En historial, el header decia ID, lo dejamos como Nro
    bloque = bloque.replace("<th>ID</th>", "<th>Nro</th>")
    t = t[:inicio] + bloque + t[fin:]
    print("Bloque liquidacion arreglado: numero + troqueles")

p.write_text(t, encoding="utf-8")
print("Parche 17 aplicado OK")
