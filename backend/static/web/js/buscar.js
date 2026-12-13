// Buscador: panel de filtros desplegable en celular, filtros que se
// aplican al marcarlos (en escritorio) y orden automático.
(function () {
  const form = document.getElementById("form-buscar");
  const sidebar = document.getElementById("sidebar-filtros");
  const btnAbrir = document.getElementById("btn-abrir-modal");
  const btnCerrar = document.getElementById("btn-cerrar-modal");
  const selectOrden = document.getElementById("ordenar-resultados");
  const escritorio = () => window.matchMedia("(min-width: 1024px)").matches;

  function abrirModal() {
    sidebar.classList.remove("hidden");
    sidebar.classList.add("flex");
    document.body.classList.add("overflow-hidden");
  }

  function cerrarModal() {
    if (escritorio()) return;
    sidebar.classList.add("hidden");
    sidebar.classList.remove("flex");
    document.body.classList.remove("overflow-hidden");
  }

  if (btnAbrir) btnAbrir.addEventListener("click", abrirModal);
  if (btnCerrar) btnCerrar.addEventListener("click", cerrarModal);
  if (sidebar) {
    sidebar.addEventListener("click", (e) => {
      if (e.target === sidebar) cerrarModal();
    });
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") cerrarModal();
  });

  // Al pasar a escritorio (rotar la tablet, agrandar la ventana) con el
  // panel abierto, se libera el scroll de la página y se cierra el modal.
  window.matchMedia("(min-width: 1024px)").addEventListener("change", (e) => {
    if (!e.matches) return;
    document.body.classList.remove("overflow-hidden");
    if (sidebar) {
      sidebar.classList.add("hidden");
      sidebar.classList.remove("flex");
    }
  });

  if (!form) return;

  // En escritorio, cada filtro aplica la búsqueda al marcarlo; en celular
  // se elige todo y se toca "Aplicar filtros".
  form.querySelectorAll("[data-autoenviar]").forEach((campo) => {
    campo.addEventListener("change", () => {
      if (escritorio()) form.submit();
    });
  });

  // Cambiar el orden vuelve a buscar sin tener que tocar "Aplicar".
  if (selectOrden) selectOrden.addEventListener("change", () => form.submit());
})();
