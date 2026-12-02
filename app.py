import sqlite3, re, unicodedata, requests, os
from datetime import datetime, date, timedelta
from flask import Flask, request, render_template_string, redirect, session, send_file, flash
from fpdf import FPDF
import pandas as pd

app = Flask(__name__)

# ===== PARCHE 11 ESTILO - inyecta CSS en TODAS las paginas =====
@app.after_request
def inyectar_estilo_todas(resp):
    try:
        if "text/html" in resp.content_type:
            data = resp.get_data()
            if b"PARCHE 11 ESTILO" not in data:
                css = b"""<style>/* PARCHE 11 ESTILO */
body{ background:#eef2f5 !important; font-family:'Segoe UI', Arial, sans-serif !important; padding:18px; }
h1,h2{ color:#0f766e !important; font-weight:800 !important; }
h1::before{ content:"\271A "; }
form, div{ max-width:960px; }
form{ background:#fff !important; border-radius:16px !important; box-shadow:0 4px 20px rgba(0,0,0,.08) !important; padding:22px !important; margin:18px auto !important; }
label{ font-weight:700 !important; color:#334155 !important; font-size:13px !important; text-transform:uppercase; }
input, select{ border:1.5px solid #cbd5e1 !important; border-radius:10px !important; padding:10px 12px !important; font-size:15px !important; margin:4px 0 10px 0 !important; }
button, input[type=submit]{ background:#0f766e !important; color:#fff !important; border:none !important; border-radius:10px !important; padding:12px 18px !important; font-weight:800 !important; cursor:pointer; font-size:15px !important; }
table{ width:100% !important; border-collapse:collapse !important; background:#fff; border-radius:12px; overflow:hidden; }
th{ background:#0f766e !important; color:#fff !important; padding:10px !important; text-align:left !important; }
td{ padding:10px !important; border-bottom:1px solid #e2e8f0 !important; }
</style>"""
                if b"</body>" in data:
                    data = data.replace(b"</body>", css + b"</body>")
                else:
                    data = data + css
                resp.set_data(data)
    except Exception as e:
        print("Error inyectando estilo:", e)
    return resp
app.secret_key = "validador-comercio-2026"
DATA_DIR = "/data" if __import__("os").path.exists("/data") else "."
DB = __import__("os").path.join(DATA_DIR, "validador.db")
# Migrar base vieja al disco la primera vez
if DATA_DIR == "/data" and not __import__("os").path.exists(DB) and __import__("os").path.exists("validador.db"):
    __import__("shutil").copy("validador.db", DB)
API_URL = "http://didiosistemas.com.ar:8099/medicamentos"

LABS_NOMBRES = ["microsules", "fabra", "vannier", "denver"]
LABS_BLOQUEADOS = ["grune"]  # CAT: Vannier-Grune NO pasa aunque Vannier si
LABS_CODIGOS = {312}  # Denver = 312, agregamos Fabra/Vannier/Microsules cuando me pases sus codigos

USUARIOS = {"admin": "admin123", "farmacia": "farmacia123"}

def get_db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    c = get_db()
    c.execute("""CREATE TABLE IF NOT EXISTS afiliados
                 (documento TEXT PRIMARY KEY, nombre TEXT, nacimiento TEXT, sexo TEXT, cobertura INTEGER,
                  estado INTEGER DEFAULT 1, fecha_baja TEXT DEFAULT '')""")
    # Migracion: bases viejas sin estado
    cols = [r[1] for r in c.execute("PRAGMA table_info(afiliados)").fetchall()]
    if "estado" not in cols:
        c.execute("ALTER TABLE afiliados ADD COLUMN estado INTEGER DEFAULT 1")
    if "fecha_baja" not in cols:
        c.execute("ALTER TABLE afiliados ADD COLUMN fecha_baja TEXT DEFAULT ''")
    c.execute("""CREATE TABLE IF NOT EXISTS autorizaciones
                 (numero INTEGER PRIMARY KEY AUTOINCREMENT, fecha_venta TEXT, dni TEXT, nombre TEXT,
                  matricula TEXT, fecha_prescripcion TEXT, troquel1 TEXT, prod1 TEXT, cant1 INTEGER, precio1 REAL,
                  troquel2 TEXT, prod2 TEXT, cant2 INTEGER, precio2 REAL,
                  total REAL, comercio REAL, afiliado REAL, cobertura INTEGER, farmacia TEXT DEFAULT '')""")
    # CAT: migracion Render - bases viejas sin farmacia
    cols_aut = [r[1] for r in c.execute("PRAGMA table_info(autorizaciones)").fetchall()]
    if "farmacia" not in cols_aut:
        c.execute("ALTER TABLE autorizaciones ADD COLUMN farmacia TEXT DEFAULT ''")
        print("🐱 CAT: columna farmacia agregada en Render")
    c.commit(); c.close()


def _cat_migrar_farmacia():
    try:
        import sqlite3
        con = sqlite3.connect("validador.db")
        cols = [r[1] for r in con.execute("PRAGMA table_info(autorizaciones)")]
        if "farmacia" not in cols:
            con.execute("ALTER TABLE autorizaciones ADD COLUMN farmacia TEXT DEFAULT ''")
            print("🐱 CAT: columna farmacia agregada")
        con.commit()
        con.close()
    except Exception as e:
        print(f"🐱 CAT MIGRACION FARMACIA FALLO: {e}")

def normalizar(s):
    s = str(s or "").lower()
    s = "".join(x for x in unicodedata.normalize("NFD", s) if unicodedata.category(x) != "Mn")
    return s

def lab_permitido(laboratorio, cod_lab):
    lab = normalizar(laboratorio)
    # CAT EXCEPCION: bloqueo primero, antes de la regla general
    if any(x in lab for x in LABS_BLOQUEADOS):
        return False
    if any(x in lab for x in LABS_NOMBRES):
        return True
    try:
        if int(cod_lab) in LABS_CODIGOS:
            return True
    except: pass
    return False

def buscar_medicamento(troquel_raw):
    # Limpia troquel: saca espacios, deja solo digitos, prueba con y sin 0 adelante
    t = re.sub(r"\D", "", str(troquel_raw or ""))
    if not t: return None
    for intento in [t, t.lstrip("0") or "0"]:
        try:
            r = requests.get(API_URL, params={"troquel": intento}, timeout=8)
            d = r.json()
            if d.get("success"):
                return d
        except Exception as e:
            print("API error", e)
    return None

def parse_fecha_ddmmaaaa(s):
    s = str(s or "").strip()
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except: pass
    s2 = re.sub(r"\D", "", s)
    if len(s2) != 8: return None
    try: return datetime.strptime(s2, "%d%m%Y").date()
    except: return None
    try: return datetime.strptime(s, "%d%m%Y").date()
    except: return None

# ---------- LOGIN ----------
@app.route("/", methods=["GET","POST"])
def login():
    if request.method=="POST":
        u=request.form.get("usuario"); p=request.form.get("clave")
        # ===== CAT FIX LOGIN: primero miro la tabla usuarios =====
        try:
            _c = get_db()
            _row = _c.execute("SELECT * FROM usuarios WHERE usuario=?", (u,)).fetchone()
            _c.close()
            if _row is not None:
                from werkzeug.security import check_password_hash as _cph_login
                if _row["estado"] == 1 and _cph_login(_row["clave"], p or ""):
                    session["user"] = u
                    session["usuario"] = u
                    session["rol"] = _row["rol"]
                    session["nombre"] = _row["nombre"]
                    return redirect("/admin" if _row["rol"] == "admin" else "/autorizaciones")
                else:
                    flash("Usuario o clave incorrecta o usuario dado de baja")
                    return render_template_string(LOGIN_HTML)
        except Exception as _e:
            print(f"🐱 CAT LOGIN FALLO, sigo con USUARIOS viejo: {_e}")
        # ===== FIN CAT FIX LOGIN =====
        if u in USUARIOS and USUARIOS[u]==p:
            session["user"]=u
            session["usuario"]=u
            session["rol"]="admin" if u=="admin" else "farmacia"
            return redirect("/admin" if u=="admin" else "/autorizaciones")
        flash("Usuario o clave incorrecta")
    return render_template_string(LOGIN_HTML)

@app.route("/salir")
def salir():
    session.clear(); return redirect("/")

# ---------- ADMIN: AFILIADOS + EXCEL ----------
@app.route("/admin", methods=["GET","POST"])
def admin():
    if not _cat_es_admin(): return redirect("/")
    c=get_db()
    if request.method=="POST" and "excel" in request.files:
        f=request.files["excel"]
        if f.filename:
            df=pd.read_excel(f)
            df.columns=[str(x).strip().lower() for x in df.columns]
            nuevos=actualizados=reactivados=0
            docs_excel=set()
            hoy_str=date.today().strftime("%d/%m/%Y")
            for _,row in df.iterrows():
                try:
                    doc=re.sub(r"\D","", str(row["documento"]).split(".")[0]) if pd.notna(row["documento"]) else ""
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
            c.commit(); flash(f"Listo: {len(docs_excel)} en Excel | Nuevos: {nuevos} | Actualizados: {actualizados} | Reactivados: {reactivados} | Dados de baja: {bajas}")
    afiliados=c.execute("SELECT * FROM afiliados ORDER BY nombre").fetchall()
    c.close()
    return render_template_string(ADMIN_HTML, afiliados=afiliados)

# ---------- FARMACIA: AUTORIZACIONES ----------
@app.route("/autorizaciones", methods=["GET","POST"])
def autorizaciones():
    if session.get("rol") not in ("farmacia", "admin") and session.get("user") not in ("farmacia", "admin"): return redirect("/")
    resultado=None; error=None; afiliado=None
    if request.method=="POST":
        dni=re.sub(r"\D","", request.form.get("dni",""))
        matricula=request.form.get("matricula","").strip()
        fecha_pres_str=request.form.get("fecha_prescripcion","")
        fecha_pres=parse_fecha_ddmmaaaa(fecha_pres_str)
        hoy=date.today()
        c=get_db()
        af=c.execute("SELECT * FROM afiliados WHERE documento=? AND estado=1", (dni,)).fetchone()
        if not af:
            error="Afiliado no encontrado"
        elif not matricula.isdigit():
            error="Matrícula debe ser numérica"
        elif not fecha_pres:
            error="Fecha de prescripción inválida. Usá DDMMAAAA, ej: 24112026"
        elif fecha_pres > hoy:
            error="Fecha de prescripción posterior a la fecha de venta"
        elif (hoy - fecha_pres).days > 30:
            error="Receta vencida"
        else:
            # Troqueles
            items=[]
            total=0
            for i in (1,2):
                troq=request.form.get(f"troquel{i}","").strip()
                cant_raw=request.form.get(f"cant{i}","")
                if not troq: continue
                try: cant=int(cant_raw)
                except: cant=0
                if cant not in (1,2):
                    error=f"Troquel {i}: cantidad debe ser 1 o 2"; break
                med=buscar_medicamento(troq)
                if not med:
                    error=f"Troquel {i} ({troq}): no encontrado en API"; break
                if not lab_permitido(med.get("laboratorio",""), med.get("cod_laboratorio")):
                    error=f"Troquel {i}: Laboratorio no autorizado ({med.get('laboratorio')}). Solo Microsules, Fabra, Vannier, Denver"; break
                try:
                    precio = float(str(med.get("precio","0")).replace(",","."))
                    if precio >= 1000:
                        precio = round(precio/100, 2)
                except: precio=0
                subtotal=precio*cant
                total+=subtotal
                items.append({"troquel":troq,"prod":med.get("producto"),"pres":med.get("presentacion"),"lab":med.get("laboratorio"),"precio":precio,"cant":cant,"subtotal":subtotal})
            if not error:
                if not items:
                    error="Ingresá al menos Troquel 1"
                else:
                    cobertura=int(af["cobertura"])
                    comercio=round(total*cobertura/100,2)
                    paga_afiliado=round(total-comercio,2)
                    cur=c.execute("""INSERT INTO autorizaciones
                        (fecha_venta,dni,nombre,matricula,fecha_prescripcion,troquel1,prod1,cant1,precio1,troquel2,prod2,cant2,precio2,total,comercio,afiliado,cobertura,farmacia)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (hoy.strftime("%d/%m/%Y"),dni,af["nombre"],matricula,fecha_pres.strftime("%d/%m/%Y"),
                         items[0]["troquel"] if len(items)>0 else "", items[0]["prod"] if len(items)>0 else "", items[0]["cant"] if len(items)>0 else 0, items[0]["precio"] if len(items)>0 else 0,
                         items[1]["troquel"] if len(items)>1 else "", items[1]["prod"] if len(items)>1 else "", items[1]["cant"] if len(items)>1 else 0, items[1]["precio"] if len(items)>1 else 0,
                         total,comercio,paga_afiliado,cobertura,session.get('user','')))
                    c.commit()
                    numero=cur.lastrowid
                    resultado={"numero":numero,"afiliado":dict(af),"matricula":matricula,"fecha_pres":fecha_pres.strftime("%d/%m/%Y"),"fecha_venta":hoy.strftime("%d/%m/%Y"),"items":items,"total":total,"comercio":comercio,"paga":paga_afiliado,"cobertura":cobertura}
        c.close()
        afiliado=dict(af) if 'af' in locals() and af else None
    return render_template_string(AUTORIZACIONES_HTML, error=error, resultado=resultado)

@app.route("/pdf/<int:numero>")
def pdf(numero):
    c=get_db(); a=c.execute("SELECT * FROM autorizaciones WHERE numero=?", (numero,)).fetchone(); c.close()
    if not a: return "No encontrada",404
    pdf=FPDF(); pdf.add_page(); pdf.set_font("Arial","B",16)
    pdf.cell(0,10,"VALIDADOR COMERCIO - AUTORIZACION",ln=True,align="C")
    pdf.set_font("Arial","",11)
    pdf.cell(0,8,f"Autorizacion Nro: {a['numero']:06d}",ln=True)
    pdf.cell(0,8,f"Fecha Venta: {a['fecha_venta']}  |  Fecha Prescripcion: {a['fecha_prescripcion']}",ln=True)
    pdf.cell(0,8,f"Afiliado: {a['nombre']} - DNI: {a['dni']}",ln=True)
    pdf.cell(0,8,f"Matricula Medico: {a['matricula']}  |  Cobertura: {a['cobertura']}%",ln=True)
    pdf.ln(4)
    for i in (1,2):
        if a[f'troquel{i}']:
            pdf.cell(0,8,f"Troquel {i}: {a[f'troquel{i}']} - {a[f'prod{i}']} x {a[f'cant{i}']} - Precio unit: ${a[f'precio{i}']:.2f}",ln=True)
    pdf.ln(4); pdf.set_font("Arial","B",12)
    pdf.cell(0,8,f"Total Precio: ${a['total']:.2f}",ln=True)
    pdf.cell(0,8,f"Comercio ({a['cobertura']}%): ${a['comercio']:.2f}",ln=True)
    pdf.cell(0,8,f"Afiliado: ${a['afiliado']:.2f}",ln=True)
    path=f"autorizacion_{numero:06d}.pdf"; pdf.output(path)
    return send_file(path, as_attachment=True)


@app.route("/api/afiliado/<dni>")
def api_afiliado(dni):
    dni = re.sub(r"\D","", dni)
    c = get_db()
    af = c.execute("SELECT * FROM afiliados WHERE documento=? AND estado=1", (dni,)).fetchone()
    c.close()
    if not af: return {"ok": False, "msg": "Afiliado no encontrado"}
    return {"ok": True, "nombre": af["nombre"], "cobertura": af["cobertura"], "nacimiento": af["nacimiento"]}
@app.route("/api/medicamento/<troquel>")
def api_medicamento(troquel):
    med = buscar_medicamento(troquel)
    if not med: return {"ok": False, "msg": "Troquel no encontrado en API"}
    if not lab_permitido(med.get("laboratorio",""), med.get("cod_laboratorio")):
        return {"ok": False, "msg": f"Laboratorio no autorizado: {med.get('laboratorio')}"}
    return {"ok": True, "producto": med.get("producto"), "presentacion": med.get("presentacion"), "laboratorio": med.get("laboratorio"), "precio": round(float(str(med.get("precio","0")).replace(",","."))/100,2) if float(str(med.get("precio","0")).replace(",",".")) >= 1000 else float(str(med.get("precio","0")).replace(",","."))}
# ---------- HTML ----------

LOGIN_HTML="""
<h2>Validador Comercio</h2>
{% with m=get_flashed_messages() %}{% for x in m %}<p style='color:red'>{{x}}</p>{% endfor %}{% endwith %}
<form method='post'>Usuario: <input name='usuario' value='farmacia'><br>Clave: <input type='password' name='clave' value='farmacia123'><br><button>Entrar</button></form>
"""
ADMIN_HTML="""
<h2>Admin - Afiliados</h2><a href='/salir'>Salir</a>
{% with m=get_flashed_messages() %}{% for x in m %}<p style='color:green'>{{x}}</p>{% endfor %}{% endwith %}
<form method='post' enctype='multipart/form-data'>Cargar Excel: <input type='file' name='excel' accept='.xlsx,.xls'><button>Subir</button></form>
<p>Columnas: nombre, documento, nacimiento, sexo, cobertura</p>
<table border=1><tr><th>Documento</th><th>Nombre</th><th>Nac.</th><th>Sexo</th><th>Cobertura</th><th>Estado</th></tr>
{% for a in afiliados %}<tr><td>{{a['documento']}}</td><td>{{a['nombre']}}</td><td>{{a['nacimiento']}}</td><td>{{a['sexo']}}</td><td>{{a['cobertura']}}%</td><td>{{'✅ ACTIVO' if a['estado']==1 else '❌ BAJA '+a['fecha_baja']}}</td></tr>{% endfor %}</table>
"""
AUTORIZACIONES_HTML="""
<h2>Autorizaciones - Farmacia</h2><a href='/salir'>Salir</a>
{% if error %}<p style='color:red;font-weight:bold'>{{error}}</p>{% endif %}
<form method='post'>
DNI Afiliado: <input id='dni' name='dni' placeholder='22536408' required>
<span id='afiliado_info' style='font-weight:bold'></span><br>
Matricula: <input name='matricula' placeholder='12345' required><br>
Fecha Prescripcion: <input type='date' name='fecha_prescripcion' required> <small>elegis del calendario</small><br>
<hr>Troquel 1: <input id='troquel1' name='troquel1' placeholder='5395841'> Cant: <select name='cant1'><option>1</option><option>2</option></select> <span id='med1'></span><br>
Troquel 2: <input id='troquel2' name='troquel2' placeholder='4309843'> Cant: <select name='cant2'><option>1</option><option>2</option></select> <span id='med2'></span><br>
<button>VALIDAR</button>
</form>
{% if resultado %}
<hr><h3 style='color:green'>AUTORIZADO Nro {{'%06d'|format(resultado.numero)}}</h3>
<p>{{resultado.afiliado.nombre}} - DNI {{resultado.afiliado.documento}} - Cobertura {{resultado.cobertura}}%</p>
{% for it in resultado['items'] %}<p>{{it.troquel}} - {{it.prod}} ({{it.lab}}) x {{it.cant}} = ${{'%.2f'|format(it.subtotal)}}</p>{% endfor %}
<p><b>Total Precio: ${{'%.2f'|format(resultado.total)}}</b><br>Comercio: ${{'%.2f'|format(resultado.comercio)}}<br>Afiliado: ${{'%.2f'|format(resultado.paga)}}</p>
<a href='/pdf/{{resultado.numero}}'>Descargar PDF</a>
{% endif %}
<script>
async function buscarAfiliado(){
  let dni=document.getElementById('dni').value;
  if(dni.length<7) return;
  let r=await fetch('/api/afiliado/'+dni); let d=await r.json();
  let el=document.getElementById('afiliado_info');
  el.innerHTML = d.ok ? '✅ '+d.nombre+' - Cobertura '+d.cobertura+'%' : '❌ Afiliado no encontrado';
  el.style.color = d.ok ? 'green' : 'red';
}
async function buscarMed(id, span){
  let t=document.getElementById(id).value;
  if(t.length<5) return;
  let r=await fetch('/api/medicamento/'+t); let d=await r.json();
  document.getElementById(span).innerHTML = d.ok ? '✅ '+d.producto+' - '+d.laboratorio+' - $'+d.precio : '❌ '+d.msg;
}
document.getElementById('dni').addEventListener('blur', buscarAfiliado);
document.getElementById('troquel1').addEventListener('blur', ()=>buscarMed('troquel1','med1'));
document.getElementById('troquel2').addEventListener('blur', ()=>buscarMed('troquel2','med2'));
</script>
"""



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


# ===== PARCHE 12 LIQUIDACION - V2 CORRECTO =====
import sqlite3 as _sqlite_liq
def _db_liq():
    con = _sqlite_liq.connect("validador.db")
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
    # ARREGLADO: chequea ROL tambien, no solo el nombre de usuario
    # Asi farmatotal (rol=farmacia) tambien pasa
    return _s.get("user") in ("farmacia", "admin") or _s.get("rol") in ("farmacia", "admin")


@app.route("/liquidacion")
def liquidacion():
    if not _check_farmacia():
        return redirect("/")
    asegurar_columnas_liquidacion()
    asegurar_columna_anulada()
    con = _db_liq()
    usuario_actual = session.get("user","")
    if usuario_actual == "admin":
        rows = con.execute("SELECT * FROM autorizaciones WHERE (liquidada=0 OR liquidada IS NULL) AND (anulada=0 OR anulada IS NULL) ORDER BY numero").fetchall()
    else:
        rows = con.execute("SELECT * FROM autorizaciones WHERE (liquidada=0 OR liquidada IS NULL) AND (anulada=0 OR anulada IS NULL) AND farmacia=? ORDER BY numero", (usuario_actual,)).fetchall()
    con.close()
    def _tot(r, idx):
        try: return float(r[idx] or 0)
        except: return 0
    total = sum([_tot(r, 14) for r in rows])
    total_com = sum([_tot(r, 15) for r in rows])
    html = f"<h1>LIQUIDACION - Pendientes</h1><p><b>{len(rows)} recetas pendientes</b> | Total: ${total:.2f} | A cobrar Comercio: ${total_com:.2f}</p><p style='color:red'><b>Destilda las que se PERDIERON o tienen DEFECTO DE AUDITORIA (ej: sin troquel fisico). Esas NO se liquidan y quedan pendientes.</b></p>"
    html += '<form method="POST" action="/liquidacion/pdf" id="formLiq">'
    html += "<table border=1 cellpadding=8><tr><th><input type='checkbox' id='todos' checked onclick='document.querySelectorAll(\".chk\").forEach(c=>c.checked=this.checked)'> TODO</th><th>Nro</th><th>Fecha</th><th>DNI</th><th>Nombre</th><th>Troquel 1</th><th>Troquel 2</th><th>Total</th><th>Comercio</th></tr>"
    for r in rows:
        html += f"<tr><td><input type='checkbox' class='chk' name='sel' value='{r[0]}' checked></td><td>{r[0]}</td><td>{r[1]}</td><td>{r[2]}</td><td>{r[3]}</td><td>{r[6] if len(r)>6 else ''}</td><td>{r[10] if len(r)>10 else ''}</td><td>${_tot(r,14):.2f}</td><td>${_tot(r,15):.2f}</td></tr>"
    html += "</table><br>"
    if rows:
        html += '<button formaction="/liquidacion/excel" formmethod="POST" style="padding:12px;background:#0f766e;color:#fff;border:none;border-radius:8px;cursor:pointer">BAJAR EXCEL (solo tildadas)</button> &nbsp; '
        html += '<button onclick="return confirm(\'Seguro? Solo se liquidan las TILDADAS. Las destildadas quedan pendientes.\')" style="padding:12px;background:#dc2626;color:#fff;border:none;border-radius:8px;cursor:pointer">BAJAR PDF Y LIQUIDAR (solo tildadas)</button> &nbsp; '
    html += '</form><br><a href="/autorizaciones">Volver a Farmacia</a> | <a href="/liquidacion/historial">Ver Liquidadas</a>'
    return html

@app.route("/liquidacion/excel", methods=["GET","POST"])
def liquidacion_excel():
    if not _check_farmacia():
        return redirect("/")
    asegurar_columnas_liquidacion()
    import csv, io
    con = _db_liq()
    from flask import request as _rq
    sels = _rq.form.getlist("sel") if _rq.method=="POST" else []
    rows = con.execute("SELECT * FROM autorizaciones WHERE (liquidada=0 OR liquidada IS NULL) AND (anulada=0 OR anulada IS NULL) ORDER BY numero").fetchall()
    con.close()
    if sels:
        rows = [r for r in rows if str(r[0]) in sels]
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["ID","Fecha","DNI","Nombre","Matricula","Fecha_Prescripcion","Troquel1","Prod1","Cant1","Precio1","Troquel2","Prod2","Cant2","Precio2","Total","Comercio","Afiliado","Cobertura"])
    for r in rows:
        w.writerow(list(r[:18]))
    from flask import Response
    return Response(out.getvalue(), mimetype="text/csv", headers={"Content-Disposition":"attachment;filename=liquidacion_pendiente.csv"})

@app.route("/liquidacion/pdf", methods=["GET","POST"])
def liquidacion_pdf():
    if not _check_farmacia():
        return redirect("/")
    asegurar_columnas_liquidacion()
    from datetime import date
    import datetime
    con = _db_liq()
    from flask import request as _rq2
    sels2 = _rq2.form.getlist("sel") if _rq2.method=="POST" else []
    rows = con.execute("SELECT * FROM autorizaciones WHERE (liquidada=0 OR liquidada IS NULL) AND (anulada=0 OR anulada IS NULL) ORDER BY numero").fetchall()
    if sels2:
        rows = [r for r in rows if str(r[0]) in sels2]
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
        con.execute("UPDATE autorizaciones SET liquidada=1, nro_liquidacion=?, fecha_liquidacion=? WHERE numero=?", (nro, fecha_liq, r[0]))
    con.commit()
    con.close()
    html = f"<h1>LIQUIDACION Nro {nro} - Fecha {fecha_liq}</h1><p>Total recetas: {len(rows)} | Total: ${total:.2f} | Comercio: ${total_com:.2f}</p>"
    html += "<table border=1 cellpadding=8><tr><th>Nro</th><th>Fecha</th><th>DNI</th><th>Nombre</th><th>Troquel1</th><th>Troquel2</th><th>Total</th><th>Comercio</th></tr>"
    for r in rows:
        html += f"<tr><td>{r[0]}</td><td>{r[1]}</td><td>{r[2]}</td><td>{r[3]}</td><td>{r[6] if len(r)>6 else ''}</td><td>{r[10] if len(r)>10 else ''}</td><td>${_tot(r,14):.2f}</td><td>${_tot(r,15):.2f}</td></tr>"
    html += "</table><br><p><b>LIQUIDADO - No se puede volver a liquidar.</b></p><button onclick='window.print()'>IMPRIMIR / GUARDAR COMO PDF</button> <a href='/liquidacion'>Volver</a>"
    return html

@app.route("/liquidacion/historial")
def liquidacion_historial():
    if not _check_farmacia():
        return redirect("/")
    asegurar_columnas_liquidacion()
    con = _db_liq()
    usuario_actual = session.get("user","")
    if usuario_actual == "admin":
        rows = con.execute("SELECT * FROM autorizaciones WHERE liquidada=1 ORDER BY nro_liquidacion DESC, numero DESC").fetchall()
    else:
        rows = con.execute("SELECT * FROM autorizaciones WHERE liquidada=1 AND farmacia=? ORDER BY nro_liquidacion DESC, numero DESC", (usuario_actual,)).fetchall()
    con.close()
    html = f"<h1>Historial Liquidaciones - {len(rows)} ya liquidadas (NO se pueden volver a liquidar)</h1><table border=1 cellpadding=8><tr><th>Nro</th><th>Nro Liq.</th><th>Fecha Liq.</th><th>DNI</th><th>Nombre</th><th>Total</th><th>Comercio</th></tr>"
    for r in rows:
        try:
            nro_liq = r[19] if len(r)>19 else ""
            fec_liq = r[20] if len(r)>20 else ""
            tot = float(r[14] or 0); com = float(r[15] or 0)
        except:
            nro_liq=""; fec_liq=""; tot=0; com=0
        html += f"<tr><td>{r[0]}</td><td>{nro_liq}</td><td>{fec_liq}</td><td>{r[2]}</td><td>{r[3]}</td><td>${tot:.2f}</td><td>${com:.2f}</td></tr>"
    html += "</table><br><a href='/liquidacion'>Volver a Pendientes</a>"
    return html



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

# ===== PARCHE 14 NAVBAR - V2 Validador Comercio =====
@app.after_request
def inyectar_navbar(resp):
    try:
        if "text/html" in resp.content_type:
            data = resp.get_data()
            if b"NAVBAR-V2" not in data:
                nav = """<style>
.navbar-andes{ background:#0f766e; padding:12px 18px; border-radius:12px; display:flex; gap:14px; align-items:center; flex-wrap:wrap; margin-bottom:18px; box-shadow:0 4px 12px rgba(0,0,0,.12); }
.navbar-andes a{ color:#fff !important; text-decoration:none !important; font-weight:700; font-size:14px; padding:8px 12px; border-radius:8px; }
.navbar-andes a:hover{ background:#0d5c55; }
.navbar-andes .logo{ font-weight:900; font-size:16px; margin-right:8px; color:#fff; }
.navbar-andes .salir{ margin-left:auto; background:#fff !important; color:#0f766e !important; }
</style><div class="navbar-andes"><!-- NAVBAR-V2 -->
<span class="logo" style="display:inline-flex;align-items:center;gap:8px;background:#fff;padding:3px 10px 3px 4px;border-radius:20px;"><img src="/logo.png" style="height:30px;width:30px;object-fit:contain;border-radius:50%;"> <span style="color:#0f766e;font-weight:800;">Coqsa - Comercio</span></span> <span style="color:#fff;font-weight:700;">Validador</span>
<a href="/autorizaciones">Farmacia / Autorizaciones</a>
<a href="/autorizacion/buscar">Consultar Autorizacion</a><a href="/liquidacion">Liquidaciones</a>
<a href="/liquidacion/historial">Historial Liquidadas</a>
<!-- Salir duplicado sacado -->
</div>""".encode("utf-8")
                if b"<body" in data:
                    data = re.sub(br"<body[^>]*>", lambda m: m.group(0) + nav, data, count=1)
                else:
                    data = nav + data
                resp.set_data(data)
    except Exception as e:
        print("Error navbar:", e)
    return resp


# ===== PARCHES MOVIDOS ANTES DE app.run() =====



# ===== CAT FIX SESION =====
def _cat_es_admin():
    # Reviso todas las formas posibles en que tu login puede guardar el rol
    for k in ("rol", "role", "tipo", "user_role", "perfil", "tipo_usuario"):
        v = str(session.get(k) or "").strip().lower()
        if v in ("admin", "administrador", "administrator", "admins"):
            return True
    # Si el usuario logueado es "admin", tambien es admin
    if str(session.get("usuario") or session.get("user") or session.get("username") or "").strip().lower() == "admin":
        return True
    if session.get("admin") is True or session.get("es_admin") is True:
        return True
    return False
# ===== FIN CAT FIX SESION =====






# ===== CAT LOGO COQSA =====
@app.route("/logo.png")
def _cat_logo():
    from flask import send_from_directory
    return send_from_directory("static", "logo.png")

@app.after_request
def _cat_logo_inject_APAGADO(resp):
    try:
        # SOLO si esta logueado, NUNCA en el login
        if not session.get("user"):
            return resp
        if resp.content_type and "text/html" in resp.content_type:
            html = resp.get_data(as_text=True)
            if '/logo.png' in html:
                return resp
            # Lo pongo ABAJO de la barra verde, con margen, y chiquito
            logo_html = '<!-- LOGO FLOTANTE APAGADO --><div style="display:none;margin:70px 0 0 15px;"><div style="display:inline-flex;align-items:center;gap:8px;background:#fff;padding:4px 10px;border-radius:12px;box-shadow:0 2px 8px rgba(0,0,0,.12);"><img src="/logo.png" style="height:28px;width:auto;"><span style="font-weight:800;color:#0f766e;font-family:system-ui;font-size:14px;">Coqsa - Comercio</span></div></div>'
            if "<body" in html:
                html = re.sub(r"(<body[^>]*>)", r"\1" + logo_html, html, count=1)
            else:
                html = logo_html + html
            resp.set_data(html)
    except Exception as e:
        print(f"🐱 CAT LOGO FALLO: {e}")
    return resp
# ===== FIN CAT LOGO COQSA =====

# ===== CAT USUARIO RINCON =====
@app.after_request
def _cat_rincon_usuario(resp):
    try:
        if session.get("user") and resp.content_type and "text/html" in resp.content_type:
            u = session.get("user") or session.get("usuario") or ""
            r = session.get("rol") or ("admin" if u == "admin" else "farmacia")
            n = session.get("nombre") or u
            badge = f'<div style="position:fixed;top:8px;right:10px;z-index:9999;background:#0f766e;color:#fff;padding:6px 12px;border-radius:20px;font-size:13px;font-family:system-ui;box-shadow:0 2px 8px rgba(0,0,0,.2);">👤 {n} <span style="opacity:.8">({r})</span> &nbsp;<a href="/salir" style="color:#fff;font-weight:700;text-decoration:none;">Salir ✕</a></div>'
            html = resp.get_data(as_text=True)
            if "</body>" in html:
                html = html.replace("</body>", badge + "</body>", 1)
            else:
                html = html + badge
            resp.set_data(html)
    except Exception as e:
        print(f"🐱 CAT RINCON FALLO: {e}")
    return resp
# ===== FIN CAT USUARIO RINCON =====

# ===== CAT USUARIOS FINAL =====
print("🐱 CAT USUARIOS FINAL CARGADO")
try:
    from werkzeug.security import generate_password_hash as _gph_cat, check_password_hash as _cph_cat
    def _catfinal_asegurar():
        c = get_db()
        c.execute("""CREATE TABLE IF NOT EXISTS usuarios
                     (usuario TEXT PRIMARY KEY, clave TEXT, rol TEXT DEFAULT 'farmacia',
                      nombre TEXT DEFAULT '', estado INTEGER DEFAULT 1, fecha_baja TEXT DEFAULT '')""")
        c.commit()
        n = c.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
        if n == 0:
            c.execute("INSERT INTO usuarios VALUES (?,?,?,?,?,?)", ("admin", _gph_cat("admin123"), "admin", "Administrador", 1, ""))
            c.execute("INSERT INTO usuarios VALUES (?,?,?,?,?,?)", ("farmacia", _gph_cat("farmacia123"), "farmacia", "Farmacia", 1, ""))
            c.commit(); print("🐱 CAT FINAL: cree admin/admin123 y farmacia/farmacia123")
        c.close()
    _CATFINAL_HTML = """
    <h2>ABM Usuarios - Comercio</h2>
    <a href='/admin'>Afiliados</a> | <a href='/usuarios'>Usuarios</a> | <a href='/salir'>Salir</a>
    {% with m=get_flashed_messages() %}{% for x in m %}<p style='color:green;font-weight:bold'>{{x}}</p>{% endfor %}{% endwith %}
    <form method='post'><h3>Crear usuario nuevo</h3>
    Usuario: <input name='usuario' required><br>
    Nombre: <input name='nombre' required><br>
    Clave: <input type='password' name='clave' required><br>
    Rol: <select name='rol'><option value='farmacia'>Farmacia</option><option value='admin'>Admin</option></select><br>
    <button>Crear usuario</button></form>
    <table border=1><tr><th>Usuario</th><th>Nombre</th><th>Rol</th><th>Estado</th><th>Acciones</th></tr>
    {% for u in usuarios %}<tr><td>{{u['usuario']}}</td><td>{{u['nombre']}}</td><td>{{u['rol']}}</td>
    <td>{{'ACTIVO' if u['estado']==1 else 'BAJA'}}</td><td>
    {% if u['usuario'] != 'admin' %}
      {% if u['estado']==1 %}<form method='post' action='/usuarios/baja/{{u['usuario']}}' style='display:inline'><button>Dar de baja</button></form>
      {% else %}<form method='post' action='/usuarios/reactivar/{{u['usuario']}}' style='display:inline'><button>Reactivar</button></form>{% endif %}
      <form method='post' action='/usuarios/clave/{{u['usuario']}}' style='display:inline'>Nueva clave: <input type='password' name='nueva_clave' required><button>Cambiar clave</button></form>
    {% else %}<i>Admin principal</i>{% endif %}</td></tr>{% endfor %}</table>
    """
    @app.route("/usuarios", methods=["GET","POST"])
    def _catfinal_usuarios():
        print(f'🐱 CAT DEBUG SESION en /usuarios: {dict(session)} -> es_admin={_cat_es_admin()}')  # CAT DEBUG SESION
        if not _cat_es_admin(): return redirect("/")
        _catfinal_asegurar()
        if request.method == "POST":
            u = (request.form.get("usuario") or "").strip().lower()
            nombre = (request.form.get("nombre") or "").strip()
            clave = request.form.get("clave") or ""
            rol = request.form.get("rol") or "farmacia"
            c = get_db()
            if c.execute("SELECT usuario FROM usuarios WHERE usuario=?", (u,)).fetchone():
                flash(f"Ya existe {u}")
            else:
                c.execute("INSERT INTO usuarios VALUES (?,?,?,?,?,?)", (u, _gph_cat(clave), rol, nombre, 1, ""))
                c.commit(); flash(f"Usuario {u} creado ✅")
            c.close()
            return redirect("/usuarios")
        c = get_db(); lista = c.execute("SELECT * FROM usuarios ORDER BY rol DESC, usuario").fetchall(); c.close()
        return render_template_string(_CATFINAL_HTML, usuarios=lista)
    @app.route("/usuarios/baja/<usuario>", methods=["POST"])
    def _catfinal_baja(usuario):
        if not _cat_es_admin() or usuario == "admin": return redirect("/usuarios")
        c = get_db(); c.execute("UPDATE usuarios SET estado=2, fecha_baja=? WHERE usuario=?", (date.today().strftime("%d/%m/%Y"), usuario)); c.commit(); c.close()
        flash(f"{usuario} dado de baja"); return redirect("/usuarios")
    @app.route("/usuarios/reactivar/<usuario>", methods=["POST"])
    def _catfinal_reactivar(usuario):
        if not _cat_es_admin(): return redirect("/usuarios")
        c = get_db(); c.execute("UPDATE usuarios SET estado=1, fecha_baja='' WHERE usuario=?", (usuario,)); c.commit(); c.close()
        flash(f"{usuario} reactivado ✅"); return redirect("/usuarios")
    @app.route("/usuarios/clave/<usuario>", methods=["POST"])
    def _catfinal_clave(usuario):
        if not _cat_es_admin(): return redirect("/usuarios")
        nueva = request.form.get("nueva_clave") or ""
        if nueva:
            c = get_db(); c.execute("UPDATE usuarios SET clave=? WHERE usuario=?", (_gph_cat(nueva), usuario)); c.commit(); c.close()
            flash(f"Clave de {usuario} actualizada ✅")
        return redirect("/usuarios")
    @app.after_request
    def _catfinal_boton(resp):
        try:
            if request.path == "/admin" and resp.content_type and "text/html" in resp.content_type:
                html = resp.get_data(as_text=True)
                if "/usuarios" not in html and "Admin - Afiliados" in html:
                    html = html.replace("Admin - Afiliados</h2>", "Admin - Afiliados</h2><p><a href='/admin' style='background:#0f766e;color:white;padding:8px 16px;border-radius:8px;text-decoration:none;font-weight:bold'>Afiliados</a> <a href='/usuarios' style='background:#7c3aed;color:white;padding:8px 16px;border-radius:8px;text-decoration:none;font-weight:bold'>👥 Usuarios</a></p>", 1)
                    resp.set_data(html)
        except Exception as e:
            print(f"🐱 CAT FINAL BOTON FALLO: {e}")
        return resp
    print("🐱 CAT FINAL: RUTA /usuarios REGISTRADA ✅")
except Exception as e:
    print(f"🐱 CAT FINAL FALLO: {e}")
    import traceback; traceback.print_exc()
# ===== FIN CAT USUARIOS FINAL =====



# CAT: app.run movido al final





# ===== CAT MEJORAR BARRA VERDE =====
@app.after_request
def _cat_mejorar_barra_APAGADO(resp):
    try:
        if resp.content_type and "text/html" in resp.content_type:
            html = resp.get_data(as_text=True)
            if "Validador Comercio" in html and "logo-barra" not in html:
                logo_barra = '<span class="logo-barra" style="display:inline-flex;align-items:center;gap:8px;background:#fff;padding:3px 10px 3px 4px;border-radius:20px;margin-right:12px;vertical-align:middle;"><img src="/logo.png" style="height:30px;width:30px;object-fit:contain;border-radius:50%;"> <span style="color:#0f766e;font-weight:800;font-size:14px;">Coqsa - Comercio</span></span><span style="font-weight:700;">Validador Comercio</span>'
                html = html.replace("Validador Comercio", logo_barra, 1)
                # Saco el Salir suelto abajo del titulo
                html = re.sub(r'<a[^>]*href="/salir"[^>]*>\s*Salir\s*</a>', '', html, count=1, flags=re.IGNORECASE) if html.count('/salir') > 2 else html
                # Si hay un Salir suelto en una linea sola (no dentro de la barra), lo saco
                html = re.sub(r'\n\s*Salir\s*\n', '\n', html, count=1)
                resp.set_data(html)
    except Exception as e:
        print(f"🐱 CAT BARRA FALLO: {e}")
    return resp
# ===== FIN CAT MEJORAR BARRA VERDE =====


# ===== CAT ESCOBITA - limpia campo y deja cursor ahi =====
@app.after_request
def _cat_escobita(resp):
    try:
        if "text/html" in resp.content_type:
            data = resp.get_data()
            if b"_cat_escobita_js" not in data:
                js = b"""<script id="_cat_escobita_js">
document.addEventListener("DOMContentLoaded", function(){
  document.querySelectorAll('input[type="text"], input[type="number"], input[type="tel"], input[type="date"], input:not([type])').forEach(function(inp){
    if(inp.dataset.escobita) return;
    inp.dataset.escobita = "1";
    var b = document.createElement("button");
    b.type = "button";
    b.textContent = "\uD83E\uDDF9";
    b.title = "Limpiar campo";
    b.style.cssText = "border:none;background:transparent;cursor:pointer;font-size:18px;margin-left:4px;padding:2px 4px;vertical-align:middle;";
    b.onclick = function(e){
      e.preventDefault(); e.stopPropagation();
      inp.value = "";
      inp.focus();
      inp.dispatchEvent(new Event("input", {bubbles:true}));
      inp.dispatchEvent(new Event("change", {bubbles:true}));
    };
    inp.after(b);
  });
});
</script>"""
                if b"</body>" in data:
                    data = data.replace(b"</body>", js + b"</body>")
                else:
                    data = data + js
                resp.set_data(data)
    except Exception as e:
        print("escobita error", e)
    return resp


# ===== CAT RUN AL FINAL - para que se registre TODO antes =====
if __name__=="__main__":
    init_db()
    app.run(debug=True, port=5000)
