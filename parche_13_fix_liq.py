import pathlib
p = pathlib.Path("app.py")
t = p.read_text(encoding="utf-8")

# 1. Sacar el bloque que se ejecuta al inicio y falla porque 'c' todavia no existe
viejo_inicio = """# ===== PARCHE 12 LIQUIDACION =====
# Agrega columna liquidada si no existe
try:
    _cols = [r[1] for r in c.execute("PRAGMA table_info(autorizaciones)")]
    if "liquidada" not in _cols:
        c.execute("ALTER TABLE autorizaciones ADD COLUMN liquidada INTEGER DEFAULT 0")
        c.execute("ALTER TABLE autorizaciones ADD COLUMN nro_liquidacion TEXT DEFAULT ''")
        c.execute("ALTER TABLE autorizaciones ADD COLUMN fecha_liquidacion TEXT DEFAULT ''")
        conn.commit()
        print("Columna liquidada agregada")
except Exception as e:
    print("Error columna liquidada:", e)
"""
if viejo_inicio in t:
    t = t.replace(viejo_inicio, "# ===== PARCHE 12 LIQUIDACION (columnas se agregan dentro de cada funcion) =====\n")
    print("Bloque inicio malo sacado OK")
else:
    print("No encontre bloque inicio exacto, lo busco por partes")

# 2. Funcion helper que agrega columnas cuando YA esta conectada la DB
helper = '''
def asegurar_columnas_liquidacion():
    try:
        _cols = [r[1] for r in c.execute("PRAGMA table_info(autorizaciones)")]
        if "liquidada" not in _cols:
            c.execute("ALTER TABLE autorizaciones ADD COLUMN liquidada INTEGER DEFAULT 0")
        if "nro_liquidacion" not in _cols:
            c.execute("ALTER TABLE autorizaciones ADD COLUMN nro_liquidacion TEXT DEFAULT ''")
        if "fecha_liquidacion" not in _cols:
            c.execute("ALTER TABLE autorizaciones ADD COLUMN fecha_liquidacion TEXT DEFAULT ''")
        conn.commit()
    except Exception as e:
        print("Error asegurar columnas:", e)

'''
if "asegurar_columnas_liquidacion" not in t:
    t = t.replace('# ===== PARCHE 12 LIQUIDACION', helper + '# ===== PARCHE 12 LIQUIDACION', 1)
    print("Helper agregado")

# 3. En cada funcion de liquidacion, llamar al helper al principio y arreglar redirect /login -> /
t = t.replace('if "usuario" not in session:\n        return redirect("/login")', 'asegurar_columnas_liquidacion()\n    if "usuario" not in session:\n        return redirect("/")')
# Por si alguna quedo con otro formato
t = t.replace('return redirect("/login")', 'return redirect("/")')
print("Redirects /login -> / arreglados")

p.write_text(t, encoding="utf-8")
print("Parche 13 aplicado OK")
