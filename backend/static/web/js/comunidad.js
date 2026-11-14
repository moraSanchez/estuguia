// Comunidad: el formulario muestra categoría (consultas) o instituto y
// puntaje (reseñas) según el tipo elegido, y se reabre si hubo errores.
(function () {
  const dialogo = document.getElementById("dialogo-publicar");
  if (!dialogo) return;
  const form = dialogo.querySelector("[data-form-publicar]");
  const tipos = form.querySelectorAll('input[name="tipo"]');

  function actualizar() {
    const elegido = form.querySelector('input[name="tipo"]:checked');
    const esResena = elegido && elegido.value === "resena";
    form.querySelectorAll("[data-solo-consulta]").forEach((el) => { el.hidden = esResena; });
    form.querySelectorAll("[data-solo-resena]").forEach((el) => { el.hidden = !esResena; });
    const titulo = dialogo.querySelector("#titulo-dialogo-publicar");
    if (titulo) titulo.textContent = esResena ? "Escribir reseña" : "Crear consulta";
  }

  tipos.forEach((radio) => radio.addEventListener("change", actualizar));
  actualizar();

  if (dialogo.hasAttribute("data-abrir-al-cargar") && dialogo.showModal) {
    dialogo.showModal();
  }
})();
