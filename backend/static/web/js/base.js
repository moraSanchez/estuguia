// Comportamiento común del sitio: íconos, aparición al hacer scroll,
// avisos que se ocultan solos, diálogos y confirmaciones.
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
    // Clic fuera del contenido cierra el diálogo. Tiene que empezar afuera:
    // arrastrar algo desde adentro y soltarlo afuera no lo cierra.
    let empezoAfuera = false;
    dialogo.addEventListener("pointerdown", (e) => {
      empezoAfuera = e.target === dialogo;
    });
    dialogo.addEventListener("click", (e) => {
      if (e.target === dialogo && empezoAfuera) dialogo.close();
    });
  });

  // Confirmaciones: un formulario (o su botón de envío) con data-confirmar
  // se envía recién al aceptar en parciales/dialogo_confirmar.html.
  const confirmacion = document.getElementById("dialogo-confirmar");
  if (confirmacion) {
    const aceptar = confirmacion.querySelector("[data-aceptar]");
    let pendiente = null; // { formulario, boton } que espera la respuesta
    let aceptado = false;

    document.addEventListener("submit", (evento) => {
      const formulario = evento.target;
      const boton = evento.submitter;
      const origen = [boton, formulario].find((el) => el && el.dataset.confirmar);
      if (!origen || aceptado || evento.defaultPrevented) return;
      evento.preventDefault();
      pendiente = { formulario, boton };
      const { confirmar, confirmarTitulo, confirmarAccion } = origen.dataset;
      confirmacion.querySelector("#titulo-confirmacion").textContent =
        confirmarTitulo || "¿Confirmás la acción?";
      confirmacion.querySelector("#mensaje-confirmacion").textContent = confirmar;
      aceptar.textContent = confirmarAccion || "Confirmar";
      confirmacion.showModal();
    });

    aceptar.addEventListener("click", () => {
      if (!pendiente) return;
      const { formulario, boton } = pendiente;
      confirmacion.close();
      aceptado = true;
      formulario.requestSubmit(boton);
      aceptado = false;
    });

    // El foco vuelve al botón de origen o, si estaba en un menú «···», al
    // botón que abre ese menú.
    confirmacion.addEventListener("close", () => {
      const boton = pendiente && pendiente.boton;
      pendiente = null;
      if (!boton) return;
      const menu = boton.closest("details[data-menu]");
      if (menu) menu.open = false;
      (menu ? menu.querySelector("summary") : boton).focus();
    });
  }
})();
