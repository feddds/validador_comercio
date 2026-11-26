import pathlib, re
p = pathlib.Path("app.py")
t = p.read_text(encoding="utf-8")
print("=== ANTES lineas 150-165 ===")
for i, l in enumerate(t.splitlines(), 1):
    if 150 <= i <= 165:
        print(i, repr(l))

# 1. Despega el except que quedo pegado: "precio = round(...) except: precio=0" -> 2 lineas
t, n1 = re.subn(r"(precio\s*=\s*round\(precio/100.*?\))\s+except:\s*precio=0", r"\1\n                    except: precio=0", t)
print("Despegados:", n1)

# 2. Si quedo algun "precio = round... if precio >=1000" suelto dentro de un try de una linea, lo borro y lo dejo limpio
# Borra lineas que sean solo "precio = round(precio/100, 2) if precio >= 1000 else precio" sin indent correcto dentro de try inline
# Ya esta arreglado arriba, no borramos mas

# 3. Si hay un "try:" solo sin contenido, lo arreglamos: busca "try:\n                    precio = round"
# No hace falta

p.write_text(t, encoding="utf-8")
print("=== DESPUES lineas 150-165 ===")
t2 = p.read_text(encoding="utf-8")
for i, l in enumerate(t2.splitlines(), 1):
    if 150 <= i <= 165:
        print(i, repr(l))
print("Parche 08 aplicado OK")
