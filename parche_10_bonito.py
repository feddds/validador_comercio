import pathlib
p = pathlib.Path("app.py")
t = p.read_text(encoding="utf-8")
css = """
<style>
/* ===== PARCHE 10 BONITO - ANDES SALUD STYLE ===== */
body{ background:#eef2f5 !important; font-family:'Segoe UI', Arial, sans-serif !important; }
.contenedor, .container, main, form{ background:#fff !important; border-radius:16px !important; box-shadow:0 4px 20px rgba(0,0,0,.08) !important; padding:22px !important; max-width:960px !important; margin:18px auto !important; }
h1,h2{ color:#0f766e !important; font-weight:800 !important; letter-spacing:-.5px !important; }
h1::before{ content:"✚ "; color:#0f766e; }
label{ font-weight:700 !important; color:#334155 !important; font-size:13px !important; text-transform:uppercase; letter-spacing:.4px; }
input, select{ border:1.5px solid #cbd5e1 !important; border-radius:10px !important; padding:10px 12px !important; font-size:15px !important; width:100% !important; box-sizing:border-box; }
input:focus, select:focus{ border-color:#0f766e !important; outline:none; box-shadow:0 0 0 3px rgba(15,118,110,.15); }
button, input[type=submit]{ background:#0f766e !important; color:#fff !important; border:none !important; border-radius:10px !important; padding:12px 18px !important; font-weight:800 !important; cursor:pointer; font-size:15px !important; }
button:hover, input[type=submit]:hover{ background:#0d5c55 !important; }
table{ width:100% !important; border-collapse:collapse !important; margin-top:14px !important; }
th{ background:#0f766e !important; color:#fff !important; padding:10px !important; text-align:left !important; font-size:13px !important; }
td{ padding:10px !important; border-bottom:1px solid #e2e8f0 !important; font-size:14px !important; }
.resultado, .autorizado, .success{ background:#ecfdf5 !important; border:1.5px solid #6ee7b7 !important; border-radius:12px !important; padding:16px !important; margin-top:16px !important; }
.error{ background:#fef2f2 !important; border:1.5px solid #fca5a5 !important; border-radius:12px !important; padding:12px !important; }
a{ color:#0f766e !important; font-weight:700 !important; }
</style>
"""
if "PARCHE 10 BONITO" in t:
    print("Ya esta aplicado, no duplico")
else:
    if "</head>" in t:
        t = t.replace("</head>", css + "</head>", 1)
        print("CSS bonito inyectado en </head>")
    elif "<head>" in t:
        t = t.replace("<head>", "<head>" + css, 1)
        print("CSS bonito inyectado en <head>")
    else:
        # Si no hay head, lo pongo al principio del template
        t = t.replace("<body>", "<body>" + css, 1)
        print("CSS bonito inyectado en <body>")
    p.write_text(t, encoding="utf-8")
    print("Parche 10 aplicado OK - Ctrl+C y python app.py")
