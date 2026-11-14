// Panel de revisión: seleccionar todas las filas y contar la selección.
(function () {
  const form = document.querySelector("[data-panel]");
  if (!form) return;
  const todas = form.querySelector("[data-seleccionar-todas]");
  const contador = form.querySelector("[data-contador-seleccion]");
  const filas = () => [...form.querySelectorAll("[data-fila]")];

  function actualizar() {
    const marcadas = filas().filter((f) => f.checked).length;
    contador.textContent = `${marcadas} ${marcadas === 1 ? "seleccionada" : "seleccionadas"}`;
    if (todas) todas.checked = marcadas > 0 && marcadas === filas().length;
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
