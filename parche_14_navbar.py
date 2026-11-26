import pathlib
p = pathlib.Path("app.py")
t = p.read_text(encoding="utf-8")
if "PARCHE 14 NAVBAR" in t:
    print("Ya esta aplicado")
else:
    codigo = '''
# ===== PARCHE 14 NAVBAR =====
@app.after_request
def inyectar_navbar(resp):
    try:
        if "text/html" in resp.content_type:
            data = resp.get_data()
            if b"PARCHE 14 NAVBAR" not in data:
                nav = b"""<style>/* PARCHE 14 NAVBAR */
.navbar-andes{ background:#0f766e; padding:12px 18px; border-radius:12px; display:flex; gap:14px; align-items:center; flex-wrap:wrap; margin-bottom:18px; box-shadow:0 4px 12px rgba(0,0,0,.12); }
.navbar-andes a{ color:#fff !important; text-decoration:none !important; font-weight:700; font-size:14px; padding:8px 12px; border-radius:8px; }
.navbar-andes a:hover{ background:#0d5c55; }
.navbar-andes .logo{ font-weight:900; font-size:16px; margin-right:8px; }
.navbar-andes .salir{ margin-left:auto; background:#fff !important; color:#0f766e !important; }
</style><div class="navbar-andes"><!-- PARCHE 14 NAVBAR -->
<span class="logo">\\u271A ANDES SALUD - Comercio</span>
<a href="/autorizaciones">\\U0001F48A Farmacia / Autorizaciones</a>
<a href="/liquidacion">\\U0001F4CA Liquidaciones</a>
<a href="/liquidacion/historial">\\U0001F4DC Historial Liquidadas</a>
<a href="/salir" class="salir">Salir</a>
</div>"""
                if b"<body" in data:
                    import re
                    data = re.sub(br"<body[^>]*>", lambda m: m.group(0) + nav, data, count=1)
                else:
                    data = nav + data
                resp.set_data(data)
    except Exception as e:
        print("Error navbar:", e)
    return resp
'''
    # Insertar antes de if __name__
    if 'if __name__' in t:
        t = t.replace('if __name__', codigo + '\nif __name__', 1)
        print("Navbar insertada antes de main")
    else:
        t = t + codigo
        print("Navbar agregada al final")
    p.write_text(t, encoding="utf-8")
    print("Parche 14 aplicado OK")
