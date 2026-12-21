const formulario = document.querySelector("#carga");
const archivo = formulario.elements.archivo;
const vistaPrevia = document.querySelector("#vista-previa");
const estadoCarga = document.querySelector("#estado-carga");
const panelPrevision = document.querySelector("#panel-prevision");
const botonPredecir = document.querySelector("#btn-predecir");
const botonEntrenar = document.querySelector("#btn-entrenar");
const botonGuardarModelo = document.querySelector("#btn-guardar-modelo");
const botonCargarModelo = document.querySelector("#btn-cargar-modelo");
const fichaModelo = document.querySelector("#ficha-modelo");
const panelOptimizacion = document.querySelector("#panel-optimizacion");
const campoOptimizar = document.querySelector("#campo-optimizar");
const optimizarHiperparametros = document.querySelector("#optimizar-hiperparametros");
const ventanas = document.querySelector("#ventanas");
const entradas = document.querySelector("#entradas");
const selectorModelo = document.querySelector("#select-modelo");
const fechaEntrada = document.querySelector("#fecha-entrada");
const demandaSalida = document.querySelector("#demanda-salida");
let modeloDisponible;
let idModelo;

const modos = panelPrevision.querySelectorAll("[data-modo]");
function elegirModo(modo) {
    for (const boton of modos) {
        const activo = boton.dataset.modo === modo;
        boton.setAttribute("aria-pressed", String(activo));
        document.getElementById("modo-" + boton.dataset.modo).hidden = !activo;
    }
    document.querySelector("#opciones-comunes").hidden = modo === "archivos";
}
for (const boton of modos) {
    boton.addEventListener("click", () => elegirModo(boton.dataset.modo));
}

function configurarColumna(selector, nombres) {
    selector.replaceChildren(...nombres.map(nombre => new Option(nombre, nombre)));
    selector.closest("label").hidden = nombres.length === 1;
}

function actualizarOpciones() {
    const disponible = modeloDisponible === selectorModelo.value;
    campoOptimizar.hidden = botonGuardarModelo.hidden = !disponible;
    optimizarHiperparametros.disabled = !disponible;
    if (!disponible) optimizarHiperparametros.checked = false;
    ventanas.hidden = !optimizarHiperparametros.checked;
    document.querySelector("#campo-test").hidden = !ventanas.hidden;
}
selectorModelo.addEventListener("change", actualizarOpciones);
optimizarHiperparametros.addEventListener("change", actualizarOpciones);

const porcentajeTest = document.querySelector("#porcentaje-test");
const estado = document.querySelector("#mensaje-estado");
const metricas = document.querySelector("#panel-metricas tbody");
const enlaceResultados = document.querySelector("#enlace-resultados");
const detalleEjecucion = document.querySelector("#detalle-ejecucion");
const resultado = document.querySelector("#resultado-prevision");
const horizonte = document.querySelector("#horizonte");
const unidadHorizonte = document.querySelector("#unidad-horizonte");
const formato = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 3 });
const formatoError = new Intl.NumberFormat("es-ES", {
    minimumFractionDigits: 2, maximumFractionDigits: 2,
});
let observadorGrafica;
let peticionVista;
let peticionPrevision;
const graficasDemanda = [...resultado.querySelectorAll("[data-serie-demanda]")];
const serieDemanda = {
    real: "--real",
    programada: "--programada",
    prevista: "--prevista",
    referencia_semanal: "--referencia",
};
const fechaCorta = new Intl.DateTimeFormat("es-ES", {
    timeZone: "UTC", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit",
});
const soloHora = new Intl.DateTimeFormat("es-ES", {
    timeZone: "UTC", hour: "2-digit", minute: "2-digit",
});
const soloDia = new Intl.DateTimeFormat("es-ES", {
    timeZone: "UTC", day: "2-digit", month: "2-digit",
});
const fechaCompleta = new Intl.DateTimeFormat("es-ES", {
    timeZone: "UTC", dateStyle: "short", timeStyle: "short",
});
const fechaMes = new Intl.DateTimeFormat("es-ES", {
    timeZone: "UTC", month: "short", year: "numeric",
});
let datosDemanda;
const datosAgrupados = new Map();

archivo.addEventListener("change", async () => {
    peticionVista?.abort();
    peticionPrevision?.abort();
    panelPrevision.hidden = true;
    resultado.hidden = true;
    enlaceResultados.hidden = true;
    metricas.replaceChildren();
    estado.textContent = "";
    delete estado.dataset.estado;
    if (!archivo.files.length) return;

    const consulta = new AbortController();
    peticionVista = consulta;
    vistaPrevia.setAttribute("aria-busy", "true");
    estadoCarga.textContent = "Leyendo el archivo…";
    try {
        const respuesta = await fetch(formulario.action, {
            method: "POST",
            body: new FormData(formulario),
            signal: consulta.signal,
        });
        const html = new DOMParser().parseFromString(await respuesta.text(), "text/html");
        const contenido = html.querySelector("#vista-previa");
        if (!contenido) throw new Error("No se pudo cargar la vista previa.");
        observadorGrafica?.disconnect();
        vistaPrevia.replaceChildren(...contenido.childNodes);
        conectarVistaPrevia();
        const pronosticable = Boolean(vistaPrevia.querySelector("[data-pronosticable]"));
        const entrenable = Boolean(vistaPrevia.querySelector("[data-entrenable]"));
        panelPrevision.hidden = !respuesta.ok || !(pronosticable || entrenable);
        botonPredecir.hidden = !pronosticable;
        modos[0].hidden = !pronosticable;
        modos[1].hidden = !entrenable;
        const actual = panelPrevision.querySelector('[aria-pressed="true"]');
        if (actual.hidden) elegirModo(pronosticable ? "prevision" : "entrenar");
        document.querySelector("#campo-horizonte").hidden = !pronosticable;
        horizonte.disabled = !pronosticable;
        botonEntrenar.hidden = !entrenable;
        if (entrenable) {
            const columnas = vistaPrevia.querySelector("[data-entrenable]").dataset;
            configurarColumna(fechaEntrada, JSON.parse(columnas.fechas));
            configurarColumna(demandaSalida, JSON.parse(columnas.demandas));
        }
        document.querySelector("#campo-test").hidden = !entrenable;
        porcentajeTest.disabled = !entrenable;
        actualizarOpciones();
        botonCargarModelo.hidden = !entrenable;
    } catch (error) {
        if (error.name === "AbortError") return;
        const aviso = elemento("p", "aviso", "No se pudo cargar la vista previa.");
        aviso.setAttribute("role", "alert");
        vistaPrevia.replaceChildren(aviso);
    } finally {
        if (peticionVista === consulta) {
            vistaPrevia.removeAttribute("aria-busy");
            estadoCarga.textContent = "";
        }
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
            recuento.textContent = `${expandida ? total - adicionales.length : total} de ${numero(Number(tabla.dataset.total))} filas`;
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

function escala(valores, { cero = false, entero = false, ajustada = false } = {}) {
    const magnitud = Math.max(...valores.map(Math.abs)) || 1;
    const factor = entero ? 1 : 10 ** Math.max(-323, Math.floor(Math.log10(magnitud)));
    const minimo = Math.min(...valores, ...(cero ? [0] : [])) / factor;
    const maximo = Math.max(...valores, ...(cero ? [0] : [])) / factor;
    const margen = (maximo - minimo || Math.abs(maximo) || 1) * 0.08;
    const abajo = cero && minimo === 0 ? 0 : minimo - margen;
    const arriba = maximo + margen;
    const aproximado = (arriba - abajo) / (ajustada ? 5 : 4);
    const orden = 10 ** Math.floor(Math.log10(aproximado));
    const salto = ([1, 2, 2.5, 5, 10].find((n) => n * orden >= aproximado) ?? 10) * orden;
    const paso = entero ? Math.max(1, Math.ceil(salto)) : salto;
    const desde = ajustada ? Math.ceil(abajo / paso) : Math.floor(abajo / paso);
    const hasta = ajustada ? Math.floor(arriba / paso) : Math.ceil(arriba / paso);
    const inferior = ajustada ? abajo : desde * paso;
    const superior = ajustada ? arriba : hasta * paso;
    return {
        marcas: Array.from({ length: hasta - desde + 1 }, (_, i) => (desde + i) * paso * factor),
        proporcion: (valor) => (valor / factor - inferior) / (superior - inferior),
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
    const tinta = estilo.getPropertyValue("--real").trim();
    const texto = estilo.getPropertyValue("--secundario").trim();
    const regla = estilo.getPropertyValue("--grafica-regla").trim();
    const relleno = estilo.getPropertyValue("--acento-claro").trim();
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
        const vertical = escala(presentes, { ajustada: true });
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


unidadHorizonte.addEventListener("change", () => {
    horizonte.max = 168 / Number(unidadHorizonte.value);
    if (horizonte.valueAsNumber > Number(horizonte.max)) {
        horizonte.value = unidadHorizonte.value === "24" ? "1" : "24";
    }
});

document.querySelector("#formulario-prevision").addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const seleccionado = archivo.files[0];
    if (!seleccionado) return;
    if (!document.querySelector("#modo-archivos").hidden) {
        botonCargarModelo.click();
        return;
    }
    const evaluar = !document.querySelector("#modo-entrenar").hidden;
    if (!evaluar && !horizonte.reportValidity()) return;
    if (evaluar && ventanas.hidden && !porcentajeTest.reportValidity()) return;
    const tamanos = {};
    if (evaluar && !ventanas.hidden) {
        for (const campo of ventanas.querySelectorAll("input")) {
            if (!campo.reportValidity()) return;
            if (campo.value) tamanos[campo.name] = campo.valueAsNumber;
        }
    }
    const boton = evaluar ? botonEntrenar : botonPredecir;
    const consulta = new AbortController();
    peticionPrevision = consulta;
    botonPredecir.disabled = botonEntrenar.disabled = true;
    boton.textContent = evaluar ? "Entrenando…" : "Generando…";
    resultado.hidden = true;
    enlaceResultados.hidden = true;
    panelOptimizacion.hidden = true;
    metricas.replaceChildren();
    delete estado.dataset.estado;
    estado.textContent = evaluar ? "Entrenando y evaluando el modelo…" : "Generando la previsión…";

    try {
        const respuesta = await fetch("/api/predecir", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            signal: consulta.signal,
            body: JSON.stringify({
                csv_contenido: await seleccionado.text(),
                metodo_nulos: document.querySelector("#select-nulos").value,
                nombre_modelo: document.querySelector("#select-modelo").value,
                ...(evaluar ? {
                    evaluar_modelo: true,
                    proporcion_validacion: ventanas.hidden ? porcentajeTest.valueAsNumber / 100 : 0.2,
                    columnas: [fechaEntrada.value, demandaSalida.value],
                    entradas: Number(entradas.value),
                    ventanas: tamanos,
                    optimizar_hiperparametros: optimizarHiperparametros.checked,
                } : {
                    id_modelo: selectorModelo.value === modeloDisponible ? idModelo : undefined,
                    horizonte_horas: horizonte.valueAsNumber * Number(unidadHorizonte.value),
                }),
            }),
        });
        const datos = await respuesta.json();
        if (archivo.files[0] !== seleccionado) return;
        if (!respuesta.ok) {
            estado.dataset.estado = "error";
            estado.textContent = datos.mensaje || "No se pudo generar la previsión.";
            return;
        }
        const grafica = datos.grafica_modelo;
        const curvas = evaluar ? {
            fechas: grafica.eje_x.valores,
            real: grafica.series[0].valores,
            prevista: grafica.series[1].valores,
        } : datos.series_demanda;
        const tiempos = curvas.fechas.map((fecha) => Date.parse(`${fecha}Z`));
        datosDemanda = { ...curvas, tiempos };
        datosAgrupados.clear();
        const inicio = fechaCompleta.format(tiempos[0]);
        const fin = fechaCompleta.format(tiempos.at(-1));
        document.querySelector("#titulo-resultado").textContent = evaluar ? "Evaluación del modelo" : "Resultados de previsión";
        const pasos = evaluar ? "observaciones de test" : "pasos previstos";
        detalleEjecucion.textContent = `Del ${inicio} al ${fin}. ${numero(datos.total_entrenamiento)} filas de entrenamiento y ${numero(datos.total_validacion)} ${pasos}.`;
        if (!evaluar && selectorModelo.value === modeloDisponible) {
            const origen = datos.perfil_ajustado ? "Modelo activo con ajuste semanal" : "Modelo activo";
            detalleEjecucion.textContent = `${origen} · ${numero(datos.total_entrenamiento)} filas de historial · ${numero(datos.total_validacion)} pasos previstos.`;
        }
        fichaModelo.hidden = !evaluar;
        if (evaluar) {
            idModelo = datos.id_modelo;
            modeloDisponible = datos.modelo;
            actualizarOpciones();
            mostrarFicha(grafica.ficha);
        }
        mostrarOptimizacion(datos.optimizacion);
        resultado.querySelector('[data-color="programada"]').hidden = evaluar;
        mostrarMetricas(datos.modelo, datos.metricas);
        resultado.querySelector('[data-color="referencia_semanal"]').hidden = !datos.metricas_referencia;
        if (datos.metricas_referencia) mostrarMetricas("Referencia semanal", datos.metricas_referencia);
        resultado.hidden = false;
        estado.textContent = evaluar ? datos.mensaje : "Previsión generada.";
        enlaceResultados.hidden = false;
        for (const figura of graficasDemanda) {
            figura.hidden = evaluar && figura.dataset.serieDemanda === "programada";
            figura.toggleAttribute("data-observaciones-en-puntos", evaluar);
            if (!figura.hidden) dibujarDemanda(figura);
        }
    } catch (error) {
        if (error.name !== "AbortError" && archivo.files[0] === seleccionado) {
            estado.dataset.estado = "error";
            estado.textContent = "No se pudo completar la previsión. Inténtalo de nuevo.";
        }
    } finally {
        if (peticionPrevision === consulta) {
            botonPredecir.disabled = botonEntrenar.disabled = false;
            botonPredecir.textContent = "Generar previsión";
            botonEntrenar.textContent = "Entrenar y evaluar";
        }
    }
});

function mostrarFicha({ variable, paso_temporal, metodo, hiperparametros }) {
    const parametros = Object.entries(hiperparametros).map(([clave, valor]) => `${clave} = ${valor}`).join(", ");
    const campos = [["Variable observada", variable], ["Paso temporal", paso_temporal],
        ["Método", metodo], ["Hiperparámetros", parametros]];
    fichaModelo.querySelector("dl").replaceChildren(...campos.map(([titulo, valor]) => {
        const grupo = elemento("div", "");
        grupo.append(elemento("dt", "", titulo), elemento("dd", "", valor));
        return grupo;
    }));
}

function mostrarOptimizacion(datos) {
    if (!datos) {
        panelOptimizacion.hidden = true;
        return;
    }
    const error = (clave) => formatoError.format(datos[clave]);
    const parametros = Object.entries(datos.mejores_hiperparametros)
        .map(([clave, valor]) => `${clave} = ${valor === null ? "sin límite" : valor}`)
        .join(", ");
    const mejora = datos.mejora_rmse;
    const campos = [
        ["Método", datos.metodo === "grid_search" ? "Grid Search con validación temporal" : datos.metodo],
        ["Combinaciones probadas", numero(datos.combinaciones)],
        ["Mejor configuración", parametros],
        ["RMSE medio de validación", error("rmse_validacion")],
        [`RMSE en test (sin optimizar: ${error("rmse_test_sin_optimizar")})`, error("rmse_test")],
        ["MAE en test", error("mae_test")],
        ["Mejora del RMSE", `${mejora > 0 ? "−" : "+"}${formatoError.format(Math.abs(mejora))}`],
    ];
    if (datos.incrementos) {
        campos.unshift(["RMSE medio de test", formatoError.format(datos.rmse_medio)]);
        campos.unshift(["Separación completada", datos.incrementos.length + " incrementos"]);
        datos.incrementos.forEach((tramo, indice) => {
            campos.push(["Incremento " + (indice + 1),
                tramo.entrenamiento + " entrenamiento · " + tramo.validacion + " validación · " +
                tramo.test + " test · RMSE " + formatoError.format(tramo.rmse)]);
        });
    }
    panelOptimizacion.querySelector("dl").replaceChildren(...campos.map(([titulo, valor]) => {
        const grupo = elemento("div", "");
        grupo.append(elemento("dt", "", titulo), elemento("dd", "", valor));
        return grupo;
    }));
    panelOptimizacion.querySelector(".nota-demanda").textContent = datos.justificacion;
    panelOptimizacion.hidden = false;
}

function mostrarMetricas(nombre, { MAE, RMSE, MAPE }) {
    const fila = document.createElement("tr");
    const etiqueta = elemento("th", "", nombre);
    etiqueta.scope = "row";
    fila.append(
        etiqueta,
        elemento("td", "numerica", formatoError.format(MAE)),
        elemento("td", "numerica", formatoError.format(RMSE)),
        elemento("td", "numerica", MAPE == null ? "No disponible" : `${formatoError.format(MAPE)} %`),
    );
    const cabeceras = metricas.closest("table").tHead.rows[0].cells;
    for (const celda of fila.querySelectorAll("td")) {
        celda.dataset.metrica = cabeceras[celda.cellIndex].textContent;
    }
    metricas.appendChild(fila);
}

for (const grafica of graficasDemanda) {
    grafica.querySelector("select").addEventListener("change", () => dibujarDemanda(grafica));
}

new ResizeObserver(() => {
    if (!resultado.hidden) graficasDemanda.forEach(dibujarDemanda);
}).observe(resultado);

function agruparDemanda(granularidad) {
    if (granularidad === "original") return datosDemanda;
    if (datosAgrupados.has(granularidad)) return datosAgrupados.get(granularidad);

    const nombres = Object.keys(serieDemanda).filter((nombre) => nombre in datosDemanda);
    const intervalos = { hora: 3_600_000, dia: 86_400_000 };
    const grupos = new Map();
    datosDemanda.tiempos.forEach((tiempo, i) => {
        let inicio;
        if (granularidad === "mes") {
            const fecha = new Date(tiempo);
            inicio = Date.UTC(fecha.getUTCFullYear(), fecha.getUTCMonth());
        } else {
            const intervalo = intervalos[granularidad];
            inicio = Math.floor(tiempo / intervalo) * intervalo;
        }
        if (!grupos.has(inicio)) grupos.set(inicio, nombres.map(() => ({ total: 0, cantidad: 0 })));
        grupos.get(inicio).forEach((grupo, indice) => {
            const valor = datosDemanda[nombres[indice]][i];
            if (valor === null) return;
            grupo.total += valor;
            grupo.cantidad += 1;
        });
    });

    const agrupadas = { tiempos: [...grupos.keys()] };
    for (const nombre of nombres) agrupadas[nombre] = [];
    for (const gruposSeries of grupos.values()) {
        gruposSeries.forEach(({ total, cantidad }, indice) => {
            agrupadas[nombres[indice]].push(cantidad ? total / cantidad : null);
        });
    }
    datosAgrupados.set(granularidad, agrupadas);
    return agrupadas;
}

function dibujarDemanda(grafica) {
    if (grafica.hidden) return;
    const serie = grafica.dataset.serieDemanda;
    const nombres = serie === "comparativa"
        ? Object.keys(serieDemanda).filter((nombre) => nombre in datosDemanda)
        : [serie];
    const granularidad = grafica.querySelector("select").value;
    const datos = agruparDemanda(granularidad);
    const { tiempos } = datos;
    const canvas = grafica.querySelector("canvas");
    const { clientWidth: ancho, clientHeight: alto } = canvas;
    if (!ancho || !alto) return;

    const ctx = canvas.getContext("2d");
    const estilo = getComputedStyle(canvas);
    const texto = estilo.getPropertyValue("--secundario").trim();
    const dpr = devicePixelRatio || 1;
    canvas.width = Math.round(ancho * dpr);
    canvas.height = Math.round(alto * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.font = `12px ${estilo.getPropertyValue("--sans")}`;

    let minimo = Infinity;
    let maximo = -Infinity;
    for (const nombre of nombres) {
        for (const valor of datos[nombre]) {
            if (valor === null) continue;
            minimo = Math.min(minimo, valor);
            maximo = Math.max(maximo, valor);
        }
    }

    const escalaY = escala([minimo, maximo], { ajustada: true });
    const anchoEtiquetas = Math.max(...escalaY.marcas.map((valor) => ctx.measureText(numero(valor)).width));
    const izquierda = Math.ceil(anchoEtiquetas) + 10;
    const derecha = ancho - 12;
    const arriba = 9;
    const abajo = alto - 27;
    const inicio = tiempos[0];
    const amplitud = tiempos.at(-1) - inicio;
    const x = (tiempo) => amplitud
        ? izquierda + (tiempo - inicio) / amplitud * (derecha - izquierda)
        : (izquierda + derecha) / 2;
    const y = (valor) => abajo - escalaY.proporcion(valor) * (abajo - arriba);
    ctx.fillStyle = texto;
    ctx.strokeStyle = estilo.getPropertyValue("--grafica-regla").trim();
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    for (const valor of escalaY.marcas) {
        const posicion = y(valor);
        trazo(ctx, izquierda, posicion, derecha, posicion);
        ctx.fillText(numero(valor), izquierda - 5, posicion);
    }

    for (const nombre of nombres) {
        const valores = datos[nombre];
        const color = estilo.getPropertyValue(serieDemanda[nombre]).trim();
        if (nombre === "real" && grafica.hasAttribute("data-observaciones-en-puntos")) {
            valores.forEach((valor, i) => {
                if (valor !== null) circulo(ctx, x(tiempos[i]), y(valor), 2, color);
            });
            continue;
        }
        ctx.strokeStyle = color;
        ctx.lineWidth = 1.65;
        ctx.setLineDash({ prevista: [5, 3], referencia_semanal: [2, 4] }[nombre] ?? []);
        ctx.beginPath();
        valores.forEach((valor, i) => {
            if (valor === null) return;
            if (i === 0 || valores[i - 1] === null) ctx.moveTo(x(tiempos[i]), y(valor));
            else ctx.lineTo(x(tiempos[i]), y(valor));
        });
        ctx.stroke();
        valores.forEach((valor, i) => {
            if (valor !== null && valores[i - 1] == null && valores[i + 1] == null) {
                circulo(ctx, x(tiempos[i]), y(valor), 2.5, color);
            }
        });
    }

    ctx.fillStyle = texto;
    ctx.textBaseline = "top";
    const mismoDia = Math.floor(inicio / 86_400_000) === Math.floor(tiempos.at(-1) / 86_400_000);
    const formateador = { mes: fechaMes, dia: soloDia }[granularidad] ?? (mismoDia ? soloHora : fechaCorta);
    const espacioEtiqueta = ctx.measureText(formateador.format(tiempos[0])).width + 26;
    const cantidad = Math.min(tiempos.length, Math.max(1, Math.floor((derecha - izquierda) / espacioEtiqueta)));
    for (let i = 0; i < cantidad; i += 1) {
        const indice = cantidad === 1 ? 0 : Math.round(i * (tiempos.length - 1) / (cantidad - 1));
        ctx.textAlign = cantidad === 1 ? "center" : i === 0 ? "left" : i === cantidad - 1 ? "right" : "center";
        ctx.fillText(formateador.format(tiempos[indice]), x(tiempos[indice]), abajo + 7);
    }

    const cantidadFormateada = numero(tiempos.length);
    const plural = tiempos.length === 1 ? "" : "s";
    grafica.querySelector(".nota-demanda").textContent = granularidad === "original"
        ? `${cantidadFormateada} paso${plural} del CSV`
        : `Media por ${granularidad === "dia" ? "día" : granularidad} (${cantidadFormateada} intervalo${plural})`;
}

const archivoModelo = document.querySelector("#nombre-archivo");
const listaModelos = document.querySelector("#archivos-modelo");

async function actualizarArchivos() {
    try {
        const respuesta = await fetch("/api/modelos");
        const datos = await respuesta.json();
        listaModelos.replaceChildren(...datos.modelos.map(nombre => new Option(nombre, nombre)));
    } catch {
        estado.textContent = "No se pudo consultar la lista de modelos.";
    }
}

archivoModelo.addEventListener("focus", actualizarArchivos);

function leerNombreModelo() {
    const nombre = archivoModelo.value.trim();
    if (!nombre) {
        estado.textContent = "Escribe o selecciona un nombre de archivo.";
        archivoModelo.focus();
        return "";
    }
    return nombre.endsWith(".joblib") ? nombre : nombre + ".joblib";
}

botonGuardarModelo.addEventListener("click", async () => {
    const nombre = leerNombreModelo();
    if (!nombre) return;
    delete estado.dataset.estado;
    estado.textContent = "Guardando modelo…";
    try {
        const respuesta = await fetch("/api/modelos/guardar", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ nombre_archivo: nombre, id_modelo: idModelo }),
        });
        const datos = await respuesta.json();
        if (!respuesta.ok) estado.dataset.estado = "error";
        estado.textContent = datos.mensaje || "No se pudo guardar el modelo.";
    } catch {
        estado.dataset.estado = "error";
        estado.textContent = "Error de conexión al guardar el modelo.";
    }
});

botonCargarModelo?.addEventListener("click", async () => {
    try {
        const nombre = leerNombreModelo();
        if (!nombre) return;

        delete estado.dataset.estado;
        estado.textContent = "Cargando modelo…";
        const respuesta = await fetch("/api/modelos/cargar", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ nombre_archivo: nombre }),
        });
        const datos = await respuesta.json();
        if (!respuesta.ok) {
            estado.dataset.estado = "error";
            estado.textContent = datos.mensaje || "No se pudo cargar el modelo.";
            return;
        }
        idModelo = datos.id_modelo;
        modeloDisponible = selectorModelo.value = datos.nombre_modelo;
        entradas.value = datos.entradas;
        actualizarOpciones();
        panelOptimizacion.hidden = true;
        document.querySelector("#titulo-resultado").textContent = "Modelo recuperado";
        detalleEjecucion.textContent = datos.archivo;
        resultado.querySelectorAll("figure").forEach(figura => figura.hidden = true);
        const meta = datos.metadatos;
        fichaModelo.hidden = false;
        mostrarFicha({
            variable: meta.variable_observada,
            paso_temporal: meta.paso_temporal,
            metodo: datos.nombre_modelo,
            hiperparametros: meta.hiperparametros || {},
        });
        if (meta.metricas) {
            metricas.replaceChildren();
            mostrarMetricas(datos.nombre_modelo, meta.metricas);
        }
        resultado.hidden = false;
        enlaceResultados.hidden = false;
        estado.textContent = datos.mensaje;
    } catch {
        estado.dataset.estado = "error";
        estado.textContent = "Error de conexión al cargar el modelo.";
    }
});