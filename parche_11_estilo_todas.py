import pathlib
p = pathlib.Path("app.py")
t = p.read_text(encoding="utf-8")
if "PARCHE 11 ESTILO" in t:
    print("Ya esta aplicado")
else:
    codigo = '''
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
h1::before{ content:"\\271A "; }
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
'''
    # Lo insertamos despues de app = Flask(...)
    import re
    m = re.search(r"app\s*=\s*Flask\(__name__\).*\n", t)
    if m:
        t = t[:m.end()] + codigo + t[m.end():]
        print("Parche 11 insertado despues de Flask()")
    else:
        print("No encontre app = Flask, busco app = Flask en otra forma")
        print([l for l in t.splitlines() if "Flask(" in l][:5])
    p.write_text(t, encoding="utf-8")
    print("Parche 11 aplicado OK")
