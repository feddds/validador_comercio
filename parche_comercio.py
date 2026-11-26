import pathlib, re, shutil

p = pathlib.Path("app.py")
if not p.exists():
    print("❌ No encontré app.py en esta carpeta. Entrá a la carpeta de Comercio y corré de nuevo.")
    raise SystemExit

orig = p.read_text(encoding="utf-8", errors="ignore")
bak = p.with_name("app.py.bak_estado")
shutil.copy(p, bak)
print(f"✅ Backup guardado en {bak}")

s = orig

# 1. Tabla afiliados con estado + fecha_baja + migración
old_table = """c.execute(\"\"\"CREATE TABLE IF NOT EXISTS afiliados
             (documento TEXT PRIMARY KEY, nombre TEXT, nacimiento TEXT, sexo TEXT, cobertura INTEGER)\"\"\")"""
new_table = """c.execute(\"\"\"CREATE TABLE IF NOT EXISTS afiliados
             (documento TEXT PRIMARY KEY, nombre TEXT, nacimiento TEXT, sexo TEXT, cobertura INTEGER,
              estado INTEGER DEFAULT 1, fecha_baja TEXT DEFAULT '')\"\"\")
# Migración para bases viejas sin estado
cols = [r[1] for r in c.execute("PRAGMA table_info(afiliados)").fetchall()]
if "estado" not in cols:
    c.execute("ALTER TABLE afiliados ADD COLUMN estado INTEGER DEFAULT 1")
if "fecha_baja" not in cols:
    c.execute("ALTER TABLE afiliados ADD COLUMN fecha_baja TEXT DEFAULT ''")"""

if old_table in s:
    s = s.replace(old_table, new_table)
    print("✅ Parche 1: tabla afiliados con estado")
else:
    # Si ya tiene estado, no duplicar
    if "estado INTEGER DEFAULT 1" not in s:
        print("⚠️ No encontré la tabla exacta, revisá a mano el CREATE TABLE afiliados")
    else:
        print("✅ Parche 1: ya tenía estado, lo salto")

# 2. Reemplazar el bloque de subir Excel en admin() por lógica completa
# Buscamos desde 'if request.method=="POST" and "excel"' hasta 'flash('Importados'
pattern = re.compile(
    r'if request\.method=="POST" and "excel" in request\.files:.*?flash\([^\n]*Importados[^\n]*\)',
    re.DOTALL
)
nuevo_bloque = '''if request.method=="POST" and "excel" in request.files:
            f=request.files["excel"]
            if f.filename:
                df=pd.read_excel(f)
                df.columns=[str(x).strip().lower() for x in df.columns]
                nuevos=actualizados=reactivados=0
                docs_excel=set()
                hoy_str=date.today().strftime("%d/%m/%Y")
                for _,row in df.iterrows():
                    try:
                        doc=re.sub(r"\\D","", str(row["documento"]).split(".")[0]) if pd.notna(row["documento"]) else ""
                        if not doc: continue
                        docs_excel.add(doc)
                        nac=row["nacimiento"]
                        nac_str = pd.to_datetime(nac).strftime("%d/%m/%Y") if pd.notna(nac) else ""
                        nombre=str(row["nombre"]).strip()
                        sexo=str(row["sexo"]).strip()
                        cobertura=int(row["cobertura"])
                        existe=c.execute("SELECT estado FROM afiliados WHERE documento=?", (doc,)).fetchone()
                        if not existe:
                            c.execute("INSERT INTO afiliados (documento,nombre,nacimiento,sexo,cobertura,estado,fecha_baja) VALUES (?,?,?,?,?,1,'')",
                                      (doc,nombre,nac_str,sexo,cobertura))
                            nuevos+=1
                        else:
                            if existe["estado"]==2:
                                reactivados+=1
                            else:
                                actualizados+=1
                            c.execute("UPDATE afiliados SET nombre=?, nacimiento=?, sexo=?, cobertura=?, estado=1, fecha_baja='' WHERE documento=?",
                                      (nombre,nac_str,sexo,cobertura,doc))
                    except Exception as e: print(e)
                # BAJAS: estaban activos pero NO vinieron en este Excel
                bajas=0
                if docs_excel:
                    activos=c.execute("SELECT documento FROM afiliados WHERE estado=1").fetchall()
                    for r in activos:
                        if r["documento"] not in docs_excel:
                            c.execute("UPDATE afiliados SET estado=2, fecha_baja=? WHERE documento=?", (hoy_str, r["documento"]))
                            bajas+=1
                c.commit()
                flash(f"Listo: {len(docs_excel)} en Excel | Nuevos: {nuevos} | Actualizados: {actualizados} | Reactivados: {reactivados} | Dados de baja: {bajas}")'''

if pattern.search(s):
    s = pattern.sub(nuevo_bloque, s, count=1)
    print("✅ Parche 2: subir Excel ahora da altas, bajas y reactivaciones")
else:
    print("⚠️ No encontré el bloque de subir Excel. Revisá que sea 'if request.method==\"POST\" and \"excel\" in request.files'")

# 3. Que autorizaciones y api solo usen activos
s = s.replace(
    'af=c.execute("SELECT * FROM afiliados WHERE documento=?", (dni,)).fetchone()',
    'af=c.execute("SELECT * FROM afiliados WHERE documento=? AND estado=1", (dni,)).fetchone()'
)
# Variante con espacios distintos
s = s.replace(
    "af = c.execute(\"SELECT * FROM afiliados WHERE documento=?\", (dni,)).fetchone()",
    "af = c.execute(\"SELECT * FROM afiliados WHERE documento=? AND estado=1\", (dni,)).fetchone()"
)
print("✅ Parche 3: autorizaciones solo aceptan activos")

# 4. Mostrar estado en ADMIN_HTML si existe la tabla de afiliados
if "<th>Cobertura</th>" in s and "Estado" not in s.split("<th>Cobertura</th>")[1].split("</tr>")[0]:
    s = s.replace("<th>Cobertura</th>", "<th>Cobertura</th><th>Estado</th>", 1)
    print("✅ Parche 4: columna Estado en admin")

p.write_text(s, encoding="utf-8")
print("\n🎉 LISTO! Parche aplicado. Ahora corré: python app.py")
print("Si algo sale mal, tenés el backup en app.py.bak_estado")
