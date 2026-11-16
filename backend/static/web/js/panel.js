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

  // Botones que piden confirmación (ej. "Dar de baja" en el editor).
  document.querySelectorAll("[data-confirmar-boton]").forEach((boton) => {
    boton.addEventListener("click", (evento) => {
      if (!window.confirm(boton.dataset.confirmarBoton)) evento.preventDefault();
    });
  });

  // Monitoreo: "Chequear ahora" puede tardar unos segundos; se evita el
  // doble envío y se muestra que está trabajando.
  document.querySelectorAll("form[data-chequear]").forEach((formulario) => {
    formulario.addEventListener("submit", () => {
      const boton = formulario.querySelector("button[type=submit]");
      const etiqueta = formulario.querySelector("[data-etiqueta]");
      if (etiqueta) etiqueta.textContent = "Chequeando…";
      if (boton) setTimeout(() => { boton.disabled = true; }, 0);
    });
  });

  // Editor de carreras: "Agregar sede / período" clona la fila vacía del
  // formset de Django y actualiza TOTAL_FORMS.
  document.querySelectorAll("[data-agregar]").forEach((boton) => {
    const prefijo = boton.dataset.agregar;
    const filas = document.querySelector(`[data-filas="${prefijo}"]`);
    const vacio = document.querySelector(`[data-vacio="${prefijo}"]`);
    const total = document.getElementById(`id_${prefijo}-TOTAL_FORMS`);
    if (!filas || !vacio || !total) return;
    boton.addEventListener("click", () => {
      const indice = Number(total.value);
      const html = vacio.innerHTML.replaceAll("__prefix__", String(indice));
      filas.insertAdjacentHTML("beforeend", html);
      total.value = String(indice + 1);
      if (window.lucide) window.lucide.createIcons();
      const primero = filas.lastElementChild.querySelector("select, input:not([type=hidden])");
      if (primero) primero.focus();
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
