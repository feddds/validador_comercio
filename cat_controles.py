# cat_controles.py - MODULO CONTROLES - No toca app.py
# Uso: python cat_controles.py  (levanta tu app + Controles)
# Si rompe algo: avisame y te doy cat_fix_controles.py
import datetime, sqlite3
from flask import request, redirect, session, flash, render_template_string
import app as app_mod
app = app_mod.app
get_db = app_mod.get_db

# ---------- 1. TABLAS ----------
def _cat_controles_init():
    c = get_db()
    c.execute("""CREATE TABLE IF NOT EXISTS controles
        (id INTEGER PRIMARY KEY AUTOINCREMENT, tipo TEXT, droga TEXT DEFAULT '',
         valor REAL DEFAULT 0, dias_bloqueo INTEGER DEFAULT 0,
         activo INTEGER DEFAULT 1, creado_por TEXT DEFAULT '', fecha TEXT DEFAULT '')""")
    c.execute("""CREATE TABLE IF NOT EXISTS controles_rechazos
        (id INTEGER PRIMARY KEY AUTOINCREMENT, fecha TEXT, dni TEXT, nombre TEXT,
         motivo TEXT, detalle TEXT, farmacia TEXT DEFAULT '')""")
    c.commit(); c.close()
    print("CAT CONTROLES: tablas listas")

_cat_controles_init()

def _cat_es_admin():
    try: return app_mod._cat_es_admin()
    except: return session.get("rol") == "admin" or session.get("user") == "admin"

def _cat_fecha(d):
    try: return datetime.datetime.strptime(str(d).strip(), "%d/%m/%Y").date()
    except: return None

def _cat_historial(dni, dias=30):
    c = get_db()
    rows = c.execute("SELECT * FROM autorizaciones WHERE dni=? AND (anulada=0 OR anulada IS NULL)", (dni,)).fetchall()
    c.close()
    hoy = datetime.date.today()
    out = []
    for r in rows:
        f = _cat_fecha(r["fecha_venta"])
        if f and (hoy - f).days <= dias:
            out.append(r)
    return out

def _cat_get(r, key, default=""):
    try:
        if hasattr(r, "keys") and key in r.keys(): return r[key]
        return r[key]
    except: return default

# ---------- 2. MOTOR DE CONTROLES ----------

_comp_cache = {}
def _cat_comp_id(troquel):
    if not troquel: return None
    troquel = str(troquel).strip()
    if troquel in _comp_cache: return _comp_cache[troquel]
    cid = None
    desc = ""
    try:
        med = app_mod.buscar_medicamento(troquel)
        if med:
            if med.get("composicion_id") is not None:
                cid = int(med.get("composicion_id"))
            desc = str(med.get("composicion_descripcion") or "").lower()
    except Exception as e:
        print("ERR comp", troquel, e)
    _comp_cache[troquel] = (cid, desc)
    return (cid, desc)

def _cat_comp_id_only(troquel):
    r = _cat_comp_id(troquel)
    return r[0] if r else None

def _cat_controles_validar(dni, items, farmacia=""):
    c = get_db()
    controles = c.execute("SELECT * FROM controles WHERE activo=1").fetchall()
    c.close()
    if not controles: return True, ""
    hist = _cat_historial(dni, 200)
    hoy = datetime.date.today()

    hist_mes = [r for r in hist if _cat_fecha(_cat_get(r, "fecha_venta", "")) and _cat_fecha(_cat_get(r, "fecha_venta", "")).month == hoy.month and _cat_fecha(_cat_get(r, "fecha_venta", "")).year == hoy.year]
    troqueles_mes = sum([int(_cat_get(r, "cant1", 0) or 0) + int(_cat_get(r, "cant2", 0) or 0) for r in hist_mes])
    valor_mes = sum([float(_cat_get(r, "total", 0) or 0) for r in hist_mes])
    hist7 = [r for r in hist if _cat_fecha(_cat_get(r, "fecha_venta", "")) and (hoy - _cat_fecha(_cat_get(r, "fecha_venta", ""))).days <= 7]
    medicos7 = set([str(_cat_get(r, "matricula", "")) for r in hist7])
    farmacias_hoy = set([str(_cat_get(r, "farmacia", "")) for r in hist if _cat_fecha(_cat_get(r, "fecha_venta", "")) == hoy])

    for ct in controles:
        tipo = ct["tipo"]; droga = (ct["droga"] or "").strip().lower()
        valor = float(ct["valor"] or 0); dias = int(ct["dias_bloqueo"] or 0)

        if tipo == "TOPE_TROQUELES_MES":
            nuevos = sum([i["cant"] for i in items])
            if troqueles_mes + nuevos > valor:
                return False, f"⛔ TOPE TROQUELES MENSUAL: ya consumio {troqueles_mes}, tope {int(valor)}. Quedan {max(0,int(valor-troqueles_mes))}."
        if tipo == "TOPE_VALOR_MES":
            nuevo_total = sum([i["subtotal"] for i in items])
            if valor_mes + nuevo_total > valor:
                return False, f"⛔ TOPE VALOR MENSUAL: ya consumio ${valor_mes:.2f}, tope ${valor:.2f}."
        if tipo == "TOPE_VALOR_MEDICAMENTO":
            for i in items:
                if i["precio"] > valor:
                    return False, f"⛔ TOPE VALOR MEDICAMENTO: {i['prod']} cuesta ${i['precio']:.2f}, tope ${valor:.2f}. Pasa a auditoria."
        if tipo == "BLOQUEO_DROGA_DIAS":
            # droga puede ser: vacio = cualquier droga / "3296" = composicion_id / "ambrisentan" = descripcion
            filtro_comp = int(droga) if droga.isdigit() else None
            filtro_desc = droga if (droga and not droga.isdigit()) else ""
            for i in items:
                troq_new = str(i.get("troquel") or "").strip()
                comp_new, desc_new = _cat_comp_id(troq_new) if troq_new else (None, "")
                if comp_new is None and not filtro_desc:
                    continue
                # si hay filtro especifico, tiene que coincidir
                if filtro_comp is not None and comp_new != filtro_comp: continue
                if filtro_desc and filtro_desc not in (desc_new or "") and filtro_desc not in str(i.get("prod") or "").lower(): continue
                for r in hist:
                    # buscar troqueles historicos: troquel1/troquel2 o prod1/prod2
                    troqs_hist = []
                    for k in ["troquel1","troquel2","troquel","cod_troquel1","cod_troquel2"]:
                        v = _cat_get(r, k, "")
                        if v: troqs_hist.append(str(v).strip())
                    for th in troqs_hist:
                        comp_hist, desc_hist = _cat_comp_id(th)
                        if comp_hist is None: continue
                        if comp_hist != comp_new: continue
                        f_old = _cat_fecha(_cat_get(r, "fecha_venta", ""))
                        if f_old and (hoy - f_old).days < dias:
                            faltan = dias - (hoy - f_old).days
                            nombre_droga = desc_new or f"comp {comp_new}"
                            return False, f"⛔ BLOQUEO DROGA {dias} DIAS: ya compro {nombre_droga} (comp {comp_new}) hace {(hoy-f_old).days} dias. Faltan {faltan} dias."
        if tipo == "TOPE_MEDICOS_SEMANA":
            matricula_nueva = request.form.get("matricula","").strip()
            if matricula_nueva and matricula_nueva not in medicos7 and len(medicos7) >= int(valor or 2):
                return False, f"⛔ TOPE MEDICOS: ya uso {len(medicos7)} medicos distintos en 7 dias."
        if tipo == "FARMACIA_HOPPING":
            if farmacia and farmacias_hoy and farmacia not in farmacias_hoy:
                return False, f"⛔ FARMACIA HOPPING: hoy ya autorizo en otra farmacia."

    return True, ""

def _cat_guardar_rechazo(dni, nombre, motivo, farmacia=""):
    try:
        c = get_db()
        c.execute("INSERT INTO controles_rechazos (fecha,dni,nombre,motivo,detalle,farmacia) VALUES (?,?,?,?,?,?)",
                  (datetime.date.today().strftime("%d/%m/%Y"), dni, nombre, motivo, motivo, farmacia))
        c.commit(); c.close()
    except Exception as e: print("CAT CONTROLES rechazo:", e)

# ---------- 3. ENVOLVER /autorizaciones ----------
_orig_autorizaciones = app.view_functions.get("autorizaciones")
def _cat_autorizaciones_con_controles():
    if request.method == "POST" and _orig_autorizaciones:
        try:
            dni = request.form.get("dni","").strip()
            items = []
            for n in (1, 2):
                troq = (request.form.get(f"troquel{n}") or "").strip()
                cant = int(request.form.get(f"cant{n}") or 1)
                if troq:
                    med = None
                    try: med = app_mod.buscar_medicamento(troq)
                    except: med = None
                    prod = (med.get("producto") if med else troq) or troq
                    precio = 0
                    try: precio = float(app_mod._parse_precio_arg(med.get("precio","0"))) if med else 0
                    except: precio = 0
                    items.append({"troquel": troq, "prod": prod, "cant": cant, "precio": precio, "subtotal": precio*cant})
            if dni and items:
                ok, motivo = _cat_controles_validar(dni, items, session.get("user",""))
                if not ok:
                    nombre = ""
                    try:
                        cc = get_db(); af = cc.execute("SELECT * FROM afiliados WHERE documento=?", (dni,)).fetchone(); cc.close()
                        if af: nombre = af["nombre"]
                    except: pass
                    _cat_guardar_rechazo(dni, nombre, motivo, session.get("user",""))
                    return f"<h2 style='color:#dc2626'>{motivo}</h2><p>DNI: {dni} - {nombre}</p><p>Esta autorizacion NO se guardo. Quedo registrada en Controles > Rechazos.</p><a href='/autorizaciones'>Volver a Farmacia</a> | <a href='/controles'>Ver Controles</a>"
        except Exception as e:
            print("CAT CONTROLES ERROR validando, dejo pasar:", e)
    return _orig_autorizaciones()

if _orig_autorizaciones:
    app.view_functions["autorizaciones"] = _cat_autorizaciones_con_controles
    print("CAT CONTROLES: /autorizaciones envuelto")

# ---------- 4. PANTALLA CONTROLES (solo admin) ----------
CONTROLES_HTML = """
<h2>Controles - Auditoria</h2>
<a href='/admin'>Afiliados</a> | <a href='/usuarios'>Usuarios</a> | <a href='/controles'>Controles</a> | <a href='/salir'>Salir</a>
<p>El auditor carga la regla aca. El validador la aplica SOLO antes de autorizar, revisando el historial del afiliado.</p>
{% with m=get_flashed_messages() %}{% for x in m %}<p style='color:green;font-weight:bold'>{{x}}</p>{% endfor %}{% endwith %}
<form method='post' action='/controles/nuevo' style='background:#f0fdf4;padding:15px;border-radius:12px;max-width:650px'>
<h3>Nuevo control</h3>
Tipo: <select name='tipo' required>
<option value='TOPE_TROQUELES_MES'>Tope troqueles mensuales</option>
<option value='TOPE_VALOR_MES'>Tope valor $ mensual por afiliado</option>
<option value='TOPE_VALOR_MEDICAMENTO'>Tope valor $ por medicamento</option>
<option value='BLOQUEO_DROGA_DIAS'>Bloqueo droga por X dias</option>
<option value='TOPE_MEDICOS_SEMANA'>Tope medicos distintos en 7 dias</option>
<option value='FARMACIA_HOPPING'>Bloqueo farmacia hopping (24hs)</option>
</select><br><br>
Droga / Producto (solo Bloqueo Droga, ej: amoxicilina): <input name='droga' placeholder='amoxicilina'><br><br>
Valor / Tope (ej: 4 troqueles, o 50000 pesos, o 2 medicos): <input name='valor' type='number' step='0.01' required><br><br>
Dias de bloqueo (solo Bloqueo Droga, ej: 8): <input name='dias_bloqueo' type='number' value='0'><br><br>
<button style='padding:10px 18px;background:#0f766e;color:#fff;border:none;border-radius:8px;cursor:pointer'>Guardar control</button>
</form>
<h3>Controles activos</h3>
<table border=1 cellpadding=8><tr><th>Tipo</th><th>Droga</th><th>Valor</th><th>Dias</th><th>Activo</th><th>Accion</th></tr>
{% for c in controles %}<tr><td>{{c['tipo']}}</td><td>{{c['droga']}}</td><td>{{c['valor']}}</td><td>{{c['dias_bloqueo']}}</td><td>{{'SI' if c['activo']==1 else 'NO'}}</td>
<td><form method='post' action='/controles/toggle/{{c['id']}}' style='display:inline'><button>{{'Desactivar' if c['activo']==1 else 'Activar'}}</button></form>
<form method='post' action='/controles/eliminar/{{c['id']}}' style='display:inline' onsubmit="return confirm('Borrar control?')"><button>Borrar</button></form></td></tr>{% endfor %}</table>
<h3>Ultimos rechazos por controles</h3>
<table border=1 cellpadding=8><tr><th>Fecha</th><th>DNI</th><th>Nombre</th><th>Motivo</th><th>Farmacia</th></tr>
{% for r in rechazos %}<tr><td>{{r['fecha']}}</td><td>{{r['dni']}}</td><td>{{r['nombre']}}</td><td>{{r['motivo']}}</td><td>{{r['farmacia']}}</td></tr>{% endfor %}</table>
"""

@app.route("/controles")
def _cat_controles():
    if not _cat_es_admin(): return redirect("/")
    c = get_db()
    controles = c.execute("SELECT * FROM controles ORDER BY id DESC").fetchall()
    rechazos = c.execute("SELECT * FROM controles_rechazos ORDER BY id DESC LIMIT 50").fetchall()
    c.close()
    return render_template_string(CONTROLES_HTML, controles=controles, rechazos=rechazos)

@app.route("/controles/nuevo", methods=["POST"])
def _cat_controles_nuevo():
    if not _cat_es_admin(): return redirect("/")
    c = get_db()
    c.execute("INSERT INTO controles (tipo,droga,valor,dias_bloqueo,activo,creado_por,fecha) VALUES (?,?,?,?,1,?,?)",
              (request.form.get("tipo"), (request.form.get("droga") or "").strip().lower(),
               float(request.form.get("valor") or 0), int(request.form.get("dias_bloqueo") or 0),
               session.get("user",""), datetime.date.today().strftime("%d/%m/%Y")))
    c.commit(); c.close()
    flash("Control guardado - Ya esta aplicando en el validador")
    return redirect("/controles")

@app.route("/controles/toggle/<int:id>", methods=["POST"])
def _cat_controles_toggle(id):
    if not _cat_es_admin(): return redirect("/")
    c = get_db(); c.execute("UPDATE controles SET activo = 1 - activo WHERE id=?", (id,)); c.commit(); c.close()
    return redirect("/controles")

@app.route("/controles/eliminar/<int:id>", methods=["POST"])
def _cat_controles_eliminar(id):
    if not _cat_es_admin(): return redirect("/")
    c = get_db(); c.execute("DELETE FROM controles WHERE id=?", (id,)); c.commit(); c.close()
    flash("Control borrado"); return redirect("/controles")

# ---------- 5. BOTON EN NAVBAR ----------
@app.after_request
def _cat_controles_navbar(resp):
    try:
        if _cat_es_admin() and resp.content_type and "text/html" in resp.content_type:
            html = resp.get_data(as_text=True)
            if "/controles" not in html:
                html = html.replace("Historial Liquidadas</a>", "Historial Liquidadas</a> <a href='/controles'>Controles</a>", 1)
                resp.set_data(html)
    except Exception as e: print("CAT CONTROLES navbar:", e)
    return resp

print("CAT CONTROLES CARGADO - /controles listo")

# --- CAT PERMANENTE ---
import re as _re
_BOTON = '<a href="/controles" style="display:inline-block;background:#ea580c;color:#fff !important;font-weight:700;padding:9px 18px;border-radius:10px;text-decoration:none;margin-left:8px;font-size:15px">🛡️ Controles</a>'
_orig_wsgi_cat = app.wsgi_app
def _cat_wsgi_perm(environ, start_response):
    if environ.get("PATH_INFO") != "/admin":
        return _orig_wsgi_cat(environ, start_response)
    g = {}
    def _cap(s, h, e=None):
        g["s"]=s; g["h"]=[(k,v) for k,v in h if k.lower()!="content-length"]; g["e"]=e
        return lambda d: None
    body = b"".join(_orig_wsgi_cat(environ, _cap))
    html = body.decode("utf-8", errors="ignore")
    if "/controles" not in html:
        m = _re.search(r'<a[^>]*>.*?Usuarios.*?</a>', html, flags=_re.DOTALL)
        if m: html = html[:m.end()] + " " + _BOTON + html[m.end():]
    nb = html.encode("utf-8")
    start_response(g["s"], list(g["h"])+[("Content-Length", str(len(nb)))], g["e"])
    return [nb]
app.wsgi_app = _cat_wsgi_perm
print("CAT PERMANENTE ✅")
# --- fin CAT PERMANENTE ---


# ---------- CAT CONFIRMACION - Presupuesto antes de validar ----------
# Flujo: 1er POST = presupuesto (sin INSERT, sin guardar rechazo)
#        2do POST con confirmar=1 = pasa a controles + app.py que hace INSERT
import re as _re_conf
_orig_conf_autorizaciones = app.view_functions.get("autorizaciones")
def _cat_conf_autorizaciones():
    if request.method != "POST":
        return _orig_conf_autorizaciones()
    # Ya confirmo, dejar pasar a controles + app.py
    if request.form.get("confirmar") == "1":
        return _orig_conf_autorizaciones()
    # 1er POST: calcular presupuesto
    def _fmt_conf(v):
        try: return f"{float(v or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        except: return "0,00"
    dni = _re_conf.sub(r"\\D", "", request.form.get("dni", ""))
    matricula = (request.form.get("matricula", "") or "").strip()
    fecha_pres_str = request.form.get("fecha_prescripcion", "")
    try: fecha_pres = app_mod.parse_fecha_ddmmaaaa(fecha_pres_str)
    except Exception:
        try: fecha_pres = datetime.datetime.strptime(str(fecha_pres_str).strip(), "%Y-%m-%d").date()
        except Exception: fecha_pres = None
    hoy = datetime.date.today()
    error = None
    cc = get_db()
    try: af = cc.execute("SELECT * FROM afiliados WHERE documento=? AND estado=1", (dni,)).fetchone()
    finally: cc.close()
    if not af:
        error = "Afiliado no encontrado"
    elif not matricula.isdigit():
        error = "Matricula debe ser numerica"
    elif not fecha_pres:
        error = "Fecha de prescripcion invalida. Usa DDMMAAAA, ej: 24112026"
    elif fecha_pres > hoy:
        error = "Fecha de prescripcion posterior a la fecha de venta"
    elif (hoy - fecha_pres).days > 30:
        error = "Receta vencida"
    else:
        items = []
        total = 0
        for i in (1, 2):
            troq = (request.form.get(f"troquel{i}", "") or "").strip()
            if not troq: continue
            try: cant = int(request.form.get(f"cant{i}", "1") or 1)
            except: cant = 0
            if cant not in (1, 2):
                error = f"Troquel {i}: cantidad debe ser 1 o 2"; break
            med = None
            try: med = app_mod.buscar_medicamento(troq)
            except: med = None
            if not med:
                error = f"Troquel {i} ({troq}): no encontrado en API"; break
            try:
                if not app_mod.lab_permitido(med.get("laboratorio", ""), med.get("cod_laboratorio")):
                    error = f"Troquel {i}: Laboratorio no autorizado ({med.get('laboratorio')})"; break
            except: pass
            try: precio = float(app_mod._parse_precio_arg(med.get("precio", "0")))
            except: precio = 0
            subtotal = precio * cant
            total += subtotal
            items.append({"troquel": troq, "prod": med.get("producto"), "cant": cant, "precio": precio, "subtotal": subtotal})
        if not error:
            if not items:
                error = "Ingresa al menos Troquel 1"
            else:
                # Controles ANTES de prometer monto, sin guardar rechazo
                try:
                    ok, motivo = _cat_controles_validar(dni, items, session.get("user", ""))
                    if not ok:
                        return f"<h2 style='color:#dc2626'>{motivo}</h2><p>DNI: {dni} - {af['nombre']}</p><p>Esta autorizacion NO se guardo.</p><a href='/autorizaciones'>Volver a Farmacia</a>"
                except Exception as e:
                    print("CAT CONFIRMACION error controles preview:", e)
                cobertura = int(af["cobertura"])
                comercio = round(total * cobertura / 100, 2)
                paga = round(total - comercio, 2)
                filas = ""
                for it in items:
                    filas += f"<tr><td>{it['troquel']} - {it['prod']}</td><td>{it['cant']}</td><td>${_fmt_conf(it['precio'])}</td><td>${_fmt_conf(it['subtotal'])}</td></tr>"
                hiddens = ""
                for k in ["dni", "matricula", "fecha_prescripcion", "troquel1", "cant1", "troquel2", "cant2"]:
                    v = str(request.form.get(k, "")).replace('"', "&quot;")
                    hiddens += f"<input type='hidden' name='{k}' value=\"{v}\">"
                hiddens += "<input type='hidden' name='confirmar' value='1'>"
                return f"""
                <div style='max-width:650px;margin:20px auto;font-family:sans-serif'>
                <h2 style='text-align:center'>Confirmar autorizacion</h2>
                <p><b>Afiliado:</b> {af['nombre']} - DNI: {dni}</p>
                <p><b>Matricula:</b> {matricula} - <b>Cobertura:</b> {cobertura}%</p>
                <table border=1 cellpadding=10 style='width:100%;border-collapse:collapse'><tr><th>Medicamento</th><th>Cant</th><th>Precio</th><th>Subtotal</th></tr>{filas}</table>
                <p>Total: <b>${_fmt_conf(total)}</b><br>Obra Social cubre: <b>${_fmt_conf(comercio)}</b></p>
                <div style='background:#fef9c3;padding:20px;border-radius:12px;text-align:center;border:2px solid #eab308'>
                <h2 style='margin:0'>Lo suyo serian $ {_fmt_conf(paga)}</h2><p style='margin:8px 0 0'>¿Desea continuar?</p></div><br>
                <form method='post' action='/autorizaciones' style='display:inline'>{hiddens}
                <button style='padding:14px 28px;background:#16a34a;color:#fff;border:none;border-radius:10px;font-weight:700;font-size:18px;cursor:pointer'>SI, AUTORIZAR</button></form>
                <a href='/autorizaciones' style='display:inline-block;margin-left:12px;padding:14px 28px;background:#e5e7eb;color:#111;border-radius:10px;text-decoration:none;font-weight:700'>NO, VOLVER</a>
                <p style='color:#666;font-size:13px'>Si dice que NO, no se guarda nada. No queda autorizacion ni anulacion.</p></div>"""
    if error:
        return f"<h2 style='color:red'>{error}</h2><p>DNI: {dni}</p><a href='/autorizaciones'>Volver a Farmacia</a>"
    return _orig_conf_autorizaciones()

if _orig_conf_autorizaciones:
    app.view_functions["autorizaciones"] = _cat_conf_autorizaciones
    print("CAT CONFIRMACION: /autorizaciones envuelto - presupuesto antes de validar")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
