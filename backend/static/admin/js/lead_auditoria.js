// Detalle del lead en el admin: copiar el correo del estudiante.
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-eg-copiar]").forEach((boton) => {
    boton.addEventListener("click", async () => {
      const texto = boton.dataset.egCopiar;
      const original = boton.textContent;
      try {
        await navigator.clipboard.writeText(texto);
        boton.textContent = "Copiado";
      } catch (error) {
        // Sin permiso de portapapeles: se selecciona para copiar a mano.
        const enlace = boton.parentElement.querySelector("[data-eg-correo]");
        if (enlace) window.getSelection().selectAllChildren(enlace);
        boton.textContent = "Seleccionado";
      }
      setTimeout(() => { boton.textContent = original; }, 1800);
    });
  });
});
