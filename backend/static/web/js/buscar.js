// Buscador: modal de filtros en celular y orden automático.
(function () {
  const form = document.getElementById("form-buscar");
  const sidebar = document.getElementById("sidebar-filtros");
  const btnAbrir = document.getElementById("btn-abrir-modal");
  const btnCerrar = document.getElementById("btn-cerrar-modal");
  const selectOrden = document.getElementById("ordenar-resultados");

  function abrirModal() {
    sidebar.classList.remove("hidden");
    sidebar.classList.add("flex");
    document.body.classList.add("overflow-hidden");
  }

  function cerrarModal() {
    if (window.innerWidth < 768) {
      sidebar.classList.add("hidden");
      sidebar.classList.remove("flex");
      document.body.classList.remove("overflow-hidden");
    }
  }

  if (btnAbrir) btnAbrir.addEventListener("click", abrirModal);
  if (btnCerrar) btnCerrar.addEventListener("click", cerrarModal);
  if (sidebar) {
    sidebar.addEventListener("click", (e) => {
      if (e.target === sidebar) cerrarModal();
    });
  }

  // Cambiar el orden vuelve a buscar sin tener que tocar "Aplicar".
  if (selectOrden && form) {
    selectOrden.addEventListener("change", () => form.submit());
  }
})();
