// Hilo de consultas (Mis consultas y enlace del instituto).
(() => {
  // Arranca mostrando el último mensaje.
  document.querySelectorAll("[data-hilo]").forEach((hilo) => {
    hilo.scrollTop = hilo.scrollHeight;
  });

  document.querySelectorAll("form[data-caja-mensaje]").forEach((formulario) => {
    const texto = formulario.querySelector("textarea");
    const boton = formulario.querySelector("button[type=submit]");
    if (!texto) return;

    // La caja crece con el texto hasta su alto máximo.
    const ajustar = () => {
      texto.style.height = "auto";
      texto.style.height = `${texto.scrollHeight}px`;
    };
    texto.addEventListener("input", ajustar);
    ajustar();

    // Ctrl/Cmd + Enter envía; Enter solo hace salto de línea.
    texto.addEventListener("keydown", (evento) => {
      if (evento.key === "Enter" && (evento.ctrlKey || evento.metaKey)) {
        evento.preventDefault();
        formulario.requestSubmit();
      }
    });

    // Evita el doble envío.
    formulario.addEventListener("submit", (evento) => {
      if (!texto.value.trim()) {
        evento.preventDefault();
        return;
      }
      if (boton) boton.disabled = true;
    });
  });

  // Confirmación antes de cerrar una consulta.
  document.querySelectorAll("form[data-confirmar]").forEach((formulario) => {
    formulario.addEventListener("submit", (evento) => {
      if (!window.confirm(formulario.dataset.confirmar)) evento.preventDefault();
    });
  });
})();
