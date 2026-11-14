// Buscador de la home: sugerencias en vivo con la API de catálogo.
(function () {
  const form = document.getElementById("search-box-home");
  const input = document.getElementById("home-search-input");
  const dropdown = document.getElementById("home-search-dropdown");
  if (!form || !input || !dropdown) return;

  const urlApi = form.dataset.apiCarreras;
  const urlBuscar = form.dataset.urlBuscar;
  const urlFicha = form.dataset.urlFicha; // termina en /0/
  let temporizador = null;
  let ultimaConsulta = "";

  function crear(tag, clases, texto) {
    const el = document.createElement(tag);
    if (clases) el.className = clases;
    if (texto !== undefined) el.textContent = texto;
    return el;
  }

  function iniciales(nombre) {
    return nombre
      .split(/\s+/)
      .filter((p) => p.length > 2)
      .slice(0, 3)
      .map((p) => p[0].toUpperCase())
      .join("") || nombre.slice(0, 2).toUpperCase();
  }

  function mostrar(resultados, consulta) {
    dropdown.replaceChildren();

    if (resultados.length === 0) {
      const vacio = crear(
        "div",
        "px-4 py-3 text-xs text-gray-400 font-medium",
        "No encontramos esa carrera. "
      );
      const link = crear(
        "a",
        "text-blue-600 font-bold hover:underline",
        "Ver todas ➔"
      );
      link.href = urlBuscar;
      vacio.appendChild(link);
      dropdown.appendChild(vacio);
    } else {
      resultados.forEach((carrera) => {
        const item = crear(
          "a",
          "w-full text-left px-4 py-3 hover:bg-blue-50 transition flex items-center gap-3 border-b border-gray-100 last:border-0"
        );
        item.href = urlFicha.replace(/\/0\/$/, `/${carrera.id}/`);

        item.appendChild(
          crear(
            "div",
            "bg-blue-600 text-white font-extrabold text-xs w-9 h-9 rounded-lg flex items-center justify-center shrink-0",
            iniciales(carrera.instituto.nombre)
          )
        );
        const textos = crear("div");
        const titulo = crear("div", "text-sm font-bold text-gray-800", carrera.nombre);
        titulo.appendChild(
          crear("span", "font-medium text-gray-500", ` — ${carrera.instituto.nombre}`)
        );
        textos.appendChild(titulo);
        textos.appendChild(
          crear(
            "div",
            "text-[11px] text-gray-400 mt-0.5",
            [carrera.area.nombre, ...carrera.localidades.slice(0, 2)].join(" · ")
          )
        );
        item.appendChild(textos);
        item.appendChild(
          crear("span", "ml-auto text-blue-600 font-bold text-xs shrink-0", "Ver ficha ➔")
        );
        dropdown.appendChild(item);
      });

      const todos = crear(
        "a",
        "block px-4 py-2 text-xs font-bold text-blue-600 hover:bg-blue-50 text-center",
        "Ver todos los resultados ➔"
      );
      todos.href = `${urlBuscar}?q=${encodeURIComponent(consulta)}`;
      dropdown.appendChild(todos);
    }
    dropdown.classList.remove("hidden");
  }

  async function sugerir(consulta) {
    ultimaConsulta = consulta;
    try {
      const params = new URLSearchParams({ q: consulta, page_size: "5" });
      const respuesta = await fetch(`${urlApi}?${params}`, {
        headers: { Accept: "application/json" },
      });
      if (!respuesta.ok) return;
      const datos = await respuesta.json();
      // Ignora respuestas viejas si la persona siguió escribiendo.
      if (consulta === ultimaConsulta) mostrar(datos.results, consulta);
    } catch (error) {
      dropdown.classList.add("hidden");
    }
  }

  input.addEventListener("input", function () {
    const consulta = this.value.trim();
    clearTimeout(temporizador);
    if (consulta.length < 2) {
      dropdown.classList.add("hidden");
      return;
    }
    temporizador = setTimeout(() => sugerir(consulta), 250);
  });

  input.addEventListener("keydown", (e) => {
    if (e.key === "Escape") dropdown.classList.add("hidden");
  });

  document.addEventListener("click", (e) => {
    if (!form.contains(e.target) && !dropdown.contains(e.target)) {
      dropdown.classList.add("hidden");
    }
  });
})();
