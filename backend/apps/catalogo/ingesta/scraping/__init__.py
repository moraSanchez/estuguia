"""Scraping modular de ofertas académicas.

Piezas:

- ``cliente.ClienteEtico``: único punto de acceso a la red. Respeta
  robots.txt, se identifica como bot de ESTUGUIA y limita la frecuencia
  (RNF12, Sección 5.3).
- ``extractores``: obtienen carreras de una página o un sitio. Cada uno
  implementa ``Extractor``.
- ``catalogos``: adaptadores de catálogos oficiales centralizados. Cada
  uno implementa ``CatalogoOficial`` y se registra en ``CATALOGOS``.
- ``guardado``: convierte lo detectado en carreras ``borrador`` con su
  fuente y auditoría. Nunca publica.
"""
