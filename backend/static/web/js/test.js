// Test vocacional RIASEC (RF07, RF08, RF21).
// Las preguntas están en bloques de 4 tarjetas con respuestas en píldoras
// (radios reales del formulario). El navegador solo pagina y muestra el
// progreso: el puntaje lo calcula el servidor con reglas fijas.
(function () {
  const nodoDatos = document.getElementById("datos-test");
  const form = document.getElementById("test-form");
  if (!nodoDatos || !form) return;
  const { total } = JSON.parse(nodoDatos.textContent);

  const $ = (id) => document.getElementById(id);
  const intro = $("test-intro");
  const cargando = $("test-cargando");
  const bloques = [...form.querySelectorAll("[data-bloque]")];
  const ultimo = bloques.length - 1; // el contexto
  const btnAnterior = $("test-anterior");
  const btnSiguiente = $("test-siguiente");
  const btnEnviar = $("test-enviar");
  let actual = 0;

  const preguntasDe = (bloque) => [...bloque.querySelectorAll("[data-pregunta]")];
  const respondida = (pregunta) => !!pregunta.querySelector("input:checked");
  const iconos = () => window.lucide && window.lucide.createIcons();

  function respondidas() {
    return form.querySelectorAll("[data-pregunta] input:checked").length;
  }

  function mostrarBoton(boton, visible) {
    boton.classList.toggle("hidden", !visible);
    boton.classList.toggle("inline-flex", visible);
  }

  function actualizar() {
    const hechas = respondidas();
    const porcentaje = Math.round(((hechas + (actual === ultimo ? 1 : 0)) / (total + 1)) * 100);
    $("test-respondidas").textContent = hechas;
    $("test-barra").style.width = `${porcentaje}%`;
    $("test-barra-contenedor").setAttribute("aria-valuenow", porcentaje);
    $("test-paso").textContent = actual === ultimo
      ? "Último paso: contanos de vos"
      : `Bloque ${actual + 1} de ${ultimo}`;
    form.querySelectorAll("[data-punto]").forEach((punto) => {
      const i = Number(punto.dataset.punto);
      punto.classList.toggle("bg-indigoSoft-600", i < actual);
      punto.classList.toggle("bg-brand-400", i === actual);
      punto.classList.toggle("bg-slate-200", i > actual);
    });

    const pendientes = actual === ultimo ? [] : preguntasDe(bloques[actual]).filter((p) => !respondida(p));
    btnSiguiente.disabled = pendientes.length > 0;
    // Nunca los dos a la vez: "Siguiente" en los bloques y "Ver resultado"
    // solo en el último paso. Se usa la clase "hidden" (el atributo hidden
    // no alcanza: lo pisa la clase inline-flex de Tailwind).
    mostrarBoton(btnSiguiente, actual !== ultimo);
    mostrarBoton(btnEnviar, actual === ultimo);
    btnAnterior.style.visibility = actual === 0 ? "hidden" : "visible";
    $("test-faltan").textContent = pendientes.length
      ? `Te ${pendientes.length === 1 ? "falta 1 respuesta" : `faltan ${pendientes.length} respuestas`} en este bloque`
      : "";
  }

  function irA(indice) {
    actual = Math.max(0, Math.min(indice, ultimo));
    bloques.forEach((b, i) => { b.hidden = i !== actual; });
    actualizar();
    window.scrollTo({ top: 0, behavior: "smooth" });
    iconos();
  }

  function iniciar() {
    intro.hidden = true;
    form.hidden = false;
    irA(0);
  }

  // Al responder: marca la tarjeta y baja a la próxima pregunta sin responder.
  form.addEventListener("change", (evento) => {
    const tarjeta = evento.target.closest("[data-pregunta]");
    if (!tarjeta) return;
    tarjeta.classList.add("border-indigoSoft-100");
    const numero = tarjeta.querySelector("[data-numero]");
    numero.classList.remove("bg-slate-100", "text-slate-500");
    numero.classList.add("bg-indigoSoft-600", "text-white");
    actualizar();
    const siguiente = preguntasDe(bloques[actual]).find((p) => !respondida(p));
    const destino = siguiente || $("test-navegacion");
    setTimeout(() => destino.scrollIntoView({ behavior: "smooth", block: "center" }), 150);
  });

  btnSiguiente.addEventListener("click", () => {
    if (!btnSiguiente.disabled) irA(actual + 1);
  });
  btnAnterior.addEventListener("click", () => irA(actual - 1));
  document.querySelectorAll("[data-test-iniciar]").forEach((b) => b.addEventListener("click", iniciar));

  form.addEventListener("submit", (evento) => {
    if (respondidas() < total) {
      evento.preventDefault();
      const incompleto = bloques.findIndex((b, i) => i < ultimo && preguntasDe(b).some((p) => !respondida(p)));
      irA(incompleto);
      return;
    }
    // La pantalla de carga se muestra en el próximo cuadro para no cancelar
    // el envío del formulario.
    requestAnimationFrame(() => {
      form.hidden = true;
      cargando.hidden = false;
      window.scrollTo({ top: 0, behavior: "smooth" });
      iconos();
      const textos = [
        "Calculando tu puntaje RIASEC",
        "Buscando áreas afines en el catálogo",
        "Preparando tu devolución personalizada",
      ];
      let i = 0;
      setInterval(() => {
        i = Math.min(i + 1, textos.length - 1);
        $("test-cargando-texto").textContent = textos[i];
      }, 1800);
    });
  });

  // Volver con "Atrás" desde el resultado: no quedar en la pantalla de carga.
  window.addEventListener("pageshow", (evento) => {
    if (evento.persisted && !cargando.hidden) {
      cargando.hidden = true;
      form.hidden = false;
      irA(ultimo);
    }
  });
})();
