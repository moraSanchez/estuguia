// Perfil: vista previa de la foto elegida antes de guardar.
(function () {
  const input = document.querySelector("[data-input-foto]");
  const vista = document.querySelector("[data-vista-previa]");
  const nombre = document.querySelector("[data-nombre-archivo]");
  if (!input || !vista) return;

  let urlAnterior = null;

  input.addEventListener("change", () => {
    const archivo = input.files && input.files[0];
    if (!archivo) return;
    if (nombre) nombre.textContent = archivo.name;
    if (!archivo.type.startsWith("image/")) return;
    if (urlAnterior) URL.revokeObjectURL(urlAnterior);
    urlAnterior = URL.createObjectURL(archivo);
    const img = document.createElement("img");
    img.src = urlAnterior;
    img.alt = "Vista previa de tu nueva foto";
    img.className = "w-full h-full rounded-full object-cover ring-4 ring-white shadow-sm";
    vista.replaceChildren(img);
  });
})();

// Historial del test: confirmar antes de borrar un resultado.
document.querySelectorAll("form[data-confirmar]").forEach((formulario) => {
  formulario.addEventListener("submit", (evento) => {
    if (!window.confirm(formulario.dataset.confirmar)) evento.preventDefault();
  });
});
