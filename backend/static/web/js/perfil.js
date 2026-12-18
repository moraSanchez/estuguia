// Perfil: encuadre, guardado y borrado de la foto, sin perder lo que se
// haya escrito en el resto del formulario.
(function () {
  const input = document.querySelector("[data-input-foto]");
  const dialogo = document.getElementById("dialogo-foto");
  const formPerfil = document.getElementById("perfil-form");
  if (!input || !dialogo || !formPerfil) return;

  // Formatos y peso: los mismos que valida el servidor (cuentas/avatar.py).
  // El límite de píxeles es solo del navegador: se envía ya recortada.
  const FORMATOS = ["image/jpeg", "image/png", "image/webp", "image/gif"];
  const PESO_MAXIMO = 5 * 1024 * 1024;
  const PIXELES_MAXIMOS = 40000000;
  const LADO_FINAL = 512; // el servidor lo reduce a 256
  const NO_ES_IMAGEN = "El archivo no es una imagen válida.";
  const SIN_CONEXION = "No pudimos guardar el cambio. Probá de nuevo.";
  const BORRADOR = "perfil-sin-guardar";

  const error = document.querySelector("[data-error-foto]");
  const errorEncuadre = dialogo.querySelector("[data-error-encuadre]");
  const marco = dialogo.querySelector("[data-encuadre]");
  const imagen = dialogo.querySelector("[data-imagen-encuadre]");
  const zoom = dialogo.querySelector("[data-zoom]");
  const guardar = dialogo.querySelector("[data-guardar-foto]");
  // Punto de la imagen (en sus píxeles) que queda en el centro del círculo.
  let centro = { x: 0, y: 0 };
  let url = null;

  function mostrarError(elemento, texto) {
    elemento.textContent = texto;
    elemento.hidden = !texto;
  }

  // ---- Recarga conservando lo escrito ----
  function guardarBorrador() {
    const datos = [...new FormData(formPerfil)].filter(([n]) => n !== "csrfmiddlewaretoken");
    sessionStorage.setItem(BORRADOR, JSON.stringify(datos));
  }

  function recargar() {
    guardarBorrador();
    window.location.assign(formPerfil.dataset.url);
  }

  const borrador = sessionStorage.getItem(BORRADOR);
  if (borrador) {
    sessionStorage.removeItem(BORRADOR);
    const datos = JSON.parse(borrador);
    [...formPerfil.elements].forEach((campo) => {
      if (!campo.name || campo.name === "csrfmiddlewaretoken") return;
      const valores = datos.filter(([n]) => n === campo.name).map(([, v]) => v);
      if (campo.type === "checkbox") campo.checked = valores.includes(campo.value);
      else if (valores.length) [campo.value] = valores;
    });
  }

  // Cambiar la contraseña también recarga la página.
  document.getElementById("form-contrasena").addEventListener("submit", guardarBorrador);

  async function enviar(formulario, datos) {
    try {
      const respuesta = await fetch(formulario.action, {
        method: "POST", body: datos, headers: { Accept: "application/json" },
      });
      if (respuesta.ok && !respuesta.redirected) return "";
      const cuerpo = await respuesta.json();
      return cuerpo.error || SIN_CONEXION;
    } catch {
      return SIN_CONEXION;
    }
  }

  // ---- Encuadre ----
  // Píxeles de pantalla por cada píxel de la imagen.
  function escala() {
    return (marco.clientWidth / Math.min(imagen.naturalWidth, imagen.naturalHeight)) * Number(zoom.value);
  }

  function dibujar() {
    const lado = marco.clientWidth;
    const e = escala();
    const mitad = lado / 2 / e;
    const limitar = (valor, largo) => Math.min(Math.max(valor, mitad), largo - mitad);
    centro = {
      x: limitar(centro.x, imagen.naturalWidth),
      y: limitar(centro.y, imagen.naturalHeight),
    };
    imagen.style.width = `${imagen.naturalWidth * e}px`;
    imagen.style.height = `${imagen.naturalHeight * e}px`;
    imagen.style.left = `${lado / 2 - centro.x * e}px`;
    imagen.style.top = `${lado / 2 - centro.y * e}px`;
  }

  function mover(dx, dy) {
    const e = escala();
    centro = { x: centro.x - dx / e, y: centro.y - dy / e };
    dibujar();
  }

  function cambiarZoom(valor) {
    zoom.value = String(valor); // el deslizador lo limita a su rango
    dibujar();
  }

  zoom.addEventListener("input", dibujar);
  window.addEventListener("resize", () => { if (dialogo.open) dibujar(); });
  marco.addEventListener("wheel", (evento) => {
    evento.preventDefault();
    cambiarZoom(Number(zoom.value) * Math.exp(-evento.deltaY / 500));
  }, { passive: false });
  marco.addEventListener("keydown", (evento) => {
    const paso = { ArrowLeft: [-10, 0], ArrowRight: [10, 0], ArrowUp: [0, -10], ArrowDown: [0, 10] }[evento.key];
    if (!paso) return;
    evento.preventDefault();
    mover(...paso);
  });

  // Un dedo o el mouse arrastran; dos dedos hacen zoom.
  const punteros = new Map();
  const distancia = () => {
    const [a, b] = [...punteros.values()];
    return Math.hypot(a.x - b.x, a.y - b.y);
  };
  marco.addEventListener("pointerdown", (evento) => {
    marco.setPointerCapture(evento.pointerId);
    punteros.set(evento.pointerId, { x: evento.clientX, y: evento.clientY });
    marco.style.cursor = "grabbing";
  });
  marco.addEventListener("pointermove", (evento) => {
    const previo = punteros.get(evento.pointerId);
    if (!previo) return;
    const antes = punteros.size === 2 ? distancia() : 0;
    punteros.set(evento.pointerId, { x: evento.clientX, y: evento.clientY });
    if (antes) cambiarZoom((Number(zoom.value) * distancia()) / antes);
    else if (punteros.size === 1) mover(evento.clientX - previo.x, evento.clientY - previo.y);
  });
  ["pointerup", "pointercancel"].forEach((tipo) => {
    marco.addEventListener(tipo, (evento) => {
      punteros.delete(evento.pointerId);
      if (!punteros.size) marco.style.cursor = "grab";
    });
  });

  // ---- Elegir y guardar ----
  input.addEventListener("change", () => {
    const archivo = input.files && input.files[0];
    if (!archivo) return;
    input.value = ""; // permite volver a elegir el mismo archivo
    mostrarError(error, "");
    if (!FORMATOS.includes(archivo.type)) {
      mostrarError(error, "Formato no admitido. Subí una foto JPG, PNG, WebP o GIF.");
      return;
    }
    if (archivo.size > PESO_MAXIMO) {
      mostrarError(error, "La foto no puede pesar más de 5 MB.");
      return;
    }
    if (url) URL.revokeObjectURL(url);
    url = URL.createObjectURL(archivo);
    imagen.src = url;
  });

  imagen.addEventListener("error", () => mostrarError(error, NO_ES_IMAGEN));
  imagen.addEventListener("load", () => {
    const { naturalWidth: ancho, naturalHeight: alto } = imagen;
    if (!ancho || !alto) return mostrarError(error, NO_ES_IMAGEN);
    if (ancho * alto > PIXELES_MAXIMOS) {
      return mostrarError(error, "La foto tiene dimensiones demasiado grandes.");
    }
    centro = { x: ancho / 2, y: alto / 2 };
    zoom.value = "1";
    punteros.clear();
    mostrarError(errorEncuadre, "");
    dialogo.showModal();
    dibujar();
    marco.focus();
  });

  guardar.addEventListener("click", async () => {
    const lienzo = document.createElement("canvas");
    lienzo.width = LADO_FINAL;
    lienzo.height = LADO_FINAL;
    const pincel = lienzo.getContext("2d");
    pincel.imageSmoothingQuality = "high";
    const lado = marco.clientWidth / escala();
    pincel.drawImage(
      imagen, centro.x - lado / 2, centro.y - lado / 2, lado, lado,
      0, 0, LADO_FINAL, LADO_FINAL,
    );
    guardar.disabled = true;
    guardar.textContent = "Guardando…";
    mostrarError(errorEncuadre, "");
    const recorte = await new Promise((listo) => { lienzo.toBlob(listo, "image/png"); });
    const datos = new FormData(input.form);
    datos.set("foto", recorte, "foto.png");
    const fallo = await enviar(input.form, datos);
    if (!fallo) return recargar();
    mostrarError(errorEncuadre, fallo);
    guardar.disabled = false;
    guardar.textContent = "Guardar foto";
  });

  // ---- Quitar ----
  // En window, después de base.js: llega sin cancelar recién al confirmar.
  window.addEventListener("submit", async (evento) => {
    if (evento.defaultPrevented || !evento.target.matches("[data-quitar-foto]")) return;
    evento.preventDefault();
    const fallo = await enviar(evento.target, new FormData(evento.target));
    if (fallo) mostrarError(error, fallo);
    else recargar();
  });
})();
