// Pantallas de cuenta: mostrar u ocultar la contraseña.
document.querySelectorAll("[data-contrasena]").forEach((contenedor) => {
  const input = contenedor.querySelector("input");
  const boton = contenedor.querySelector("[data-toggle-contrasena]");
  const abierto = contenedor.querySelector("[data-ojo-abierto]");
  const cerrado = contenedor.querySelector("[data-ojo-cerrado]");
  if (!input || !boton) return;

  boton.addEventListener("click", () => {
    const mostrar = input.type === "password";
    input.type = mostrar ? "text" : "password";
    abierto.classList.toggle("hidden", mostrar);
    cerrado.classList.toggle("hidden", !mostrar);
  });
});
