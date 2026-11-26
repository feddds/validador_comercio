import pathlib, shutil
p = pathlib.Path("app.py")
orig = p.read_text(encoding="utf-8")
shutil.copy(p, "app.py.bak2")
s = orig

# --- PARCHE 1: tabla con estado ---
old_tabla = """    c.execute(\"\"\"CREATE TABLE IF NOT EXISTS afiliados
                 (documento TEXT PRIMARY KEY, nombre TEXT, nacimiento TEXT, sexo TEXT, cobertura INTEGER)\"\"\")"""

new_tabla = """    c.execute(\"\"\"CREATE TABLE IF NOT EXISTS afiliados
                 (documento TEXT PRIMARY KEY, nombre TEXT, nacimiento TEXT, sexo TEXT, cobertura INTEGER,
                  estado INTEGER DEFAULT 1, fecha_baja TEXT DEFAULT '')\"\"\")
    # Migracion: bases viejas sin estado
    cols = [r[1] for r in c.execute("PRAGMA table_info(afiliados)").fetchall()]
    if "estado" not in cols:
        c.execute("ALTER TABLE afiliados ADD COLUMN estado INTEGER DEFAULT 1")
    if "fecha_baja" not in cols:
        c.execute("ALTER TABLE afiliados ADD COLUMN fecha_baja TEXT DEFAULT ''")"""

if old_tabla in s:
    s = s.replace(old_tabla, new_tabla)
    print("✅ Parche 1 OK: tabla con estado")
else:
    print("⚠️ Parche 1 no encontró tabla, ¿ya estaba aplicado?")

# --- PARCHE 2: subir Excel con altas / bajas / reactivaciones ---
old_admin = """    if request.method=="POST" and "excel" in request.files:
        f=request.files["excel"]
        if f.filename:
            df=pd.read_excel(f)
            df.columns=[str(x).strip().lower() for x in df.columns]
            n=0
            for _,row in df.iterrows():
                try:
                    doc=re.sub(r"\\D","", str(row["documento"]).split(".")[0]) if pd.notna(row["documento"]) else ""
                    nac=row["nacimiento"]
                    nac_str = pd.to_datetime(nac).strftime("%d/%m/%Y") if pd.notna(nac) else ""
                    c.execute("INSERT OR REPLACE INTO afiliados VALUES (?,?,?,?,?)",
                              (doc, str(row["nombre"]).strip(), nac_str, str(row["sexo"]).strip(), int(row["cobertura"])))
                    n+=1
                except Exception as e: print(e)
            c.commit(); flash(f"Cargados {n} afiliados desde Excel")"""

new_admin = """    if request.method=="POST" and "excel" in request.files:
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
            bajas=0
            if docs_excel:
                activos=c.execute("SELECT documento FROM afiliados WHERE estado=1").fetchall()
                for r in activos:
                    if r["documento"] not in docs_excel:
                        c.execute("UPDATE afiliados SET estado=2, fecha_baja=? WHERE documento=?", (hoy_str, r["documento"]))
                        bajas+=1
            c.commit(); flash(f"Listo: {len(docs_excel)} en Excel | Nuevos: {nuevos} | Actualizados: {actualizados} | Reactivados: {reactivados} | Dados de baja: {bajas}")"""

if old_admin in s:
    s = s.replace(old_admin, new_admin)
    print("✅ Parche 2 OK: Excel ahora da altas, bajas y reactivaciones")
else:
    print("⚠️ Parche 2 no encontró el bloque admin")

# --- PARCHE 4b: mostrar estado en la fila de la tabla admin ---
old_fila = """{% for a in afiliados %}<tr><td>{{a['documento']}}</td><td>{{a['nombre']}}</td><td>{{a['nacimiento']}}</td><td>{{a['sexo']}}</td><td>{{a['cobertura']}}%</td></tr>{% endfor %}"""
new_fila = """{% for a in afiliados %}<tr><td>{{a['documento']}}</td><td>{{a['nombre']}}</td><td>{{a['nacimiento']}}</td><td>{{a['sexo']}}</td><td>{{a['cobertura']}}%</td><td>{{'✅ ACTIVO' if a['estado']==1 else '❌ BAJA '+a['fecha_baja']}}</td></tr>{% endfor %}"""
if old_fila in s:
    s = s.replace(old_fila, new_fila)
    print("✅ Parche 4b OK: columna Estado en filas")
else:
    print("ℹ️ Parche 4b: fila ya modificada o distinta, lo revisamos después")

p.write_text(s, encoding="utf-8")
print("🎉 LISTO! Corré: python app.py")
