import pathlib
p = pathlib.Path("app.py")
texto = p.read_text(encoding="utf-8")

# 1. Reemplaza la funcion vieja de fecha por la nueva que acepta date picker + DDMMAAAA
texto = texto.replace(
    'def parse_fecha_ddmmaaaa(s):\n    s = re.sub(r"\\D", "", str(s or ""))\n    if len(s) != 8: return None\n    try: return datetime.strptime(s, "%d%m%Y").date()\n    except: return None',
    'def parse_fecha_ddmmaaaa(s):\n    s = str(s or "").strip()\n    try:\n        return datetime.strptime(s, "%Y-%m-%d").date()\n    except: pass\n    s2 = re.sub(r"\\D", "", s)\n    if len(s2) != 8: return None\n    try: return datetime.strptime(s2, "%d%m%Y").date()\n    except: return None'
)

# 2. Agrega rutas API en vivo antes de # ---------- HTML ----------
api_code = '''
@app.route("/api/afiliado/<dni>")
def api_afiliado(dni):
    dni = re.sub(r"\\D","", dni)
    c = get_db()
    af = c.execute("SELECT * FROM afiliados WHERE documento=?", (dni,)).fetchone()
    c.close()
    if not af: return {"ok": False, "msg": "Afiliado no encontrado"}
    return {"ok": True, "nombre": af["nombre"], "cobertura": af["cobertura"], "nacimiento": af["nacimiento"]}

@app.route("/api/medicamento/<troquel>")
def api_medicamento(troquel):
    med = buscar_medicamento(troquel)
    if not med: return {"ok": False, "msg": "Troquel no encontrado en API"}
    if not lab_permitido(med.get("laboratorio",""), med.get("cod_laboratorio")):
        return {"ok": False, "msg": f"Laboratorio no autorizado: {med.get('laboratorio')}"}
    return {"ok": True, "producto": med.get("producto"), "presentacion": med.get("presentacion"), "laboratorio": med.get("laboratorio"), "precio": med.get("precio")}

# ---------- HTML ----------
'''
if "/api/afiliado" not in texto:
    texto = texto.replace("# ---------- HTML ----------", api_code, 1)

# 3. Arreglo carga Excel: documento robusto
texto = texto.replace(
    'doc=str(int(row["documento"])) if pd.notna(row["documento"]) else ""',
    'doc=re.sub(r"\\D","", str(row["documento"]).split(".")[0]) if pd.notna(row["documento"]) else ""'
)

# 4. Reemplaza el AUTORIZACIONES_HTML viejo por el nuevo con date picker + JS en vivo
inicio = texto.find('AUTORIZACIONES_HTML="""')
fin = texto.find('"""\n\nif __name__', inicio)
if inicio != -1 and fin != -1:
    nuevo_html = '''AUTORIZACIONES_HTML="""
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
"""'''
    texto = texto[:inicio] + nuevo_html + texto[fin+4:]

p.write_text(texto, encoding="utf-8")
print("Parche 01 aplicado OK")
