import pathlib, re
p = pathlib.Path("app.py")
t = p.read_text(encoding="utf-8")
# 1. Borro las lineas malas que metio el parche_06
lineas = t.splitlines()
lineas2 = [l for l in lineas if "precio = round(precio/100, 2) if precio >= 1000 else precio" not in l]
print("Borre", len(lineas)-len(lineas2), "lineas malas")
t = "\n".join(lineas2)

# 2. Arreglo el try: precio = float(...) en una sola linea -> lo paso a bloque multilinea con /100
# Busca: try: precio = float(.....)  [con o sin except en la misma linea]
def fix_try(m):
    inner = m.group(1)  # lo que esta dentro de float(...)
    return f"try:\n                    precio = float({inner})\n                    if precio >= 1000:\n                        precio = round(precio/100, 2)"
t, n = re.subn(r"try:\s*precio\s*=\s*float\((.*?)\)\s*\n", fix_try, t)
print("try: precio arreglados:", n)

# 3. Si quedo algun precio=float suelto sin correccion (en otras funciones), lo corrijo bien con bloque
# No tocamos nada mas para no romper
p.write_text(t, encoding="utf-8")
print("Parche 07 aplicado OK")
