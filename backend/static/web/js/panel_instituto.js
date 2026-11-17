// Panel institucional: gráficos con Chart.js (RF25).
// Colores validados para daltonismo (azul, naranja, aqua). Cada gráfico
// tiene su tabla con los mismos datos en la página.
(function () {
  const nodo = document.getElementById("datos-graficos");
  if (!nodo || !window.Chart) return;
  const datos = JSON.parse(nodo.textContent);

  const COLORES = {
    vistas: "#2a78d6",
    favoritos: "#eb6834",
    solicitudes: "#1baf7a",
    promedio: "#9ca3af",
  };
  const TINTA = "#64748b";
  const GRILLA = "#eef2f7";

  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  Chart.defaults.font.size = 12;
  Chart.defaults.color = TINTA;

  const leyenda = {
    position: "top",
    align: "start",
    labels: { usePointStyle: true, pointStyle: "line", boxWidth: 18, padding: 14 },
  };
  const tooltip = {
    backgroundColor: "#0f172a",
    titleColor: "#f8fafc",
    bodyColor: "#e2e8f0",
    padding: 10,
    cornerRadius: 10,
    boxPadding: 4,
  };
  const ejeValores = {
    beginAtZero: true,
    ticks: { precision: 0 },
    grid: { color: GRILLA },
    border: { display: false },
  };
  const ejeCategorias = { grid: { display: false }, border: { color: GRILLA } };

  // Evolución en el tiempo: tres series, una sola escala.
  const evolucion = document.getElementById("grafico-evolucion");
  if (evolucion) {
    const serie = datos.serie;
    const linea = (etiqueta, clave) => ({
      label: etiqueta,
      data: serie[clave],
      borderColor: COLORES[clave],
      backgroundColor: COLORES[clave],
      borderWidth: 2,
      pointRadius: 0,
      pointHoverRadius: 5,
      pointHitRadius: 12,
      tension: 0.25,
    });
    new Chart(evolucion, {
      type: "line",
      data: {
        labels: serie.etiquetas,
        datasets: [
          linea("Vistas", "vistas"),
          linea("Favoritos", "favoritos"),
          linea("Solicitudes", "solicitudes"),
        ],
      },
      options: {
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: { legend: leyenda, tooltip },
        scales: {
          x: { ...ejeCategorias, ticks: { maxTicksLimit: 10, autoSkip: true } },
          y: ejeValores,
        },
      },
    });
  }

  // Ranking de carreras contra el promedio anonimizado de la zona.
  const carreras = document.getElementById("grafico-carreras");
  if (carreras && datos.carreras.etiquetas.length) {
    const c = datos.carreras;
    const hayPromedio = c.promedio.some((valor) => valor !== null);
    const barra = { borderRadius: 4, borderSkipped: "start", maxBarThickness: 16, categoryPercentage: 0.7, barPercentage: 0.9 };
    const series = [{ label: "Vistas de la carrera", data: c.vistas, backgroundColor: COLORES.vistas, ...barra }];
    if (hayPromedio) {
      series.push({ label: "Promedio de la zona (misma área)", data: c.promedio, backgroundColor: COLORES.promedio, ...barra });
    }
    new Chart(carreras, {
      type: "bar",
      data: { labels: c.etiquetas, datasets: series },
      options: {
        indexAxis: "y",
        maintainAspectRatio: false,
        plugins: {
          legend: hayPromedio ? { ...leyenda, labels: { ...leyenda.labels, pointStyle: "rectRounded" } } : { display: false },
          tooltip: {
            ...tooltip,
            callbacks: {
              label: (ctx) => ctx.raw === null ? `${ctx.dataset.label}: sin datos suficientes` : `${ctx.dataset.label}: ${ctx.formattedValue}`,
            },
          },
        },
        scales: {
          x: ejeValores,
          y: { ...ejeCategorias, ticks: { callback(valor) { const t = this.getLabelForValue(valor); return t.length > 28 ? t.slice(0, 27) + "…" : t; } } },
        },
      },
    });
  }

  // Distribuciones del perfil (una sola serie: sin leyenda).
  const distribucion = (id, clave, horizontal) => {
    const lienzo = document.getElementById(id);
    if (!lienzo || !datos[clave]) return;
    new Chart(lienzo, {
      type: "bar",
      data: {
        labels: datos[clave].etiquetas,
        datasets: [{
          label: "Personas",
          data: datos[clave].valores,
          backgroundColor: COLORES.vistas,
          borderRadius: 4,
          borderSkipped: "start",
          maxBarThickness: 28,
        }],
      },
      options: {
        indexAxis: horizontal ? "y" : "x",
        maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip },
        scales: horizontal
          ? { x: ejeValores, y: ejeCategorias }
          : { x: ejeCategorias, y: ejeValores },
      },
    });
  };
  distribucion("grafico-edad", "edad", false);
  distribucion("grafico-zona", "zona", true);
})();
