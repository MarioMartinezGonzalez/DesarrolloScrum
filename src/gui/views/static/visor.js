const formulario = document.querySelector("#carga");
const archivo = formulario.elements.archivo;
const vistaPrevia = document.querySelector("#vista-previa");
const panelPrevision = document.querySelector("#panel-prevision");
const botonPredecir = document.querySelector("#btn-predecir");
const estado = document.querySelector("#mensaje-estado");
const metricas = document.querySelector("#panel-metricas");
const resultado = document.querySelector("#resultado-prevision");
const formato = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 3 });
let observadorGrafica;
let peticionVista;

archivo.addEventListener("change", async () => {
    peticionVista?.abort();
    panelPrevision.hidden = true;
    resultado.hidden = true;
    metricas.replaceChildren();
    estado.textContent = "";
    if (!archivo.files.length) return;

    peticionVista = new AbortController();
    try {
        const respuesta = await fetch(formulario.action, {
            method: "POST",
            body: new FormData(formulario),
            signal: peticionVista.signal,
        });
        const html = new DOMParser().parseFromString(await respuesta.text(), "text/html");
        const contenido = html.querySelector("#vista-previa");
        if (!contenido) throw new Error("No se pudo cargar la vista previa.");
        observadorGrafica?.disconnect();
        vistaPrevia.replaceChildren(...contenido.childNodes);
        conectarVistaPrevia();
        panelPrevision.hidden = !respuesta.ok || !vistaPrevia.querySelector("[data-pronosticable]");
    } catch (error) {
        if (error.name === "AbortError") return;
        const aviso = elemento("p", "aviso", "No se pudo cargar la vista previa.");
        aviso.setAttribute("role", "alert");
        vistaPrevia.replaceChildren(aviso);
    }
});

function conectarVistaPrevia() {
    const ampliar = document.querySelector("#ampliar-tabla");
    if (ampliar) {
        const tabla = document.querySelector("#observaciones");
        const recuento = document.querySelector("#recuento-filas");
        const adicionales = tabla.querySelectorAll("[data-fila-extra]");
        ampliar.hidden = false;
        ampliar.addEventListener("click", () => {
            const expandida = ampliar.getAttribute("aria-expanded") === "true";
            adicionales.forEach((fila) => { fila.hidden = expandida; });
            ampliar.setAttribute("aria-expanded", String(!expandida));
            ampliar.textContent = expandida ? "Ver más filas" : "Mostrar menos filas";
            const total = tabla.tBodies[0].rows.length;
            recuento.textContent = `${expandida ? total - adicionales.length : total} de ${tabla.dataset.total} filas`;
        });
    }
    const datosGrafica = document.querySelector("#datos-grafica");
    if (datosGrafica) configurarGrafica(JSON.parse(datosGrafica.textContent));
}

conectarVistaPrevia();

function numero(valor) {
    if (Math.abs(valor) >= 1e9 || (valor !== 0 && Math.abs(valor) < 0.001)) {
        return valor.toExponential(2).replace(".", ",");
    }
    return formato.format(valor);
}

function escala(valores, { cero = false, entero = false } = {}) {
    const magnitud = Math.max(...valores.map(Math.abs)) || 1;
    const factor = entero ? 1 : 10 ** Math.max(-323, Math.floor(Math.log10(magnitud)));
    const minimo = Math.min(...valores, ...(cero ? [0] : [])) / factor;
    const maximo = Math.max(...valores, ...(cero ? [0] : [])) / factor;
    const margen = (maximo - minimo || Math.abs(maximo) || 1) * 0.08;
    const abajo = cero && minimo === 0 ? 0 : minimo - margen;
    const arriba = maximo + margen;
    const aproximado = (arriba - abajo) / 4;
    const orden = 10 ** Math.floor(Math.log10(aproximado));
    const salto = ([1, 2, 2.5, 5, 10].find((n) => n * orden >= aproximado) ?? 10) * orden;
    const paso = entero ? Math.max(1, Math.ceil(salto)) : salto;
    const desde = Math.floor(abajo / paso);
    const hasta = Math.ceil(arriba / paso);
    return {
        marcas: Array.from({ length: hasta - desde + 1 }, (_, i) => (desde + i) * paso * factor),
        proporcion: (valor) => (valor / factor / paso - desde) / (hasta - desde),
    };
}

function configurarGrafica(datos) {
    const lienzo = document.querySelector("#grafica");
    const barras = document.querySelector("#barras");
    const serie = document.querySelector("#serie");
    const tipo = document.querySelector("#tipo-grafica");
    const leyenda = document.querySelector("#leyenda");
    const lectura = document.querySelector("#lectura-punto");
    const unidad = lienzo.closest("figure").dataset.unidad;
    const ctx = lienzo.getContext("2d");
    const estilo = getComputedStyle(lienzo);
    const tinta = estilo.getPropertyValue("--verde").trim();
    const texto = estilo.getPropertyValue("--secundario").trim();
    const regla = estilo.getPropertyValue("--regla").trim();
    const relleno = estilo.getPropertyValue("--verde-claro").trim();
    let punto = null;
    let seleccionarPorX;

    function conectar() {
        const actual = datos.series[Number(serie?.value ?? 0)];
        tipo.querySelector('[value="caja"]').disabled = !actual.caja;
        if (tipo.value === "caja" && !actual.caja) tipo.value = "histograma";
        punto = null;
        leyenda.textContent = actual.nombre;
        lectura.textContent = "";
        barras.hidden = tipo.value !== "barras";
        lienzo.hidden = tipo.value === "barras";
        lienzo.classList.toggle("caja", tipo.value === "caja");
        lienzo.tabIndex = tipo.value === "caja" ? -1 : 0;
        if (tipo.value === "barras") dibujarBarras(actual);
        else dibujar();
    }

    function dibujar() {
        if (lienzo.hidden || !lienzo.clientWidth) return;
        const actual = datos.series[Number(serie?.value ?? 0)];
        const ancho = lienzo.clientWidth;
        const alto = lienzo.clientHeight;
        const dpr = devicePixelRatio || 1;
        lienzo.width = Math.round(ancho * dpr);
        lienzo.height = Math.round(alto * dpr);
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.font = `12px ${estilo.getPropertyValue("--sans")}`;
        const derecha = ancho - 12;
        const arriba = 14;
        const abajo = alto - 27;
        seleccionarPorX = null;

        if (tipo.value === "linea") dibujarLinea(actual, derecha, arriba, abajo);
        if (tipo.value === "histograma") dibujarHistograma(actual, derecha, arriba, abajo);
        if (tipo.value === "caja") dibujarCaja(actual.caja, derecha, arriba, abajo);
    }

    function ejeVertical(convertir, marcas, derecha, arriba, abajo) {
        const izquierda = Math.min(derecha / 3, 12 + Math.max(...marcas.map((v) => ctx.measureText(numero(v)).width)));
        const y = (valor) => abajo - convertir(valor) * (abajo - arriba);
        ctx.textBaseline = "middle";
        ctx.textAlign = "right";
        ctx.fillStyle = texto;
        ctx.strokeStyle = regla;
        ctx.lineWidth = 1;
        for (const marca of marcas) {
            trazo(ctx, izquierda, y(marca), derecha, y(marca));
            ctx.fillText(numero(marca), izquierda - 8, y(marca), izquierda - 8);
        }
        return { izquierda, y };
    }

    function ejeHorizontal(marcas, izquierda, derecha, abajo) {
        if (!marcas.length) return;
        const maxima = Math.min(115, (derecha - izquierda) / 2.15);
        const cantidad = Math.min(marcas.length, Math.max(2, Math.floor((derecha - izquierda) / 75)));
        const candidatos = Array.from({ length: cantidad }, (_, i) => marcas[
            cantidad === 1 ? 0 : Math.round(i * (marcas.length - 1) / (cantidad - 1))
        ]);
        const ultima = candidatos.at(-1);
        const fin = acortar(ctx, ultima.texto, maxima);
        const tope = Math.min(derecha, ultima.x) - ctx.measureText(fin).width;
        let borde = izquierda - 12;
        ctx.fillStyle = texto;
        ctx.textBaseline = "top";
        ctx.textAlign = "left";
        for (const marca of candidatos.slice(0, -1)) {
            const etiqueta = acortar(ctx, marca.texto, maxima);
            const ancho = ctx.measureText(etiqueta).width;
            const inicio = Math.max(izquierda, marca.x - ancho / 2);
            if (inicio < borde + 12 || inicio + ancho + 12 > tope) continue;
            ctx.fillText(etiqueta, inicio, abajo + 9);
            borde = inicio + ancho;
        }
        ctx.fillText(fin, Math.max(izquierda, tope), abajo + 9);
    }

    function dibujarLinea(actual, derecha, arriba, abajo) {
        const presentes = actual.valores.filter((valor) => valor !== null);
        if (!presentes.length) {
            lectura.textContent = "No hay valores en el tramo mostrado.";
            return;
        }
        const vertical = escala(presentes);
        const { izquierda, y } = ejeVertical(vertical.proporcion, vertical.marcas, derecha, arriba, abajo);
        const desde = datos.posiciones[0];
        const hasta = datos.posiciones.at(-1);
        const x = (i) => izquierda + (desde === hasta ? 0.5 : (datos.posiciones[i] - desde) / (hasta - desde)) * (derecha - izquierda);
        ejeHorizontal(datos.etiquetas.map((texto, i) => ({ texto, x: x(i) })), izquierda, derecha, abajo);

        ctx.strokeStyle = tinta;
        ctx.lineWidth = 2.1;
        ctx.lineJoin = "round";
        ctx.beginPath();
        actual.valores.forEach((valor, i) => {
            if (valor === null) return;
            if (i === 0 || actual.valores[i - 1] === null) ctx.moveTo(x(i), y(valor));
            else ctx.lineTo(x(i), y(valor));
        });
        ctx.stroke();
        actual.valores.forEach((valor, i) => {
            if (valor !== null && actual.valores[i - 1] == null && actual.valores[i + 1] == null) {
                circulo(ctx, x(i), y(valor), 3, tinta);
            }
        });

        const activo = punto ?? actual.valores.findLastIndex((valor) => valor !== null);
        const valor = actual.valores[activo];
        if (punto !== null) {
            ctx.strokeStyle = texto;
            ctx.lineWidth = 1;
            ctx.setLineDash([3, 4]);
            trazo(ctx, x(punto), arriba, x(punto), abajo);
            ctx.setLineDash([]);
        }
        if (valor !== null) circulo(ctx, x(activo), y(valor), 3.5, tinta);
        lectura.textContent = `${datos.etiquetas[activo]} / ${valor === null ? "Sin dato" : numero(valor)}`;
        lienzo.setAttribute("aria-label", `Serie temporal de ${actual.nombre}. Usa las flechas para consultar los puntos.`);
        seleccionarPorX = (px) => datos.posiciones.reduce((mejor, _, i) =>
            Math.abs(x(i) - px) < Math.abs(x(mejor) - px) ? i : mejor, 0);
    }

    function dibujarHistograma(actual, derecha, arriba, abajo) {
        const bloques = actual.histograma;
        const vertical = escala(bloques.map((bloque) => bloque.frecuencia), { cero: true, entero: true });
        const { izquierda, y } = ejeVertical(vertical.proporcion, vertical.marcas, derecha, arriba, abajo);
        const base = (derecha - izquierda) / bloques.length;
        const x = (i) => izquierda + base * i;
        bloques.forEach((bloque, i) => {
            if (!bloque.frecuencia) return;
            ctx.fillStyle = punto === i ? tinta : relleno;
            ctx.fillRect(x(i) + 1, y(bloque.frecuencia), Math.max(1, base - 2), abajo - y(bloque.frecuencia));
            ctx.strokeStyle = tinta;
            ctx.strokeRect(x(i) + 1, y(bloque.frecuencia), Math.max(1, base - 2), abajo - y(bloque.frecuencia));
        });
        const marcas = bloques.map((bloque, i) => ({ texto: numero(bloque.inicio), x: x(i) }));
        if (bloques.at(-1).fin !== bloques[0].inicio) marcas.push({ texto: numero(bloques.at(-1).fin), x: derecha });
        ejeHorizontal(marcas, izquierda, derecha, abajo);
        if (punto !== null) {
            const { inicio, fin, frecuencia } = bloques[punto];
            lectura.textContent = `${numero(inicio)}${inicio === fin ? "" : ` a ${numero(fin)}`} / ${frecuencia} observaciones`;
        } else {
            lectura.textContent = `${bloques.reduce((total, b) => total + b.frecuencia, 0)} observaciones`;
        }
        lienzo.setAttribute("aria-label", `Histograma de ${actual.nombre}. Usa las flechas para consultar los intervalos.`);
        seleccionarPorX = (px) => Math.min(bloques.length - 1, Math.max(0, Math.floor((px - izquierda) / base)));
    }

    function dibujarCaja(caja, derecha, arriba, abajo) {
        const izquierda = 12;
        const medio = (arriba + abajo) / 2;
        const horizontal = escala([caja.inferior, caja.superior, ...caja.extremos]);
        const x = (valor) => izquierda + horizontal.proporcion(valor) * (derecha - izquierda);
        ctx.strokeStyle = regla;
        ctx.lineWidth = 1;
        for (const marca of horizontal.marcas) trazo(ctx, x(marca), arriba, x(marca), abajo);
        ctx.strokeStyle = tinta;
        ctx.lineWidth = 1.5;
        trazo(ctx, x(caja.inferior), medio, x(caja.superior), medio);
        trazo(ctx, x(caja.inferior), medio - 11, x(caja.inferior), medio + 11);
        trazo(ctx, x(caja.superior), medio - 11, x(caja.superior), medio + 11);
        ctx.fillStyle = relleno;
        const ancho = Math.max(1, x(caja.cuartil_3) - x(caja.cuartil_1));
        ctx.fillRect(x(caja.cuartil_1), medio - 20, ancho, 40);
        ctx.strokeRect(x(caja.cuartil_1), medio - 20, ancho, 40);
        trazo(ctx, x(caja.mediana), medio - 20, x(caja.mediana), medio + 20);
        caja.extremos.forEach((valor) => circulo(ctx, x(valor), medio, 3, tinta));
        ejeHorizontal(horizontal.marcas.map((valor) => ({ texto: numero(valor), x: x(valor) })), izquierda, derecha, abajo);
        const resumen = `Mediana ${numero(caja.mediana)}${unidad ? ` ${unidad}` : ""}`;
        lectura.textContent = resumen;
        lienzo.setAttribute("aria-label", `Diagrama de caja. ${resumen}. Cuartiles ${numero(caja.cuartil_1)} y ${numero(caja.cuartil_3)}.`);
    }

    function dibujarBarras(actual) {
        const valores = actual.valores.filter((valor) => valor !== null);
        const factor = Math.max(...valores.map(Math.abs), 1);
        const minimo = Math.min(...valores, 0) / factor;
        const maximo = Math.max(...valores, 0) / factor;
        const rango = maximo - minimo || 1;
        const cero = -minimo / rango * 100;
        const filas = actual.valores.map((valor, i) => {
            const fila = elemento("div", "barra-fila");
            const etiqueta = elemento("span", "barra-etiqueta", datos.etiquetas[i]);
            const pista = elemento("span", "barra-pista");
            pista.setAttribute("aria-hidden", "true");
            pista.style.setProperty("--cero", `${cero}%`);
            if (valor !== null) {
                const barra = elemento("span", "barra-valor");
                const extremo = (valor / factor - minimo) / rango * 100;
                barra.style.setProperty("--inicio", `${Math.min(cero, extremo)}%`);
                barra.style.setProperty("--ancho", `${Math.abs(cero - extremo)}%`);
                pista.append(barra);
            }
            fila.append(etiqueta, pista, elemento("span", "barra-numero", valor === null ? "Sin dato" : numero(valor)));
            return fila;
        });
        barras.replaceChildren(...filas);
        lectura.textContent = datos.categorias > filas.length ? `${filas.length} de ${datos.categorias} categorías` : `${filas.length} categorías`;
    }

    function seleccionar(indice) {
        if (indice === punto) return;
        punto = indice;
        dibujar();
    }

    lienzo.addEventListener("pointermove", (evento) => {
        if (seleccionarPorX) seleccionar(seleccionarPorX(evento.offsetX));
    });
    lienzo.addEventListener("pointerleave", () => seleccionar(null));
    lienzo.addEventListener("blur", () => seleccionar(null));
    lienzo.addEventListener("keydown", (evento) => {
        if (evento.key === "Escape") seleccionar(null);
        if (!seleccionarPorX || !["ArrowLeft", "ArrowRight"].includes(evento.key)) return;
        evento.preventDefault();
        const actual = datos.series[Number(serie?.value ?? 0)];
        const ultimo = (tipo.value === "linea" ? actual.valores.length : actual.histograma.length) - 1;
        const avance = evento.key === "ArrowLeft" ? -1 : 1;
        seleccionar(Math.min(ultimo, Math.max(0, (punto ?? (tipo.value === "linea" ? ultimo : 0)) + avance)));
    });
    serie?.addEventListener("change", conectar);
    tipo.addEventListener("change", conectar);
    observadorGrafica = new ResizeObserver(dibujar);
    observadorGrafica.observe(lienzo);
    conectar();
}

function elemento(etiqueta, clase, texto = "") {
    const nodo = document.createElement(etiqueta);
    nodo.className = clase;
    nodo.textContent = texto;
    return nodo;
}

function trazo(ctx, x1, y1, x2, y2) {
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();
}

function circulo(ctx, x, y, radio, color) {
    ctx.beginPath();
    ctx.arc(x, y, radio, 0, Math.PI * 2);
    ctx.fillStyle = color;
    ctx.fill();
}

function acortar(ctx, texto, ancho) {
    if (ctx.measureText(texto).width <= ancho) return texto;
    let prefijo = texto.slice(0, 60);
    while (prefijo && ctx.measureText(`${prefijo}…`).width > ancho) prefijo = prefijo.slice(0, -1);
    return `${prefijo.trimEnd()}…`;
}


botonPredecir.addEventListener("click", async () => {
    const seleccionado = archivo.files[0];
    if (!seleccionado) return;
    botonPredecir.disabled = true;
    resultado.hidden = true;
    metricas.replaceChildren();
    estado.textContent = "Entrenando modelos…";

    try {
        const respuesta = await fetch("/api/predecir", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                csv_contenido: await seleccionado.text(),
                metodo_nulos: document.querySelector("#select-nulos").value,
            }),
        });
        const datos = await respuesta.json();
        if (archivo.files[0] !== seleccionado) return;
        if (!respuesta.ok) {
            estado.textContent = datos.mensaje;
            return;
        }
        estado.textContent = `Entrenamiento: ${datos.total_entrenamiento} filas · Validación: ${datos.total_validacion} filas`;
        renderizarMetricas(datos.metricas);
        resultado.hidden = false;
        renderizarGraficaComparativa(datos.grafica_comparativa);
    } catch {
        if (archivo.files[0] === seleccionado) estado.textContent = "No se pudo completar la previsión.";
    } finally {
        botonPredecir.disabled = false;
    }
});

function renderizarMetricas(valoresPorModelo) {
    for (const [modelo, valores] of Object.entries(valoresPorModelo)) {
        const tarjeta = elemento("p", "metrica");
        tarjeta.append(
            elemento("strong", "", modelo),
            document.createTextNode(` · MAE ${numero(valores.MAE)} · RMSE ${numero(valores.RMSE)}`),
        );
        metricas.appendChild(tarjeta);
    }
}

function renderizarGraficaComparativa(grafica) {
  const canvas = document.getElementById("canvas-comparativa");
  const tituloEl = document.getElementById("titulo-grafica");
  const leyendaEl = document.getElementById("leyenda-grafica");
  if (!canvas || !grafica || !Array.isArray(grafica.series)) return;

  if (tituloEl) tituloEl.textContent = grafica.titulo;

  const ctx = canvas.getContext("2d");
  const ancho = canvas.clientWidth;
  const alto = canvas.clientHeight;
  const dpr = devicePixelRatio || 1;
  canvas.width = Math.round(ancho * dpr);
  canvas.height = Math.round(alto * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const margen = { top: 24, right: 24, bottom: 44, left: 68 };
  const areaAncho = ancho - margen.left - margen.right;
  const areaAlto = alto - margen.top - margen.bottom;

  ctx.clearRect(0, 0, ancho, alto);

  const ejeX = grafica.eje_x || [];
  const minY = grafica.rango_y.min;
  const maxY = grafica.rango_y.max === minY ? minY + 1 : grafica.rango_y.max;
  const totalX = Math.max(ejeX.length - 1, 1);

  const indiceFecha = new Map(ejeX.map((f, idx) => [f, idx]));
  const coordX = (idx) => margen.left + (idx / totalX) * areaAncho;
  const coordY = (val) =>
    margen.top + areaAlto - ((val - minY) / (maxY - minY)) * areaAlto;

  // Ejes base
  ctx.strokeStyle = "#cbd5e1";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(margen.left, margen.top);
  ctx.lineTo(margen.left, alto - margen.bottom);
  ctx.lineTo(ancho - margen.right, alto - margen.bottom);
  ctx.stroke();

  // Dibujo de cada serie (histórico, real y predicciones de modelos)
  if (leyendaEl) leyendaEl.innerHTML = "";

  grafica.series.forEach((serie) => {
    ctx.save();
    ctx.strokeStyle = serie.color || "#1f77b4";
    ctx.lineWidth = serie.id === "real" ? 2.5 : 2;
    ctx.setLineDash(serie.estilo === "discontinua" ? [6, 4] : []);

    ctx.beginPath();
    serie.fechas.forEach((fecha, i) => {
      const x = coordX(indiceFecha.get(fecha) ?? i);
      const y = coordY(serie.valores[i]);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
    ctx.restore();

    if (leyendaEl) {
      const item = document.createElement("span");
      item.style.color = serie.color;
      item.style.marginRight = "16px";
      item.textContent = `● ${serie.nombre}`;
      leyendaEl.appendChild(item);
    }
  });
}
