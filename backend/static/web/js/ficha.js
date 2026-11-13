// Ficha: copiar el link para compartir.
(function () {
  const btnShare = document.getElementById("btn-share");
  const toast = document.getElementById("toast-notification");
  if (!btnShare || !toast) return;

  function mostrarToast(mensaje) {
    toast.textContent = mensaje;
    toast.classList.remove("hidden");
    toast.classList.add("flex");
    setTimeout(() => {
      toast.classList.add("hidden");
      toast.classList.remove("flex");
    }, 2500);
  }

  btnShare.addEventListener("click", async () => {
    const url = btnShare.dataset.url || window.location.href;
    try {
      if (navigator.share) {
        await navigator.share({ title: document.title, url });
        return;
      }
      await navigator.clipboard.writeText(url);
      mostrarToast("🔗 ¡Link copiado!");
    } catch (error) {
      if (error && error.name === "AbortError") return; // canceló el menú
      mostrarToast("No pudimos copiar el link. Copialo desde la barra.");
    }
  });
})();
