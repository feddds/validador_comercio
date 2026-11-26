import pathlib, re
p = pathlib.Path("app.py")
t = p.read_text(encoding="utf-8")

# Detectar nombre de la DB
m = re.search(r'([\w\-\./]+\.db)', t)
db_name = m.group(1) if m else "comercio.db"
print("DB detectada:", db_name)

nuevo = f'''
# ===== PARCHE 12 LIQUIDACION - V2 CORRECTO =====
import sqlite3 as _sqlite_liq
def _db_liq():
    con = _sqlite_liq.connect("{db_name}")
    con.row_factory = _sqlite_liq.Row
    return con

def asegurar_columnas_liquidacion():
    con = _db_liq()
    try:
        cols = [r[1] for r in con.execute("PRAGMA table_info(autorizaciones)")]
        if "liquidada" not in cols:
            con.execute("ALTER TABLE autorizaciones ADD COLUMN liquidada INTEGER DEFAULT 0")
        if "nro_liquidacion" not in cols:
            con.execute("ALTER TABLE autorizaciones ADD COLUMN nro_liquidacion TEXT DEFAULT ''")
        if "fecha_liquidacion" not in cols:
            con.execute("ALTER TABLE autorizaciones ADD COLUMN fecha_liquidacion TEXT DEFAULT ''")
        con.commit()
    except Exception as e:
        print("Error asegurar columnas:", e)
    finally:
        con.close()

def _check_farmacia():
    from flask import session as _s
    return _s.get("user") in ("farmacia", "admin")

@app.route("/liquidacion")
def liquidacion():
    if not _check_farmacia():
        return redirect("/")
    asegurar_columnas_liquidacion()
    con = _db_liq()
    rows = con.execute("SELECT * FROM autorizaciones WHERE liquidada=0 OR liquidada IS NULL ORDER BY id").fetchall()
    con.close()
    # indices segun tu tabla: 14=total, 15=comercio - si falla, usa 0
    def _tot(r, idx):
        try: return float(r[idx] or 0)
        except: return 0
    total = sum([_tot(r, 14) for r in rows])
    total_com = sum([_tot(r, 15) for r in rows])
    html = f"<h1>LIQUIDACION - Pendientes</h1><p><b>{{len(rows)}} recetas pendientes</b> | Total: ${{total:.2f}} | A cobrar Comercio: ${{total_com:.2f}}</p><p style='color:red'><b>Una vez que liquidas, NO se puede volver a liquidar.</b></p>"
    html += "<table border=1 cellpadding=8><tr><th>ID</th><th>Fecha</th><th>DNI</th><th>Nombre</th><th>Troquel 1</th><th>Troquel 2</th><th>Total</th><th>Comercio</th></tr>"
    for r in rows:
        html += f"<tr><td>{{r[0]}}</td><td>{{r[1]}}</td><td>{{r[2]}}</td><td>{{r[3]}}</td><td>{{r[7] if len(r)>7 else ''}}</td><td>{{r[11] if len(r)>11 else ''}}</td><td>${{_tot(r,14):.2f}}</td><td>${{_tot(r,15):.2f}}</td></tr>"
    html += "</table><br>"
    if rows:
        html += '<a href="/liquidacion/excel"><button>BAJAR EXCEL</button></a> &nbsp; <a href="/liquidacion/pdf"><button>BAJAR PDF Y LIQUIDAR</button></a> &nbsp; '
    html += '<a href="/autorizaciones">Volver a Farmacia</a> | <a href="/liquidacion/historial">Ver Liquidadas</a>'
    return html

@app.route("/liquidacion/excel")
def liquidacion_excel():
    if not _check_farmacia():
        return redirect("/")
    asegurar_columnas_liquidacion()
    import csv, io
    con = _db_liq()
    rows = con.execute("SELECT * FROM autorizaciones WHERE liquidada=0 OR liquidada IS NULL ORDER BY id").fetchall()
    con.close()
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["ID","Fecha","DNI","Nombre","Matricula","Fecha_Prescripcion","Troquel1","Prod1","Cant1","Precio1","Troquel2","Prod2","Cant2","Precio2","Total","Comercio","Afiliado","Cobertura"])
    for r in rows:
        w.writerow(list(r[:18]))
    from flask import Response
    return Response(out.getvalue(), mimetype="text/csv", headers={{"Content-Disposition":"attachment;filename=liquidacion_pendiente.csv"}})

@app.route("/liquidacion/pdf")
def liquidacion_pdf():
    if not _check_farmacia():
        return redirect("/")
    asegurar_columnas_liquidacion()
    from datetime import date
    import datetime
    con = _db_liq()
    rows = con.execute("SELECT * FROM autorizaciones WHERE liquidada=0 OR liquidada IS NULL ORDER BY id").fetchall()
    if not rows:
        con.close()
        return "No hay nada para liquidar. <a href='/liquidacion'>Volver</a>"
    nro = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    fecha_liq = datetime.date.today().strftime("%d/%m/%Y")
    def _tot(r, idx):
        try: return float(r[idx] or 0)
        except: return 0
    total = sum([_tot(r, 14) for r in rows])
    total_com = sum([_tot(r, 15) for r in rows])
    for r in rows:
        con.execute("UPDATE autorizaciones SET liquidada=1, nro_liquidacion=?, fecha_liquidacion=? WHERE id=?", (nro, fecha_liq, r[0]))
    con.commit()
    con.close()
    html = f"<h1>LIQUIDACION Nro {{nro}} - Fecha {{fecha_liq}}</h1><p>Total recetas: {{len(rows)}} | Total: ${{total:.2f}} | Comercio: ${{total_com:.2f}}</p>"
    html += "<table border=1 cellpadding=8><tr><th>ID</th><th>Fecha</th><th>DNI</th><th>Nombre</th><th>Troquel1</th><th>Troquel2</th><th>Total</th><th>Comercio</th></tr>"
    for r in rows:
        html += f"<tr><td>{{r[0]}}</td><td>{{r[1]}}</td><td>{{r[2]}}</td><td>{{r[3]}}</td><td>{{r[7] if len(r)>7 else ''}}</td><td>{{r[11] if len(r)>11 else ''}}</td><td>${{_tot(r,14):.2f}}</td><td>${{_tot(r,15):.2f}}</td></tr>"
    html += "</table><br><p><b>LIQUIDADO - No se puede volver a liquidar.</b></p><button onclick='window.print()'>IMPRIMIR / GUARDAR COMO PDF</button> <a href='/liquidacion'>Volver</a>"
    return html

@app.route("/liquidacion/historial")
def liquidacion_historial():
    if not _check_farmacia():
        return redirect("/")
    asegurar_columnas_liquidacion()
    con = _db_liq()
    rows = con.execute("SELECT * FROM autorizaciones WHERE liquidada=1 ORDER BY nro_liquidacion DESC, id").fetchall()
    con.close()
    html = f"<h1>Historial Liquidaciones - {{len(rows)}} ya liquidadas (NO se pueden volver a liquidar)</h1><table border=1 cellpadding=8><tr><th>ID</th><th>Nro Liq.</th><th>Fecha Liq.</th><th>DNI</th><th>Nombre</th><th>Total</th><th>Comercio</th></tr>"
    for r in rows:
        try:
            nro_liq = r[19] if len(r)>19 else ""
            fec_liq = r[20] if len(r)>20 else ""
            tot = float(r[14] or 0); com = float(r[15] or 0)
        except:
            nro_liq=""; fec_liq=""; tot=0; com=0
        html += f"<tr><td>{{r[0]}}</td><td>{{nro_liq}}</td><td>{{fec_liq}}</td><td>{{r[2]}}</td><td>{{r[3]}}</td><td>${{tot:.2f}}</td><td>${{com:.2f}}</td></tr>"
    html += "</table><br><a href='/liquidacion'>Volver a Pendientes</a>"
    return html

'''

# Reemplazar desde PARCHE 12 hasta antes de PARCHE 14
patron = re.compile(r"# ===== PARCHE 12 LIQUIDACION.*?# ===== PARCHE 14", re.DOTALL)
if patron.search(t):
    t = patron.sub(nuevo + "\n# ===== PARCHE 14", t, count=1)
    print("Liquidacion reescrita OK")
else:
    print("No encontre bloque 12-14, lo agrego antes de main")
    t = t.replace("if __name__", nuevo + "\nif __name__", 1)

p.write_text(t, encoding="utf-8")
print("Parche 16 aplicado OK")
