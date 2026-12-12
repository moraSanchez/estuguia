"""Genera los SVG del ícono de EstuGuía a partir de la geometría del isotipo."""
import math, sys
from pathlib import Path

AZUL, MARINO, BLANCO = "#2961E2", "#121E38", "#FFFFFF"
destino = Path(sys.argv[1])

def pt(x, y):
    return f"{x:.1f},{y:.1f}"

def rosa(cx, cy, largo_v, largo_h, largo_s, ancho, largo_diag, corte):
    """Rosa de los vientos bicolor (puntas principales) y diagonales azules."""
    d = ancho
    lados = {"NE": (cx + d, cy - d), "SE": (cx + d, cy + d),
             "SO": (cx - d, cy + d), "NO": (cx - d, cy - d)}
    puntas = {"N": (cx, cy - largo_v), "E": (cx + largo_h, cy),
              "S": (cx, cy + largo_s), "O": (cx - largo_h, cy)}
    partes = []
    # Diagonales (detrás), azules y más cortas.
    k = largo_diag / math.sqrt(2)
    a = ancho * 0.62
    for sx, sy in ((1, -1), (1, 1), (-1, 1), (-1, -1)):
        tip = (cx + sx * k, cy + sy * k)
        p1 = (cx + sx * a, cy)
        p2 = (cx, cy + sy * a)
        partes.append(f'<polygon points="{pt(*tip)} {pt(*p1)} {pt(cx, cy)} {pt(*p2)}" fill="{AZUL}"/>')
    # Principales: cada punta, mitad azul y mitad marino (efecto molinete).
    pares = [("N", "NO", "NE"), ("E", "NE", "SE"), ("S", "SE", "SO"), ("O", "SO", "NO")]
    for punta, izq, der in pares:
        t = puntas[punta]
        partes.append(f'<polygon points="{pt(*t)} {pt(cx, cy)} {pt(*lados[izq])}" fill="{AZUL}"/>')
        partes.append(f'<polygon points="{pt(*t)} {pt(cx, cy)} {pt(*lados[der])}" fill="{MARINO}"/>')
    g = (f'<g stroke="{BLANCO}" stroke-width="{corte}" stroke-linejoin="round" '
         f'paint-order="stroke">' + "".join(partes) + "</g>")
    # Centro blanco: estrella de 8 puntas.
    r1, r2 = ancho * 0.95, ancho * 0.38
    pts = []
    for i in range(16):
        ang = -math.pi / 2 + i * math.pi / 8
        r = r1 if i % 2 == 0 else r2
        pts.append(pt(cx + r * math.cos(ang), cy + r * math.sin(ang)))
    g += f'<polygon points="{" ".join(pts)}" fill="{BLANCO}"/>'
    return g

def isotipo():
    cx, cy = 256, 214
    aro = (f'<circle cx="{cx}" cy="{cy}" r="128" fill="none" stroke="{AZUL}" '
           f'stroke-width="22"/>')
    estrella = rosa(cx, cy, 156, 170, 130, 30, 104, 9)
    libro = (
        # Tapa (marino) y canto azul de las hojas.
        f'<path d="M84,428 L120,344 L392,344 L428,428 Z" fill="{MARINO}" '
        f'stroke="{BLANCO}" stroke-width="10" stroke-linejoin="round" paint-order="stroke"/>'
        f'<path d="M98,412 C162,394 222,400 256,420 C290,400 350,394 414,412 '
        f'L420,424 L92,424 Z" fill="{AZUL}"/>'
        # Hojas (blancas con borde marino).
        f'<g fill="{BLANCO}" stroke="{MARINO}" stroke-width="10" stroke-linejoin="round">'
        f'<path d="M256,414 C222,390 168,388 110,398 L144,320 C198,310 236,322 256,346 Z"/>'
        f'<path d="M256,414 C290,390 344,388 402,398 L368,320 C314,310 276,322 256,346 Z"/>'
        f'</g>'
        f'<ellipse cx="256" cy="427" rx="30" ry="10" fill="{MARINO}"/>'
    )
    return aro + estrella + libro

def svg(contenido, fondo, rx, escala=1.0, titulo="EstuGuía"):
    t = 256 * (1 - escala)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" '
        f'role="img" aria-label="{titulo}"><title>{titulo}</title>'
        f'<rect width="512" height="512" rx="{rx}" fill="{fondo}"/>'
        f'<g transform="translate({t:.1f} {t + 6 * escala:.1f}) scale({escala})">{contenido}</g></svg>'
    )

# Ícono principal: cuadrado redondeado, isotipo un poco reducido para respirar.
(destino / "icono.svg").write_text(svg(isotipo(), BLANCO, 112, 0.9), encoding="utf-8")
# Maskable (Android): fondo a sangre, isotipo dentro de la zona segura (80 %).
(destino / "icono-maskable.svg").write_text(svg(isotipo(), BLANCO, 0, 0.72), encoding="utf-8")
# Isotipo sin fondo y con el recuadro ajustado al dibujo (encabezado del
# sitio, junto al texto «EstuGuía»).
(destino / "isotipo.svg").write_text(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="66 50 380 390" '
    'role="img" aria-label="EstuGuía"><title>EstuGuía</title>'
    f'{isotipo()}</svg>',
    encoding="utf-8",
)
# iOS (apple-touch-icon): a sangre y sin transparencia; iOS redondea solo.
(destino / "icono-apple.svg").write_text(svg(isotipo(), BLANCO, 0, 0.84), encoding="utf-8")
# Favicon: solo la rosa de los vientos, más gruesa, para 16–32 px.
fav = rosa(256, 256, 214, 214, 214, 54, 150, 0)
(destino / "favicon.svg").write_text(svg(fav, BLANCO, 104, 1.0), encoding="utf-8")
print("ok")
