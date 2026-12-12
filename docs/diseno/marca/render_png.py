"""Renderiza SVG a PNG con el Edge del sistema (sin fondo fuera del SVG)."""
import base64
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

pares = [a.split("=") for a in sys.argv[1:]]  # svg:tam=salida.png
with sync_playwright() as p:
    nav = p.chromium.launch(channel="msedge")
    for entrada, salida in pares:
        ruta, tam = entrada.rsplit(":", 1)
        tam = int(tam)
        pg = nav.new_page(viewport={"width": tam, "height": tam})
        datos = base64.b64encode(Path(ruta).read_bytes()).decode()
        pg.set_content(f'<html><body style="margin:0;background:transparent">'
                       f'<img src="data:image/svg+xml;base64,{datos}" '
                       f'width="{tam}" height="{tam}" style="display:block"></body></html>')
        pg.wait_for_timeout(100)
        pg.screenshot(path=salida, omit_background=True,
                      clip={"x": 0, "y": 0, "width": tam, "height": tam})
        pg.close()
    nav.close()
