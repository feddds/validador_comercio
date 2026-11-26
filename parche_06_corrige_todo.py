import pathlib, re
p = pathlib.Path("app.py")
t = p.read_text(encoding="utf-8")
print("=== LINEAS CON PRECIO ANTES ===")
for i, line in enumerate(t.splitlines(), 1):
    if "precio" in line.lower() and ("float" in line or "med.get" in line):
        print(i, line.strip())

# 1. Donde sea que diga precio = float(...) le agregamos /100 si es >=1000
# Esto lo agarra en buscar_medicamento y en VALIDAR, en cualquier lado
t2, n1 = re.subn(
    r"(precio\s*=\s*float\(.*?\n)",
    lambda m: m.group(1) + "                    precio = round(precio/100, 2) if precio >= 1000 else precio\n",
    t
)
print("Correcciones precio=float:", n1)
t = t2

# 2. Si en api_medicamento devuelve med.get("precio") directo, lo normalizamos tambien
t2, n2 = re.subn(
    r'"precio":\s*med\.get\("precio"\)',
    '"precio": round(float(str(med.get("precio","0")).replace(",","."))/100,2) if float(str(med.get("precio","0")).replace(",",".")) >= 1000 else float(str(med.get("precio","0")).replace(",","."))',
    t
)
print("Correcciones api:", n2)
t = t2

p.write_text(t, encoding="utf-8")
print("=== LINEAS CON PRECIO DESPUES ===")
for i, line in enumerate(t.splitlines(), 1):
    if "precio = round(precio/100" in line:
        print(i, line.strip())
print("Parche 06 aplicado OK - Ctrl+C y python app.py")
