import pathlib
p = pathlib.Path("app.py")
t = p.read_text(encoding="utf-8")
# El bloque malo que vimos en sed 135-175
viejo = """                    if precio >= 1000:
                        precio = round(precio/100, 2)
                    except: precio=0"""
nuevo = """                    if precio >= 1000:
                        precio = round(precio/100, 2)
                except: precio=0"""
if viejo in t:
    t = t.replace(viejo, nuevo)
    print("Indent de except arreglado OK")
else:
    print("No encontre el bloque exacto, busco variante")
    # Variante por si tiene espacios distintos
    import re
    t, n = re.subn(r"(precio = round\(precio/100, 2\)\n)\s+except: precio=0", r"\1                except: precio=0", t)
    print("Variantes arregladas:", n)

# Tambien reviso si hay OTRO except mal indentado igual en buscar_medicamento
# Lo mismo para cualquier otro "                    except:" que deberia ser "                except:"
p.write_text(t, encoding="utf-8")
print("Parche 09 aplicado OK")
