import pathlib, re
p = pathlib.Path("app.py")
t = p.read_text(encoding="utf-8")

if "PARCHE 18 BUSCAR" in t:
    print("Ya esta aplicado")
else:
    codigo = '''
# ===== PARCHE 18 BUSCAR Y ANULAR =====
def asegurar_columna_anulada():
    con = _db_liq()
    try:
        cols = [r[1] for r in con.execute("PRAGMA table_info(autorizaciones)")]
        if "anulada" not in cols:
            con.execute("ALTER TABLE autorizaciones ADD COLUMN anulada INTEGER DEFAULT 0")
        if "fecha_anulacion" not in cols:
            con.execute("ALTER TABLE autorizaciones ADD COLUMN fecha_anulacion TEXT DEFAULT ''")
        if "motivo_anulacion" not in cols:
            con.execute("ALTER TABLE autorizaciones ADD COLUMN motivo_anulacion TEXT DEFAULT ''")
        con.commit()
    except Exception as e:
        print("Error anulada:", e)
    finally:
        con.close()

@app.route("/autorizacion/buscar", methods=["GET","POST"])
def buscar_autorizacion():
    if not _check_farmacia():
        return redirect("/")
    asegurar_columna_anulada()
    from flask import request as _req
    if _req.method == "POST":
        nro = _req.form.get("numero","").strip()
        if nro:
            return redirect(f"/autorizacion/{nro}")
    return """<h1>Consultar Autorizacion</h1>
    <form method="POST" style="background:#f0f0f0;padding:20px;border-radius:12px;max-width:400px">
    <label><b>Nro de Autorizacion:</b></label><br><br>
    <input name="numero" placeholder="Ej: 1" style="padding:10px;font-size:18px;width:100%" required><br><br>
    <button style="padding:12px 20px;background:#0f766e;color:#fff;border:none;border-radius:8px;font-weight:700;cursor:pointer">BUSCAR</button>
    </form><br><a href="/autorizaciones">Volver</a>"""

@app.route("/autorizacion/<numero>")
def ver_autorizacion(numero):
    if not _check_farmacia():
        return redirect("/")
    asegurar_columna_anulada()
    con = _db_liq()
    r = con.execute("SELECT * FROM autorizaciones WHERE numero=?", (numero,)).fetchone()
    con.close()
    if not r:
        return f"<h1>No existe autorizacion Nro {numero}</h1><a href='/autorizacion/buscar'>Buscar otra</a> | <a href='/autorizaciones'>Volver</a>"
    # indices: 0 numero,1 fecha_venta,2 dni,3 nombre,4 matricula,5 fecha_presc,6 troq1,7 prod1,8 cant1,9 precio1,10 troq2,11 prod2,12 cant2,13 precio2,14 total,15 comercio,16 afiliado,17 cobertura,18 liquidada,19 nro_liq,20 fecha_liq,21 anulada,22 fecha_anul,23 motivo
    def _v(i, default=""):
        try: return r[i] if r[i] is not None else default
        except: return default
    anulada = _v(21, 0)
    liquidada = _v(18, 0)
    if anulada:
        estado = f"<b style='color:red'>ANULADA el {_v(22)} - Motivo: {_v(23)}</b>"
    elif liquidada:
        estado = f"<b style='color:orange'>LIQUIDADA - Liq. Nro {_v(19)} del {_v(20)}</b>"
    else:
        estado = "<b style='color:green'>PENDIENTE DE LIQUIDAR</b>"
    html = f"<h1>Autorizacion Nro {r[0]} - {estado}</h1>"
    html += f"<table border=1 cellpadding=10><tr><th>Fecha Venta</th><td>{_v(1)}</td></tr><tr><th>DNI</th><td>{_v(2)}</td></tr><tr><th>Nombre</th><td>{_v(3)}</td></tr><tr><th>Matricula</th><td>{_v(4)}</td></tr><tr><th>Fecha Prescripcion</th><td>{_v(5)}</td></tr><tr><th>Troquel 1</th><td>{_v(6)} - {_v(7)} - Cant {_v(8)} - ${float(_v(9,0) or 0):.2f}</td></tr><tr><th>Troquel 2</th><td>{_v(10)} - {_v(11)} - Cant {_v(12)} - ${float(_v(13,0) or 0):.2f}</td></tr><tr><th>Total</th><td><b>${float(_v(14,0) or 0):.2f}</b></td></tr><tr><th>Comercio</th><td><b>${float(_v(15,0) or 0):.2f}</b></td></tr><tr><th>Afiliado</th><td>${float(_v(16,0) or 0):.2f}</td></tr><tr><th>Cobertura</th><td>{_v(17)}%</td></tr></table><br>"
    if not anulada and not liquidada:
        html += f"""<form method="POST" action="/autorizacion/{r[0]}/anular" onsubmit="return confirm('Seguro que queres ANULAR la autorizacion {r[0]}? Ya NO se va a poder liquidar.')" style="background:#fef2f2;padding:15px;border-radius:12px;max-width:500px">
        <label><b>Motivo de anulacion (opcional):</b></label><br><input name="motivo" placeholder="Ej: error de troquel, duplicada..." style="padding:10px;width:100%"><br><br>
        <button style="padding:12px 20px;background:#dc2626;color:#fff;border:none;border-radius:8px;font-weight:700;cursor:pointer">ANULAR AUTORIZACION</button>
        </form><br>"""
    elif anulada:
        html += "<p>Esta autorizacion ya esta anulada, no aparece en Liquidaciones.</p>"
    elif liquidada:
        html += "<p>Esta autorizacion ya esta liquidada, no se puede anular. Si fue un error, hay que hacer nota de credito.</p>"
    html += "<br><a href='/autorizacion/buscar'>Buscar otra</a> | <a href='/liquidacion'>Ir a Liquidaciones</a> | <a href='/autorizaciones'>Volver</a>"
    return html

@app.route("/autorizacion/<numero>/anular", methods=["POST"])
def anular_autorizacion(numero):
    if not _check_farmacia():
        return redirect("/")
    asegurar_columna_anulada()
    from flask import request as _req
    import datetime
    motivo = _req.form.get("motivo","").strip() or "Anulada por farmacia"
    fecha = datetime.date.today().strftime("%d/%m/%Y")
    con = _db_liq()
    r = con.execute("SELECT * FROM autorizaciones WHERE numero=?", (numero,)).fetchone()
    if not r:
        con.close()
        return f"No existe {numero} <a href='/autorizacion/buscar'>Volver</a>"
    # Si ya esta liquidada, no anular
    try:
        if r[18] == 1:
            con.close()
            return f"<h1>No se puede anular, ya esta LIQUIDADA</h1><a href='/autorizacion/{numero}'>Volver</a>"
    except: pass
    con.execute("UPDATE autorizaciones SET anulada=1, fecha_anulacion=?, motivo_anulacion=? WHERE numero=?", (fecha, motivo, numero))
    con.commit()
    con.close()
    return redirect(f"/autorizacion/{numero}")
'''
    t = t.replace("# ===== PARCHE 14", codigo + "\n# ===== PARCHE 14", 1)
    # Excluir anuladas de liquidacion: en las 3 consultas de pendientes
    t = t.replace('WHERE liquidada=0 OR liquidada IS NULL ORDER BY numero', 'WHERE (liquidada=0 OR liquidada IS NULL) AND (anulada=0 OR anulada IS NULL) ORDER BY numero')
    # Agregar link en navbar
    t = t.replace('<a href="/liquidacion">Liquidaciones</a>', '<a href="/autorizacion/buscar">Consultar Autorizacion</a><a href="/liquidacion">Liquidaciones</a>')
    p.write_text(t, encoding="utf-8")
    print("Parche 18 aplicado OK")
