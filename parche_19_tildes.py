import pathlib, re
p = pathlib.Path("app.py")
t = p.read_text(encoding="utf-8")

# 1. Reescribir la pantalla de liquidacion con tildes
viejo_inicio = t.find('@app.route("/liquidacion")')
viejo_fin = t.find('@app.route("/liquidacion/excel")')
if viejo_inicio == -1:
    print("No encontre liquidacion")
else:
    nueva = '''
@app.route("/liquidacion")
def liquidacion():
    if not _check_farmacia():
        return redirect("/")
    asegurar_columnas_liquidacion()
    asegurar_columna_anulada()
    con = _db_liq()
    rows = con.execute("SELECT * FROM autorizaciones WHERE (liquidada=0 OR liquidada IS NULL) AND (anulada=0 OR anulada IS NULL) ORDER BY numero").fetchall()
    con.close()
    def _tot(r, idx):
        try: return float(r[idx] or 0)
        except: return 0
    total = sum([_tot(r, 14) for r in rows])
    total_com = sum([_tot(r, 15) for r in rows])
    html = f"<h1>LIQUIDACION - Pendientes</h1><p><b>{len(rows)} recetas pendientes</b> | Total: ${total:.2f} | A cobrar Comercio: ${total_com:.2f}</p><p style='color:red'><b>Destilda las que se PERDIERON o tienen DEFECTO DE AUDITORIA (ej: sin troquel fisico). Esas NO se liquidan y quedan pendientes.</b></p>"
    html += '<form method="POST" action="/liquidacion/pdf" id="formLiq">'
    html += "<table border=1 cellpadding=8><tr><th><input type='checkbox' id='todos' checked onclick='document.querySelectorAll(\\".chk\\").forEach(c=>c.checked=this.checked)'> TODO</th><th>Nro</th><th>Fecha</th><th>DNI</th><th>Nombre</th><th>Troquel 1</th><th>Troquel 2</th><th>Total</th><th>Comercio</th></tr>"
    for r in rows:
        html += f"<tr><td><input type='checkbox' class='chk' name='sel' value='{r[0]}' checked></td><td>{r[0]}</td><td>{r[1]}</td><td>{r[2]}</td><td>{r[3]}</td><td>{r[6] if len(r)>6 else ''}</td><td>{r[10] if len(r)>10 else ''}</td><td>${_tot(r,14):.2f}</td><td>${_tot(r,15):.2f}</td></tr>"
    html += "</table><br>"
    if rows:
        html += '<button formaction="/liquidacion/excel" formmethod="POST" style="padding:12px;background:#0f766e;color:#fff;border:none;border-radius:8px;cursor:pointer">BAJAR EXCEL (solo tildadas)</button> &nbsp; '
        html += '<button onclick="return confirm(\\'Seguro? Solo se liquidan las TILDADAS. Las destildadas quedan pendientes.\\')" style="padding:12px;background:#dc2626;color:#fff;border:none;border-radius:8px;cursor:pointer">BAJAR PDF Y LIQUIDAR (solo tildadas)</button> &nbsp; '
    html += '</form><br><a href="/autorizaciones">Volver a Farmacia</a> | <a href="/liquidacion/historial">Ver Liquidadas</a>'
    return html

'''
    t = t[:viejo_inicio] + nueva + t[viejo_fin:]

# 2. Excel y PDF ahora aceptan POST con tildadas
t = t.replace('@app.route("/liquidacion/excel")', '@app.route("/liquidacion/excel", methods=["GET","POST"])')
t = t.replace('@app.route("/liquidacion/pdf")', '@app.route("/liquidacion/pdf", methods=["GET","POST"])')

# 3. En excel: filtrar por sel si viene POST
t = t.replace(
    '    rows = con.execute("SELECT * FROM autorizaciones WHERE (liquidada=0 OR liquidada IS NULL) AND (anulada=0 OR anulada IS NULL) ORDER BY numero").fetchall()\n    con.close()\n    out = io.StringIO()',
    '    from flask import request as _rq\n    sels = _rq.form.getlist("sel") if _rq.method=="POST" else []\n    rows = con.execute("SELECT * FROM autorizaciones WHERE (liquidada=0 OR liquidada IS NULL) AND (anulada=0 OR anulada IS NULL) ORDER BY numero").fetchall()\n    con.close()\n    if sels:\n        rows = [r for r in rows if str(r[0]) in sels]\n    out = io.StringIO()'
)

# 4. En pdf: filtrar por sel si viene POST
t = t.replace(
    '    rows = con.execute("SELECT * FROM autorizaciones WHERE (liquidada=0 OR liquidada IS NULL) AND (anulada=0 OR anulada IS NULL) ORDER BY numero").fetchall()\n    if not rows:',
    '    from flask import request as _rq2\n    sels2 = _rq2.form.getlist("sel") if _rq2.method=="POST" else []\n    rows = con.execute("SELECT * FROM autorizaciones WHERE (liquidada=0 OR liquidada IS NULL) AND (anulada=0 OR anulada IS NULL) ORDER BY numero").fetchall()\n    if sels2:\n        rows = [r for r in rows if str(r[0]) in sels2]\n    if not rows:'
)

p.write_text(t, encoding="utf-8")
print("Parche 19 aplicado OK")
