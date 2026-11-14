// Test vocacional RIASEC (RF07, RF08): puntaje con reglas fijas, sin IA.
// A iguales respuestas, igual resultado. Los datos (preguntas, áreas y
// carreras afines) vienen del servidor en #datos-test.
(function () {
  const nodoDatos = document.getElementById("datos-test");
  if (!nodoDatos) return;
  const { preguntas, areas } = JSON.parse(nodoDatos.textContent);

  const DIMENSIONES = {
    R: ["Realista", "actividades prácticas, con herramientas o al aire libre"],
    I: ["Investigador", "analizar, investigar y resolver problemas"],
    A: ["Artístico", "crear, diseñar y expresarte"],
    S: ["Social", "enseñar, cuidar y ayudar a otras personas"],
    E: ["Emprendedor", "liderar, organizar y convencer"],
    C: ["Convencional", "ordenar, registrar y seguir procedimientos"],
  };
  const ORDEN = ["R", "I", "A", "S", "E", "C"];

  const $ = (id) => document.getElementById(id);
  const intro = $("test-intro");
  const seccionPreguntas = $("test-preguntas");
  const seccionResultado = $("test-resultado");
  const btnAnterior = $("test-anterior");
  const btnSiguiente = $("test-siguiente");

  let respuestas = [];
  let paso = 0;

  function crear(tag, clases, texto) {
    const el = document.createElement(tag);
    if (clases) el.className = clases;
    if (texto !== undefined) el.textContent = texto;
    return el;
  }

  function iconos() {
    if (window.lucide) window.lucide.createIcons();
  }

  function mostrar(seccion) {
    [intro, seccionPreguntas, seccionResultado].forEach((s) => {
      s.hidden = s !== seccion;
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function iniciar() {
    respuestas = new Array(preguntas.length).fill(null);
    paso = 0;
    mostrar(seccionPreguntas);
    renderPregunta();
  }

  function renderPregunta() {
    const total = preguntas.length;
    const respondidas = respuestas.filter((v) => v !== null).length;
    const porcentaje = Math.round((respondidas / total) * 100);
    $("test-paso").textContent = `Pregunta ${paso + 1} de ${total}`;
    $("test-porcentaje").textContent = `${porcentaje}%`;
    $("test-barra").style.width = `${porcentaje}%`;
    $("test-barra-contenedor").setAttribute("aria-valuenow", porcentaje);
    $("test-enunciado").textContent = `${preguntas[paso].texto}?`;

    const escala = $("test-escala");
    escala.replaceChildren();
    [1, 2, 3, 4, 5].forEach((valor) => {
      const elegida = respuestas[paso] === valor;
      const boton = crear("button", `opcion-escala${elegida ? " elegida" : ""}`, String(valor));
      boton.type = "button";
      boton.setAttribute("role", "radio");
      boton.setAttribute("aria-checked", String(elegida));
      boton.addEventListener("click", () => responder(valor));
      escala.appendChild(boton);
    });

    btnAnterior.disabled = paso === 0;
    btnSiguiente.disabled = respuestas[paso] === null;
    btnSiguiente.textContent = paso === total - 1 ? "Ver resultado" : "Siguiente";
  }

  function responder(valor) {
    respuestas[paso] = valor;
    renderPregunta();
    // Avanza solo para agilizar, salvo en la última pregunta.
    if (paso < preguntas.length - 1) setTimeout(() => avanzar(1), 220);
  }

  function avanzar(delta) {
    if (delta > 0 && respuestas[paso] === null) return;
    if (delta > 0 && paso === preguntas.length - 1) {
      mostrarResultado();
      return;
    }
    paso = Math.min(Math.max(paso + delta, 0), preguntas.length - 1);
    renderPregunta();
  }

  // Suma por dimensión normalizada a 0-100 (reglas fijas).
  function calcularPuntajes() {
    const puntajes = {};
    ORDEN.forEach((d) => {
      const valores = preguntas
        .map((p, i) => (p.dim === d ? respuestas[i] : null))
        .filter((v) => v !== null);
      if (!valores.length) {
        puntajes[d] = 0;
        return;
      }
      const suma = valores.reduce((a, b) => a + b, 0);
      const minimo = valores.length;
      const maximo = valores.length * 5;
      puntajes[d] = Math.round(((suma - minimo) / (maximo - minimo)) * 100);
    });
    return puntajes;
  }

  function mostrarResultado() {
    const puntajes = calcularPuntajes();
    // Empates: se respeta el orden R-I-A-S-E-C.
    const ranking = [...ORDEN].sort(
      (a, b) => puntajes[b] - puntajes[a] || ORDEN.indexOf(a) - ORDEN.indexOf(b)
    );
    const [d1, d2] = ranking;
    $("res-codigo").textContent = ranking.slice(0, 3).join("");

    const resumen = $("res-resumen");
    resumen.replaceChildren(
      "Tu mayor afinidad es con el perfil ",
      crear("strong", "text-slate-800", DIMENSIONES[d1][0]),
      ` (${DIMENSIONES[d1][1]}), seguido por el `,
      crear("strong", "text-slate-800", DIMENSIONES[d2][0]),
      ` (${DIMENSIONES[d2][1]}).`
    );

    const barras = $("res-barras");
    barras.replaceChildren();
    ranking.forEach((d) => {
      const fila = crear("div");
      const etiquetas = crear("div", "flex justify-between text-xs font-semibold");
      etiquetas.append(
        crear("span", "text-slate-700", `${d} · ${DIMENSIONES[d][0]}`),
        crear("span", "text-slate-500", `${puntajes[d]}%`)
      );
      const fondo = crear("div", "mt-1 h-2.5 rounded-full bg-slate-100 overflow-hidden");
      const barra = crear("div", "h-full rounded-full bg-gradient-to-r from-brand-600 to-indigoSoft-600");
      barra.style.width = `${puntajes[d]}%`;
      fondo.appendChild(barra);
      fila.append(etiquetas, fondo);
      barras.appendChild(fila);
    });

    // Afinidad de cada área = promedio de las dimensiones de su código.
    const recomendadas = areas
      .map((area) => {
        const letras = [...area.riasec].filter((l) => l in puntajes);
        const afinidad = letras.length
          ? Math.round(letras.reduce((s, l) => s + puntajes[l], 0) / letras.length)
          : 0;
        return { ...area, afinidad };
      })
      .sort((a, b) => b.afinidad - a.afinidad || a.nombre.localeCompare(b.nombre, "es"))
      .slice(0, 3);

    const contenedorAreas = $("res-areas");
    contenedorAreas.replaceChildren();
    recomendadas.forEach((area, i) => {
      const fila = crear(
        "a",
        `flex items-center gap-3 p-3 rounded-2xl ${i === 0 ? "bg-indigoSoft-50 border border-indigoSoft-100" : "bg-slate-50 border border-slate-100"} hover:bg-white transition`
      );
      fila.href = area.url;
      const numero = crear(
        "span",
        `w-8 h-8 rounded-xl ${i === 0 ? "bg-indigoSoft-600 text-white" : "bg-white text-slate-600"} font-bold text-sm flex items-center justify-center shrink-0`,
        String(i + 1)
      );
      const textos = crear("div", "flex-1");
      textos.append(
        crear("p", "font-semibold text-sm text-slate-900", area.nombre),
        crear("p", "text-[11px] text-slate-500", `Código del área: ${area.riasec}`)
      );
      fila.append(numero, textos, crear("span", "text-sm font-bold text-indigoSoft-600", `${area.afinidad}%`));
      contenedorAreas.appendChild(fila);
    });

    const contenedorCarreras = $("res-carreras");
    contenedorCarreras.replaceChildren();
    const afines = recomendadas.flatMap((a) => a.carreras).slice(0, 4);
    if (!afines.length) {
      contenedorCarreras.appendChild(
        crear(
          "p",
          "p-3 rounded-2xl bg-slate-50 border border-slate-100 text-sm text-slate-500",
          "Todavía no hay carreras publicadas en estas áreas. Explorá el buscador para ver toda la oferta."
        )
      );
    }
    afines.forEach((carrera) => {
      const enlace = crear("a", "block p-3 rounded-2xl bg-slate-50 border border-slate-100 hover:bg-white hover:border-indigoSoft-100 transition");
      enlace.href = carrera.url;
      enlace.append(
        crear("p", "font-semibold text-sm text-slate-900", carrera.nombre),
        crear("p", "text-[11px] text-slate-500", carrera.instituto)
      );
      contenedorCarreras.appendChild(enlace);
    });

    if (recomendadas.length) $("res-ver-afines").href = recomendadas[0].url;
    mostrar(seccionResultado);
    iconos();
  }

  document.querySelectorAll("[data-test-iniciar]").forEach((b) => b.addEventListener("click", iniciar));
  document.querySelectorAll("[data-test-reiniciar]").forEach((b) => b.addEventListener("click", () => mostrar(intro)));
  btnAnterior.addEventListener("click", () => avanzar(-1));
  btnSiguiente.addEventListener("click", () => avanzar(1));
})();
