// Comunidad: el formulario muestra categoría y carrera (consultas) o
// puntaje (reseñas) según el tipo elegido, y se reabre si hubo errores.
(function () {
  const dialogo = document.getElementById("dialogo-publicar");
  if (!dialogo) return;
  const form = dialogo.querySelector("[data-form-publicar]");
  const tipos = form.querySelectorAll('input[name="tipo"]');
  const instituto = form.querySelector('select[name="instituto"]');
  const carrera = form.querySelector('select[name="carrera"]');

  const institutos = [...instituto.options].slice(1);
  const carreras = [...carrera.options].slice(1);

  // Deja en el select la opción vacía y las indicadas. Conserva la elegida
  // si sigue entre ellas; si no, vuelve a la vacía.
  function ofrecer(select, opciones, textoVacio) {
    const elegida = select.value;
    const vacia = select.options[0];
    vacia.textContent = textoVacio;
    select.replaceChildren(vacia, ...opciones);
    select.value = opciones.some((o) => o.value === elegida) ? elegida : "";
  }

  // La carrera se elige después del instituto, entre las suyas.
  function actualizarCarreras() {
    const elegido = instituto.value;
    ofrecer(
      carrera,
      carreras.filter((o) => elegido && o.dataset.instituto === elegido),
      elegido ? "Ninguna / General" : "Primero elegí un instituto",
    );
    carrera.disabled = !elegido;
  }

  function actualizar() {
    const elegido = form.querySelector('input[name="tipo"]:checked');
    const esResena = elegido && elegido.value === "resena";
    form.querySelectorAll("[data-solo-consulta]").forEach((el) => { el.hidden = esResena; });
    form.querySelectorAll("[data-solo-resena]").forEach((el) => { el.hidden = !esResena; });
    const titulo = dialogo.querySelector("#titulo-dialogo-publicar");
    if (titulo) titulo.textContent = esResena ? "Escribir reseña" : "Crear consulta";
    // Se puede reseñar cualquier instituto; una consulta se vincula solo a
    // los que tienen carreras publicadas.
    ofrecer(
      instituto,
      institutos.filter((o) => esResena || "conOferta" in o.dataset),
      esResena ? "Elegí el instituto" : "Ninguno / General",
    );
    actualizarCarreras();
  }

  tipos.forEach((radio) => radio.addEventListener("change", actualizar));
  actualizar();
  instituto.addEventListener("change", actualizarCarreras);

  if (dialogo.hasAttribute("data-abrir-al-cargar") && dialogo.showModal) {
    dialogo.showModal();
  }
})();

// Menús «···» (<details data-menu>): se cierran con un clic afuera, con
// Escape o al abrir otro.
(function () {
  const menus = document.querySelectorAll("details[data-menu]");
  document.addEventListener("click", (evento) => {
    menus.forEach((menu) => {
      if (menu.open && !menu.contains(evento.target)) menu.open = false;
    });
  });
  document.addEventListener("keydown", (evento) => {
    if (evento.key !== "Escape") return;
    menus.forEach((menu) => {
      if (!menu.open) return;
      menu.open = false;
      menu.querySelector("summary").focus();
    });
  });
})();

// Buscador: la × aparece al escribir y, si había una búsqueda hecha, borrar
// todo el texto vuelve a mostrar todas las publicaciones.
(function () {
  const campo = document.querySelector("[data-buscador]");
  const limpiar = document.querySelector("[data-limpiar-busqueda]");
  if (!campo || !limpiar) return;
  const VOLVER_AL_CAMPO = "comunidad-volver-al-buscador";
  const buscado = campo.defaultValue.trim(); // lo que trajo el servidor
  let saliendo = false;

  // Al recargar se devuelve el cursor al campo, para poder seguir escribiendo.
  function recargarSinBusqueda() {
    if (saliendo) return;
    saliendo = true;
    sessionStorage.setItem(VOLVER_AL_CAMPO, "1");
    window.location.assign(limpiar.href);
  }

  function mostrarLimpiar() {
    limpiar.hidden = campo.value === "";
  }

  campo.addEventListener("input", () => {
    mostrarLimpiar();
    if (buscado && campo.value.trim() === "") recargarSinBusqueda();
  });

  limpiar.addEventListener("click", (evento) => {
    if (evento.ctrlKey || evento.metaKey || evento.shiftKey) return;
    evento.preventDefault();
    campo.value = "";
    mostrarLimpiar();
    recargarSinBusqueda();
  });

  // Con «Atrás» la página puede volver con el campo ya borrado.
  window.addEventListener("pageshow", (evento) => {
    if (!evento.persisted) return;
    saliendo = false;
    campo.value = campo.defaultValue;
    mostrarLimpiar();
  });

  if (sessionStorage.getItem(VOLVER_AL_CAMPO)) {
    sessionStorage.removeItem(VOLVER_AL_CAMPO);
    campo.focus({ preventScroll: true });
  }
})();

// Adjunto: muestra el nombre del archivo elegido.
(function () {
  const campo = document.querySelector("[data-input-adjunto]");
  const nombre = document.querySelector("[data-nombre-adjunto]");
  if (!campo || !nombre) return;
  const caja = campo.closest("[data-caja-adjunto]");

  function mostrar() {
    const archivo = campo.files && campo.files[0];
    nombre.textContent = archivo ? archivo.name : nombre.dataset.vacio;
  }
  campo.addEventListener("change", mostrar);
  mostrar();
  // El input está oculto a la vista: el foco se marca en su caja.
  campo.addEventListener("focus", () => { caja.style.borderColor = "#2563EB"; });
  campo.addEventListener("blur", () => { caja.style.borderColor = ""; });
})();

// Denunciar: un solo diálogo para publicaciones y respuestas. base.js lo abre.
(function () {
  const dialogo = document.getElementById("dialogo-denunciar");
  if (!dialogo) return;
  const form = dialogo.querySelector("[data-form-denunciar]");
  let menu = null;

  document.querySelectorAll("[data-denunciar]").forEach((boton) => {
    boton.addEventListener("click", () => {
      form.reset();
      form.action = boton.dataset.denunciar;
      dialogo.querySelector("#titulo-denunciar").textContent = boton.dataset.encabezado;
      dialogo.querySelector("[data-titulo-denunciado]").textContent = boton.dataset.titulo;
      menu = boton.closest("details[data-menu]");
    });
  });

  // El foco vuelve al botón «···».
  dialogo.addEventListener("close", () => {
    if (!menu) return;
    menu.open = false;
    menu.querySelector("summary").focus();
  });
})();

// Editar una respuesta propia: un solo diálogo para todas. base.js lo abre.
(function () {
  const dialogo = document.getElementById("dialogo-editar-respuesta");
  if (!dialogo) return;
  const form = dialogo.querySelector("form");
  const texto = form.querySelector("textarea");
  let menu = null;

  document.querySelectorAll("[data-editar-respuesta]").forEach((boton) => {
    boton.addEventListener("click", () => {
      form.action = boton.dataset.editarRespuesta;
      texto.value = boton.dataset.texto;
      texto.focus();
      menu = boton.closest("details[data-menu]");
    });
  });

  // El foco vuelve al botón «···».
  dialogo.addEventListener("close", () => {
    if (!menu) return;
    menu.open = false;
    menu.querySelector("summary").focus();
  });
})();

// Al volver de una acción sobre una respuesta (#respuesta-N), se abre la
// lista donde está.
(function () {
  const destino = document.getElementById(window.location.hash.slice(1));
  const lista = destino && destino.closest("[data-respuestas]");
  if (!lista) return;
  lista.open = true;
  destino.scrollIntoView();
})();
