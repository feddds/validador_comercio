import pathlib
p = pathlib.Path("app.py")
t = p.read_text(encoding="utf-8")

if "PARCHE 12 LIQUIDACION" in t:
    print("Ya esta aplicado")
else:
    codigo = '''
# ===== PARCHE 12 LIQUIDACION =====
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

@app.route("/liquidacion")
def liquidacion():
    if "usuario" not in session:
        return redirect("/login")
    # Solo las NO liquidadas
    rows = c.execute("SELECT * FROM autorizaciones WHERE liquidada=0 OR liquidada IS NULL ORDER BY id").fetchall()
    total = sum([r[14] if len(r)>14 else 0 for r in rows])  # total
    total_comercio = sum([r[15] if len(r)>15 else 0 for r in rows])  # comercio
    html = f"""
    <h1>LIQUIDACION - Pendientes</h1>
    <p><b>{len(rows)} recetas pendientes</b> | Total: ${total:.2f} | A cobrar Comercio: ${total_comercio:.2f}</p>
    <p style='color:red'><b>⚠️ OJO: Una vez que liquidás, NO se puede volver a liquidar. Quedan bloqueadas.</b></p>
    <table border=1 cellpadding=8><tr><th>ID</th><th>Fecha</th><th>DNI</th><th>Nombre</th><th>Troquel 1</th><th>Troquel 2</th><th>Total</th><th>Comercio</th></tr>
    """
    for r in rows:
        html += f"<tr><td>{r[0]}</td><td>{r[1]}</td><td>{r[2]}</td><td>{r[3]}</td><td>{r[7]}</td><td>{r[11]}</td><td>${r[14]:.2f}</td><td>${r[15]:.2f}</td></tr>"
    html += "</table><br>"
    if rows:
        html += '<a href="/liquidacion/excel"><button>📊 BAJAR EXCEL</button></a> &nbsp; <a href="/liquidacion/pdf"><button>📄 BAJAR PDF Y LIQUIDAR</button></a> &nbsp; '
    html += '<a href="/farmacia">Volver a Farmacia</a> | <a href="/liquidacion/historial">Ver Liquidadas</a>'
    return html

@app.route("/liquidacion/excel")
def liquidacion_excel():
    if "usuario" not in session:
        return redirect("/login")
    import csv, io
    rows = c.execute("SELECT * FROM autorizaciones WHERE liquidada=0 OR liquidada IS NULL ORDER BY id").fetchall()
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["ID","Fecha","DNI","Nombre","Matricula","Fecha_Prescripcion","Troquel1","Prod1","Cant1","Precio1","Troquel2","Prod2","Cant2","Precio2","Total","Comercio","Afiliado","Cobertura"])
    for r in rows:
        w.writerow(list(r[:18]))
    from flask import Response
    return Response(out.getvalue(), mimetype="text/csv", headers={"Content-Disposition":"attachment;filename=liquidacion_pendiente.csv"})

@app.route("/liquidacion/pdf")
def liquidacion_pdf():
    if "usuario" not in session:
        return redirect("/login")
    from datetime import date
    import datetime
    rows = c.execute("SELECT * FROM autorizaciones WHERE liquidada=0 OR liquidada IS NULL ORDER BY id").fetchall()
    if not rows:
        return "No hay nada para liquidar. <a href='/liquidacion'>Volver</a>"
    # Genera Nro de liquidacion
    nro = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    fecha_liq = datetime.date.today().strftime("%d/%m/%Y")
    total = sum([r[14] for r in rows])
    total_com = sum([r[15] for r in rows])
    # MARCA COMO LIQUIDADA - ACA ESTA EL BLOQUEO, NO SE PUEDE VOLVER A LIQUIDAR
    for r in rows:
        c.execute("UPDATE autorizaciones SET liquidada=1, nro_liquidacion=?, fecha_liquidacion=? WHERE id=?", (nro, fecha_liq, r[0]))
    conn.commit()
    # PDF simple en HTML para imprimir / guardar como PDF
    html = f"<h1>LIQUIDACION Nro {nro} - Fecha {fecha_liq}</h1><p>Total recetas: {len(rows)} | Total: ${total:.2f} | Comercio: ${total_com:.2f}</p>"
    html += "<table border=1 cellpadding=8><tr><th>ID</th><th>Fecha</th><th>DNI</th><th>Nombre</th><th>Troquel1</th><th>Troquel2</th><th>Total</th><th>Comercio</th></tr>"
    for r in rows:
        html += f"<tr><td>{r[0]}</td><td>{r[1]}</td><td>{r[2]}</td><td>{r[3]}</td><td>{r[7]}</td><td>{r[11]}</td><td>${r[14]:.2f}</td><td>${r[15]:.2f}</td></tr>"
    html += "</table><br><p><b>LIQUIDADO - No se puede volver a liquidar.</b></p><button onclick='window.print()'>🖨️ IMPRIMIR / GUARDAR COMO PDF</button> <a href='/liquidacion'>Volver</a>"
    return html

@app.route("/liquidacion/historial")
def liquidacion_historial():
    if "usuario" not in session:
        return redirect("/login")
    rows = c.execute("SELECT * FROM autorizaciones WHERE liquidada=1 ORDER BY nro_liquidacion DESC, id").fetchall()
    html = f"<h1>Historial Liquidaciones - {len(rows)} ya liquidadas (NO se pueden volver a liquidar)</h1><table border=1 cellpadding=8><tr><th>ID</th><th>Nro Liq.</th><th>Fecha Liq.</th><th>DNI</th><th>Nombre</th><th>Total</th><th>Comercio</th></tr>"
    for r in rows:
        # r[18]=liquidada, r[19]=nro, r[20]=fecha_liq (puede variar segun tu tabla)
        try:
            nro_liq = r[19] if len(r)>19 else ""
            fec_liq = r[20] if len(r)>20 else ""
        except:
            nro_liq=""; fec_liq=""
        html += f"<tr><td>{r[0]}</td><td>{nro_liq}</td><td>{fec_liq}</td><td>{r[2]}</td><td>{r[3]}</td><td>${r[14]:.2f}</td><td>${r[15]:.2f}</td></tr>"
    html += "</table><br><a href='/liquidacion'>Volver a Pendientes</a>"
    return html
'''
    # Insertar antes de if __name__
    if 'if __name__' in t:
        t = t.replace('if __name__', codigo + '\nif __name__', 1)
    else:
        t = t + codigo
    p.write_text(t, encoding="utf-8")
    print("Parche 12 aplicado OK")
