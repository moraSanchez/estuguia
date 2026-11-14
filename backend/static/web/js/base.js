// Comportamiento común del sitio: íconos, aparición al hacer scroll,
// avisos que se ocultan solos y cierre de diálogos.
(function () {
  if (window.lucide) window.lucide.createIcons();

  // Aparición suave de las secciones (respeta "reducir movimiento").
  const elementos = document.querySelectorAll(".reveal-on-scroll");
  if (!("IntersectionObserver" in window)) {
    elementos.forEach((el) => el.classList.add("is-visible"));
  } else {
    const observador = new IntersectionObserver(
      (entradas, obs) => {
        entradas.forEach((entrada) => {
          if (entrada.isIntersecting) {
            entrada.target.classList.add("is-visible");
            obs.unobserve(entrada.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -40px 0px" }
    );
    elementos.forEach((el) => observador.observe(el));
  }

  // Los mensajes de Django se ocultan a los 5 segundos.
  document.querySelectorAll("[data-mensaje]").forEach((mensaje, i) => {
    setTimeout(() => mensaje.remove(), 5000 + i * 400);
  });

  // Diálogos: botones [data-abrir="id"] y [data-cerrar].
  document.querySelectorAll("[data-abrir]").forEach((boton) => {
    boton.addEventListener("click", () => {
      const dialogo = document.getElementById(boton.dataset.abrir);
      if (dialogo && dialogo.showModal) dialogo.showModal();
    });
  });
  document.querySelectorAll("dialog").forEach((dialogo) => {
    dialogo.querySelectorAll("[data-cerrar]").forEach((boton) => {
      boton.addEventListener("click", () => dialogo.close());
    });
    // Clic fuera del contenido cierra el diálogo.
    dialogo.addEventListener("click", (e) => {
      if (e.target === dialogo) dialogo.close();
    });
  });
})();
