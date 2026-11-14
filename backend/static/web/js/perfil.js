// Perfil: asistente de 2 pasos (un solo formulario, se envía al final).
(function () {
  const form = document.getElementById("perfil-form");
  if (!form) return;

  const paso1 = form.querySelector('[data-paso="1"]');
  const paso2 = form.querySelector('[data-paso="2"]');
  const btnSiguiente = form.querySelector("[data-btn-siguiente]");
  const btnAtras = form.querySelector("[data-btn-atras]");
  const btnFinalizar = form.querySelector("[data-btn-finalizar]");
  const barraPaso2 = document.querySelector("[data-barra-paso2]");
  const textoPaso = document.querySelector("[data-texto-paso]");

  function irAPaso(numero) {
    const segundo = numero === 2;
    paso1.classList.toggle("hidden", segundo);
    paso2.classList.toggle("hidden", !segundo);
    btnSiguiente.classList.toggle("hidden", segundo);
    btnAtras.classList.toggle("hidden", !segundo);
    btnFinalizar.classList.toggle("hidden", !segundo);
    barraPaso2.classList.toggle("bg-blue-600", segundo);
    barraPaso2.classList.toggle("bg-gray-200", !segundo);
    textoPaso.textContent = `Paso ${numero} de 2`;
  }

  btnSiguiente.addEventListener("click", () => irAPaso(2));
  btnAtras.addEventListener("click", () => irAPaso(1));

  // Si el servidor devolvió errores en el paso 2, se abre directamente ahí.
  irAPaso(form.dataset.pasoInicial === "2" ? 2 : 1);
})();
