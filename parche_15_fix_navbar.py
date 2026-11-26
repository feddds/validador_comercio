import pathlib, re
p = pathlib.Path("app.py")
t = p.read_text(encoding="utf-8")

# Borrar la navbar vieja completa (desde PARCHE 14 hasta el return resp)
patron = re.compile(r"# ===== PARCHE 14 NAVBAR =====.*?return resp", re.DOTALL)
nueva = '''# ===== PARCHE 14 NAVBAR - V2 Validador Comercio =====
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
<span class="logo">Validador Comercio</span>
<a href="/autorizaciones">Farmacia / Autorizaciones</a>
<a href="/liquidacion">Liquidaciones</a>
<a href="/liquidacion/historial">Historial Liquidadas</a>
<a href="/salir" class="salir">Salir</a>
</div>""".encode("utf-8')
                if b"<body" in data:
                    data = re.sub(br"<body[^>]*>", lambda m: m.group(0) + nav, data, count=1)
                else:
                    data = nav + data
                resp.set_data(data)
    except Exception as e:
        print("Error navbar:", e)
    return resp'''
if patron.search(t):
    t = patron.sub(nueva, t, count=1)
    print("Navbar vieja reemplazada OK")
else:
    print("No encontre navbar vieja, reviso manual")
    # fallback: sacar textos feos
    t = t.replace("ANDES SALUD - Comercio", "Validador Comercio")
    t = t.replace("\\u271A", "").replace("U0001F48A", "").replace("U0001F4CA", "").replace("U0001F4DC", "")

p.write_text(t, encoding="utf-8")
print("Parche 15 aplicado OK")
