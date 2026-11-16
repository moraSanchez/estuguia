// Panel del equipo.
// - Formularios con data-confirmar: piden confirmación antes de enviarse
//   (ej. "Eliminar" en Moderación).
// - Revisión del catálogo: seleccionar todas las filas, contar la selección
//   y habilitar "Publicar" solo cuando hay carreras marcadas.
(function () {
  document.querySelectorAll("form[data-confirmar]").forEach((formulario) => {
    formulario.addEventListener("submit", (evento) => {
      if (!window.confirm(formulario.dataset.confirmar)) evento.preventDefault();
    });
  });

  const form = document.querySelector("[data-panel]");
  if (!form) return;
  const todas = form.querySelector("[data-seleccionar-todas]");
  const contador = form.querySelector("[data-contador-seleccion]");
  const publicar = form.querySelector("[data-publicar-seleccion]");
  const filas = () => [...form.querySelectorAll("[data-fila]")];

  function actualizar() {
    const marcadas = filas().filter((f) => f.checked).length;
    contador.textContent = `${marcadas} ${marcadas === 1 ? "seleccionada" : "seleccionadas"}`;
    if (todas) {
      todas.disabled = filas().length === 0;
      todas.checked = marcadas > 0 && marcadas === filas().length;
    }
    if (publicar) publicar.disabled = marcadas === 0;
  }

  if (todas) {
    todas.addEventListener("change", () => {
      filas().forEach((f) => { f.checked = todas.checked; });
      actualizar();
    });
  }
  filas().forEach((f) => f.addEventListener("change", actualizar));
  actualizar();
})();
