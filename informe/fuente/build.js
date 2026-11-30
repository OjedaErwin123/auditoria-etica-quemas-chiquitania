const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, HeadingLevel, LevelFormat, Header, Footer, PageNumber, BorderStyle, PageBreak,
  TableOfContents, VerticalAlign,
} = require("docx");

const DATA = JSON.parse(fs.readFileSync("datos.json", "utf8"));
const FIG = "../../figuras/";
const W = 9404; // ancho útil (Carta, márgenes 2.5 cm)
const BODY = "Times New Roman";
const HEAD = "Arial";

// ---------- helpers ----------
function sub(text, fmt) {
  const out = [];
  for (const q of text.split(/(Δ_EO)/g).filter(Boolean)) {
    if (q === "Δ_EO") { out.push(new TextRun({ ...fmt, text: "Δ" })); out.push(new TextRun({ ...fmt, text: "EO", subScript: true })); }
    else out.push(new TextRun({ ...fmt, text: q }));
  }
  return out;
}
function runs(text, base = {}) {
  const out = [];
  const parts = text.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g).filter(Boolean);
  for (const p of parts) {
    if (p.startsWith("**")) out.push(...sub(p.slice(2, -2), { ...base, bold: true }));
    else if (p.startsWith("*")) out.push(...sub(p.slice(1, -1), { ...base, italics: true }));
    else out.push(...sub(p, base));
  }
  return out;
}
const P = (t, o = {}) => new Paragraph({ children: runs(t, o.run || {}), alignment: o.align ?? AlignmentType.JUSTIFIED,
  spacing: { after: o.after ?? 120, line: 276 }, indent: o.indent, keepNext: o.keepNext });
const H1 = (t, nueva = true) => new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: nueva, children: [new TextRun(t)] });
const H2N = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, pageBreakBefore: true, children: [new TextRun(t)] });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const H3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(t)] });
const B = (t, lvl = 0) => new Paragraph({ numbering: { reference: "bul", level: lvl }, children: runs(t),
  alignment: AlignmentType.JUSTIFIED, spacing: { after: 60, line: 276 } });
const N = (t, ref = "num") => new Paragraph({ numbering: { reference: ref, level: 0 }, children: runs(t),
  alignment: AlignmentType.JUSTIFIED, spacing: { after: 60, line: 276 } });
function eqRuns(t) {
  const f = { italics: true, font: "Cambria Math", size: 22 };
  return t.split(/(_\{[^}]+\}|_[A-Za-z0-9]+)/g).filter(Boolean).map((p) =>
    p.startsWith("_") ? new TextRun({ ...f, text: p.replace(/^_\{?|\}$/g, ""), subScript: true }) : new TextRun({ ...f, text: p }));
}
const EQ = (t, tag) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 80, after: 120 },
  children: [...eqRuns(t),
    ...(tag ? [new TextRun({ text: `\t(${tag})`, font: BODY })] : [])],
  tabStops: [{ type: "right", position: W }] });
const BR = () => new Paragraph({ children: [new PageBreak()] });

let nFig = 0, nTab = 0;
function pngSize(path) { const b = fs.readFileSync(path); return [b.readUInt32BE(16), b.readUInt32BE(20)]; }
function FIGURE(file, caption, widthFrac = 1) {
  nFig++;
  const [w, h] = pngSize(FIG + file);
  const wpx = Math.round(627 * widthFrac);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 60 },
      children: [new ImageRun({ type: "png", data: fs.readFileSync(FIG + file),
        transformation: { width: wpx, height: Math.round(wpx * h / w) },
        altText: { title: `Figura ${nFig}`, description: caption, name: `fig${nFig}` } })] }),
    new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 200 },
      children: [new TextRun({ text: `Figura ${nFig}. `, bold: true, size: 19, font: BODY }), ...runs(caption, { size: 19 })] }),
  ];
}
const border = { style: BorderStyle.SINGLE, size: 4, color: "8A8A8A" };
const borders = { top: border, bottom: border, left: border, right: border };
function TABLE(caption, headers, rows, widths, opts = {}) {
  nTab++;
  const sum = widths.reduce((a, b) => a + b, 0);
  const ws = widths.map((x) => Math.round(x * W / sum));
  ws[ws.length - 1] += W - ws.reduce((a, b) => a + b, 0);
  const keep = rows.length <= 20;
  const cell = (t, i, head, shade, last) => new TableCell({
    borders, width: { size: ws[i], type: WidthType.DXA }, verticalAlign: VerticalAlign.CENTER,
    shading: head ? { fill: "E7E6E6", type: ShadingType.CLEAR, color: "auto" } : shade ? { fill: "F2F2F2", type: ShadingType.CLEAR, color: "auto" } : undefined,
    margins: opts.tight ? { top: 20, bottom: 20, left: 70, right: 70 } : { top: 50, bottom: 50, left: 90, right: 90 },
    children: [new Paragraph({ keepNext: keep && !last, alignment: (i === 0 || opts.leftAll) ? AlignmentType.LEFT : AlignmentType.CENTER,
      children: runs(String(t), { size: opts.size ?? 18, bold: head, font: BODY }) })],
  });
  return [
    new Paragraph({ keepNext: true, spacing: { before: 160, after: 80 },
      children: [new TextRun({ text: `Tabla ${nTab}. `, bold: true, size: 19, font: BODY }), ...runs(caption, { size: 19 })] }),
    new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: ws,
      rows: [new TableRow({ tableHeader: true, children: headers.map((h, i) => cell(h, i, true)) }),
        ...rows.map((r, j) => new TableRow({ cantSplit: true, children: r.slice(0, headers.length).map((c, i) => cell(c, i, false, opts.shade && opts.shade(r), j === rows.length - 1)) }))] }),
    new Paragraph({ spacing: { after: 120 }, children: opts.note ? runs(opts.note, { size: 17 }) : [] }),
  ];
}

// ---------- contenido ----------
const C = [];
const add = (...x) => x.flat().forEach((e) => C.push(e));

// Portada / cabecera del artículo
add(
  new Paragraph({ heading: HeadingLevel.TITLE, alignment: AlignmentType.CENTER, children: [new TextRun(
    "Quién queda fuera del radar: auditoría ética de un sistema hipotético de alerta de quemas basado en MODIS y su sesgo de detección según el tamaño del fuego en la Chiquitanía boliviana (2019)")] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 40 },
    children: [new TextRun({ text: "Erwin Alejandro Ojeda Justiniano", bold: true, size: 23, font: BODY })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 40 },
    children: [new TextRun({ text: "Ingeniería en Inteligencia Artificial · Universidad Católica Boliviana “San Pablo”, Santa Cruz de la Sierra, Bolivia", italics: true, size: 20, font: BODY })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 240 },
    children: [new TextRun({ text: "Noviembre de 2026", size: 20, font: BODY })] }),
);

// Resumen
add(
  H1("Resumen", false),
  P("Los sistemas de monitoreo satelital de incendios se usan cada vez más para decidir dónde inspeccionar, a quién sancionar y hacia dónde dirigir recursos de combate al fuego. Este trabajo audita un sistema hipotético de alerta de quemas (SAQ-M) que emite alertas a partir de las detecciones de fuego activo del sensor MODIS (satélite Aqua, ~1 km de resolución), tomando como referencia las detecciones de VIIRS S-NPP (375 m), que pasa a una hora similar. Con 40 641 detecciones MODIS y 203 334 píxeles VIIRS descargados de NASA FIRMS para la Chiquitanía boliviana entre julio y octubre de 2019, se construyeron 46 487 eventos de fuego por pasada, de los cuales 33 615 fueron observables por ambos sensores. Se midió la equidad con el criterio de igualdad de oportunidades (tasa de verdaderos positivos, TPR, por cuartil de potencia radiativa del fuego, FRP), con intervalos de confianza por bootstrap por bloques diarios, control por geometría del sensor y un análisis de sensibilidad de 18 configuraciones fijado de antemano."),
  P("El sistema detecta el **4.0 %** de los fuegos del cuartil de menor intensidad frente al **61.7 %** del cuartil de mayor intensidad (Δ_EO = 0.577; IC 95 % [0.518; 0.631]). El resultado se mantiene en las 18 configuraciones, dentro de cada estrato de tamaño de píxel, de día y de noche, y en el peor caso del supuesto de observabilidad (Δ_EO = 0.419, razón Q4/Q1 = 15.4). Un modelo logístico explica el comportamiento: multiplicar la FRP por 10 multiplica las odds de detección por 11.2, y en las mejores condiciones el sistema necesita 14.6 MW para detectar un fuego con probabilidad 0.5, umbral que no alcanza el 66.4 % de los fuegos. Una corrección por ponderación inversa de la probabilidad reduce en 75 % la distorsión que el sistema introduciría en la asignación de recursos. Se concluye que el SAQ-M **no debe desplegarse como mecanismo de sanción automática** y que solo es aceptable como herramienta de priorización bajo cinco condiciones de gobernanza, supervisión humana y corrección estadística."),
  P("**Palabras clave:** auditoría algorítmica; equidad; igualdad de oportunidades; teledetección; incendios forestales; MODIS; VIIRS; Chiquitanía.", { after: 200 }),
  H1("Abstract"),
  P("Satellite fire monitoring increasingly informs where to inspect, whom to sanction and where to send firefighting resources. We audit a hypothetical burn-alert system (SAQ-M) driven by MODIS Aqua active-fire detections (~1 km), using near-simultaneous VIIRS S-NPP detections (375 m) as reference. Using NASA FIRMS data for the Bolivian Chiquitanía (July–October 2019), we built 46,487 per-overpass fire events (33,615 observable by both sensors) and measured equal opportunity across fire radiative power (FRP) quartiles with day-block bootstrap intervals, sensor-geometry stratification and a pre-specified 18-configuration sensitivity analysis. The system detects 4.0% of the lowest-intensity fires versus 61.7% of the highest (Δ_EO = 0.577, 95% CI [0.518, 0.631]); the finding is robust across all configurations, geometry strata, day and night, and a worst-case observability bound. A logistic model shows that a tenfold FRP increase multiplies the odds of detection by 11.2; under ideal conditions the 50% detection threshold is 14.6 MW, above the FRP of 66.4% of fires. Inverse-probability weighting reduces resource-allocation distortion by 75%. We conclude the system must not be deployed for automated sanctioning and is acceptable only as a prioritization aid under five governance conditions."),
  P("**Keywords:** algorithmic audit; fairness; equal opportunity; remote sensing; wildfires; MODIS; VIIRS; Chiquitanía.", { after: 200 }),
);

// 1. Introducción
add(
  H1("1. Introducción"),
  P("En 2019 Bolivia vivió una de sus peores temporadas de fuego: según el sistema de monitoreo de la Fundación Amigos de la Naturaleza, se quemaron aproximadamente 6.4 millones de hectáreas de vegetación en el país (FAN, 2019), con el Bosque Seco Chiquitano como el ecosistema más afectado. La temporada coincidió con el Decreto Supremo N.º 3973, que el 9 de julio de 2019 autorizó en Santa Cruz y Beni el desmonte y la quema «controlada» para actividades agropecuarias en tierras privadas y comunitarias (DS 3973, 2019), y que fue abrogado en septiembre de 2020 (DS 4333, 2020). La Fundación Tierra (2019) estimó además que el 52.7 % de los más de 3.6 millones de hectáreas quemadas en la Chiquitanía correspondía a tierras fiscales, lo que vincula la distribución del fuego con la estructura de tenencia de la tierra."),
  P("En ese contexto es natural proponer un sistema automático que detecte quemas desde el espacio y genere alertas para inspección y sanción. Los productos de fuego activo de la NASA son públicos, gratuitos y cubren todo el territorio varias veces al día. Pero un sistema así no es neutral: su capacidad de «ver» un fuego depende del tamaño y la intensidad de ese fuego, de la geometría de observación y de la hora. Si esa capacidad se distribuye de forma desigual entre tipos de fuego y estos se asocian a tipos de actor, el sistema reparte de forma desigual la vigilancia, la sanción y la ayuda."),
  P("Este artículo presenta una auditoría ética externa de un sistema hipotético de este tipo, el **Sistema de Alerta de Quemas basado en MODIS (SAQ-M)**. A diferencia de una evaluación puramente normativa, la auditoría mide empíricamente el comportamiento del sistema con datos reales y somete cada decisión metodológica a análisis de sensibilidad. Las preguntas que guían el trabajo son:"),
  N("**PI1.** ¿Detecta el sistema por igual los fuegos de distinta intensidad?", "pi"),
  N("**PI2.** ¿La diferencia observada se explica por factores ajenos al tamaño del fuego (geometría del sensor, hora, desfase entre satélites, decisiones del analista)?", "pi"),
  N("**PI3.** ¿Qué riesgos éticos (privacidad, explicabilidad, supervisión, seguridad, responsabilidad e impacto social) genera desplegar el sistema?", "pi"),
  N("**PI4.** ¿Existe una mitigación medible y, en consecuencia, debería desplegarse el sistema?", "pi"),
  P("Las contribuciones son: (i) una formulación del sesgo de detección satelital como problema de igualdad de oportunidades; (ii) un instrumento de auditoría reproducible, validado con datos sintéticos de sesgo conocido; (iii) evidencia empírica robusta del sesgo con datos de 2019; (iv) un modelo explicativo con un umbral de detección interpretable; y (v) una mitigación cuantificada con validación cruzada. El artículo se organiza así: la sección 2 presenta el marco teórico; la 3 describe el sistema; la 4, los actores y datos; la 5, la metodología; la 6, los resultados; la 7 discute cada dimensión ética; la 8 propone las mitigaciones; y la 9 concluye sobre el despliegue. El Anexo G relaciona cada sección con los criterios de la rúbrica de evaluación."),
);

// 2. Marco teórico
add(
  H1("2. Marco teórico y trabajos relacionados"),
  H2("2.1. Detección satelital de fuegos activos"),
  P("Los algoritmos de fuego activo identifican píxeles cuya radiancia en el infrarrojo medio supera a la de su entorno. El producto MODIS Colección 6 (Giglio et al., 2016) opera con píxeles de ~1 km en el nadir que crecen hacia los bordes de la franja de barrido; sus propios autores reportan que la variabilidad observada en la probabilidad de detección está fuertemente determinada por diferencias regionales en el tamaño de los fuegos. El producto VIIRS de 375 m (Schroeder et al., 2014) responde mejor a fuegos pequeños gracias a su mayor resolución. Ambos productos estiman la **potencia radiativa del fuego (FRP)** en megavatios, una magnitud física aditiva vinculada a la tasa de combustión de biomasa (Wooster et al., 2005)."),
  H2("2.2. Equidad algorítmica"),
  P("Sea Y la condición real (hay fuego), Ŷ la salida del sistema (alerta) y G un atributo de grupo. La literatura distingue criterios incompatibles entre sí: paridad demográfica, igualdad de oportunidades —igual tasa de verdaderos positivos entre grupos— (Hardt et al., 2016) y calibración. Kleinberg et al. (2017) y Chouldechova (2017) demostraron que, cuando las tasas base difieren entre grupos, no pueden satisfacerse a la vez la calibración y la igualdad de tasas de error. Por eso una auditoría debe justificar qué criterio corresponde al uso del sistema (Barocas et al., 2023). Suresh y Guttag (2021) clasifican las fuentes de daño a lo largo del ciclo de vida de un sistema; aquí resulta central el **sesgo de medición**, en el que el instrumento mide peor a un grupo que a otro."),
  H2("2.3. Auditoría algorítmica"),
  P("La auditoría externa con datos públicos tiene precedentes influyentes, como la evaluación de clasificadores comerciales de género por Buolamwini y Gebru (2018). Raji et al. (2020) proponen un marco de auditoría de extremo a extremo, y Mitchell et al. (2019) proponen fichas de modelo (*model cards*) que documentan el desempeño desagregado por grupo. Este trabajo adopta esa lógica: medir desagregadamente, documentar supuestos y verificar la robustez."),
  H2("2.4. Marco normativo"),
  P("La Recomendación de la UNESCO sobre la ética de la IA (2021) exige proporcionalidad, supervisión humana, transparencia y equidad. En Bolivia, la Constitución reconoce la acción de protección de privacidad (art. 130), pero el país no cuenta con una ley integral de protección de datos personales; la AGETIC elaboró en 2024 un anteproyecto que, según las fuentes consultadas, sigue pendiente (AGETIC, 2024). La Cámara de Senadores aprobó además el proyecto de ley 178/2024-2025 de promoción, gestión y uso de la IA (DPL News, s. f.). El marco sobre quemas (DS 3973 y su abrogación) muestra que la regulación del fuego en la región es políticamente disputada, lo que eleva el riesgo de que un sistema automático se use como instrumento de esa disputa."),
);

// 3. Sistema
add(
  H1("3. Descripción del sistema y objetivo"),
  H2("3.1. El sistema auditado: SAQ-M"),
  P("El SAQ-M es un sistema hipotético, pero técnicamente realista, que podría operar una autoridad forestal o una gobernación. Su flujo es el siguiente:"),
  N("**Ingesta:** recibe cada pasada del satélite Aqua las detecciones de fuego activo MODIS publicadas por NASA FIRMS.", "flujo"),
  N("**Clasificación:** cada detección dentro del territorio vigilado se convierte en una alerta georreferenciada.", "flujo"),
  N("**Cruce:** la alerta se cruza con el catastro y los permisos de quema para identificar el predio y su titular.", "flujo"),
  N("**Decisión:** la alerta dispara (a) una inspección o un proceso sancionatorio y (b) la priorización de brigadas y recursos de combate.", "flujo"),
  P("Aunque el núcleo detector no es un modelo entrenado por el operador, el SAQ-M es un sistema de inteligencia artificial en el sentido de la UNESCO (2021): un sistema automatizado que procesa datos para producir salidas —alertas— que influyen en decisiones sobre personas. Su componente de clasificación es un algoritmo de umbral contextual sobre imágenes de infrarrojo (Giglio et al., 2016)."),
  H2("3.2. Objetivo del sistema y objetivo de la auditoría"),
  P("**Objetivo declarado del sistema:** reducir las quemas ilegales y la superficie quemada mediante la detección temprana y la disuasión. **Objetivo de la auditoría:** determinar si el sistema distribuye su capacidad de detección de forma equitativa entre tipos de fuego, identificar los riesgos éticos de su despliegue y emitir una recomendación fundada sobre si debería desplegarse y en qué condiciones."),
  H2("3.3. Nivel de riesgo"),
  P("El sistema interviene en decisiones sancionatorias y en la asignación de recursos de emergencia, afecta derechos de propiedad y medios de vida de comunidades rurales e indígenas, y opera sobre un territorio con conflictos de tenencia documentados (Fundación Tierra, 2019). Por la magnitud del daño potencial y la asimetría de poder entre el operador y las personas afectadas, se clasifica como **sistema de alto riesgo**, lo que justifica una auditoría con evidencia cuantitativa y no solo declarativa."),
);

// 4. Stakeholders y datos
add(
  H1("4. Partes interesadas y datos utilizados"),
  H2("4.1. Partes interesadas"),
  TABLE("Mapa de partes interesadas del SAQ-M.",
    ["Actor", "Interés principal", "Cómo lo afecta el sistema", "Poder sobre el sistema"],
    [
      ["Pequeños productores y comunidades campesinas", "Habilitar parcelas mediante chaqueo; no ser sancionados injustamente", "Sus quemas, pequeñas, se detectan poco: menos sanción, pero también menos protección cuando el fuego escapa", "Bajo"],
      ["Comunidades y territorios indígenas", "Proteger su territorio y sus medios de vida", "Incendios iniciados por terceros en su territorio pueden quedar sin detectar al inicio; riesgo de atribución errónea", "Bajo"],
      ["Agroindustria y grandes propietarios", "Expandir la frontera agrícola con seguridad jurídica", "Sus quemas grandes se detectan más: mayor exposición a la sanción", "Alto"],
      ["Autoridad forestal y de tierras (operador)", "Hacer cumplir la norma con recursos limitados", "Depende del sistema para priorizar; hereda sus sesgos", "Alto"],
      ["Brigadas y bomberos", "Llegar a tiempo a los fuegos", "Reciben una imagen sesgada de dónde está el fuego", "Medio"],
      ["Gobiernos municipales y departamental", "Gestión de riesgos y reportes", "Sus estadísticas oficiales heredan la subdetección", "Medio"],
      ["NASA / FIRMS (proveedor)", "Datos científicos abiertos", "Sus productos se usan para fines no previstos", "Alto (técnico)"],
      ["Sociedad civil y academia (FAN, Fundación Tierra)", "Transparencia y conservación", "Pueden auditar si los datos y criterios son públicos", "Medio"],
      ["Ecosistema y fauna del Bosque Seco Chiquitano", "—", "Los fuegos pequeños no detectados pueden crecer y unirse", "Ninguno"],
    ], [2.2, 2.2, 3.2, 1.2], { size: 16, tight: true }),
  H2("4.2. Datos utilizados"),
  P("Todos los datos provienen del Sistema de Información sobre Incendios para la Gestión de Recursos (FIRMS) de la NASA, obtenidos mediante su API de área en bloques de cinco días (NASA FIRMS, 2026). Se usó la versión de procesamiento estándar (SP), de calidad científica. La zona de estudio es un rectángulo provisional de la Chiquitanía (19.0°–15.0° S, 62.5°–58.0° O) y el periodo, del 1 de julio al 31 de octubre de 2019."),
  TABLE("Fuentes de datos y su función en la auditoría.",
    ["Fuente", "Resolución", "Registros", "Función"],
    [
      ["MODIS C6.1, Aqua (MODIS_SP)", "~1 km en nadir", "40 641 (23 413 Aqua, 17 228 Terra)", "Salida del sistema auditado (Ŷ)"],
      ["VIIRS S-NPP 375 m (VIIRS_SNPP_SP)", "375 m en nadir", "203 334", "Referencia (Y)"],
      ["Campo FRP (ambos productos)", "MW por píxel", "—", "Atributo de grupo G₁"],
      ["Campos scan y track", "km", "—", "Geometría del píxel (control)"],
      ["Campo daynight", "D / N", "—", "Estratificación día/noche"],
      ["Datos sintéticos (generador propio)", "—", "3 262 fuegos", "Validación del instrumento"],
    ], [2.8, 1.6, 2.6, 2.4]),
  P("Tras los filtros (solo Aqua y S-NPP, zona, periodo, fuegos de vegetación con type = 0 y exclusión de píxeles VIIRS de baja confianza) quedaron 23 359 detecciones MODIS Aqua en 226 pasadas y 190 464 píxeles VIIRS en 302 pasadas. Los datos no contienen información personal directa, pero sí coordenadas y horas que, cruzadas con el catastro, identifican predios y titulares (sección 7.2)."),
);

// 5. Metodología
add(
  H1("5. Metodología"),
  ...FIGURE("fig1_pipeline.png", "Flujo del instrumento de auditoría. Azul: obtención y preparación de datos; verde: construcción de la referencia Y y de la salida Ŷ; naranja: inferencia y robustez."),
  H2("5.1. Formulación"),
  P("La unidad de análisis es el **evento de fuego por pasada**: un conjunto de píxeles VIIRS conectados espacialmente en una misma pasada. Para cada evento, Y = 1 por construcción (VIIRS lo observó) y Ŷ = 1 si MODIS Aqua lo detectó en la pasada pareada. Se escogió el evento y no el píxel porque una sola detección basta para disparar la alerta: la pregunta relevante es si el sistema se entera de que el fuego existe, no qué fracción de su área ve. El atributo de grupo principal G₁ es el cuartil de FRP del evento. La métrica principal es la igualdad de oportunidades:"),
  EQ("TPR_g = P( Ŷ = 1 | Y = 1, G = g )", "1"),
  EQ("Δ_EO = max_g TPR_g − min_g TPR_g", "2"),
  P("Como Y = 1 para todos los eventos, la paridad demográfica y la calibración no tienen sentido aquí: el único error medible es el falso negativo. Este criterio coincide además con el daño relevante: un fuego real que el sistema no ve. La FRP del evento se calcula como la suma de la FRP de sus píxeles, lo que tiene sentido físico porque la potencia es aditiva:"),
  EQ("FRP_evento = Σ_{i ∈ evento} FRP_i", "3"),
  H2("5.2. Pasadas y pareo temporal"),
  P("FIRMS no publica un identificador de órbita, así que las pasadas se reconstruyen: dentro de una pasada las detecciones distan segundos o minutos, y entre pasadas consecutivas del mismo satélite hay ~100 minutos. Un hueco mayor a 20 minutos separa pasadas. Se excluyó Terra porque pasa a media mañana, mientras Aqua y S-NPP pasan a primera hora de la tarde; compararlos produciría falsos negativos por la evolución del fuego. Cada pasada VIIRS se parea con la pasada Aqua más cercana si |Δt| ≤ 50 minutos."),
  H2("5.3. Formación de eventos"),
  P("Dentro de cada pasada se aplicó DBSCAN (Ester et al., 1996) con métrica haversine, min_samples = 1 (todo píxel pertenece a algún evento) y radio eps = 0.75 km en la configuración base, del orden de la adyacencia entre píxeles VIIRS."),
  H2("5.4. Construcción de Ŷ: solapamiento de huellas"),
  P("Cada detección representa un rectángulo en el terreno de dimensiones scan × track, no un punto. Las diferencias de coordenadas se convierten a kilómetros con una aproximación equirrectangular local, válida a la escala de pocos kilómetros:"),
  EQ("Δx = R · cos(φ̄) · Δλ ,   Δy = R · Δφ", "4"),
  P("donde R = 6371.0088 km y φ̄ es la latitud media del par. En Santa Cruz (φ ≈ −17°) un grado de longitud mide ~106 km y no 111 km. Un evento se considera detectado si algún píxel MODIS se solapa con algún píxel VIIRS del evento según la regla del rectángulo (configuración base), donde s y t son scan y track de cada sensor y ε = 0.1 km es la tolerancia por error de geolocalización:"),
  EQ("|Δx| ≤ k·(s_M + s_V)/2 + ε   y   |Δy| ≤ k·(t_M + t_V)/2 + ε", "5"),
  P("La regla alternativa del círculo usa la suma de las semidiagonales, ½√(s² + t²), de ambos píxeles. El multiplicador k (0.75; 1.0; 1.5) se somete a sensibilidad."),
  H2("5.5. Observabilidad y geometría"),
  P("FIRMS publica detecciones, no la huella de la franja de cada pasada, así que no puede distinguirse entre «MODIS pasó y no vio nada» y «MODIS no cubrió la zona». Se adopta el supuesto A3: un evento es observable si en la pasada pareada existe al menos una detección MODIS a ≤ 150 km de su centroide. El tamaño del píxel MODIS en el lugar del evento no se observa cuando MODIS no detecta; se estima con el scan de la detección MODIS más cercana de la misma pasada y se usa como variable de control."),
  H2("5.6. Inferencia"),
  P("Los eventos de un mismo día comparten nubosidad, humo y geometría orbital, así que no son independientes. Una prueba clásica de diferencia de proporciones subestimaría la varianza y produciría sesgos espurios. Se usó un **bootstrap por bloques** (Künsch, 1989) con 1000 réplicas, remuestreando días completos (110 bloques), para obtener intervalos al 95 % de cada TPR y de Δ_EO."),
  H2("5.7. Análisis de sensibilidad con criterio fijado de antemano"),
  P("Se evaluaron 18 configuraciones (2 reglas de solapamiento × 3 valores de k × 3 valores de eps). Antes de ver los resultados se fijó el criterio de robustez: (a) el orden de los grupos según su TPR coincide con el de la configuración base y (b) el IC 95 % de Δ_EO excluye el cero. Fijar el criterio de antemano evita ajustar la interpretación a los resultados."),
  H2("5.8. Validación del instrumento"),
  P("Antes de usar datos reales, el instrumento se probó con datos sintéticos en formato FIRMS generados con un sesgo conocido, P(detección) = σ(−1.2 + 1.4·log₁₀FRP − 0.55·(scan − 1)). El instrumento recuperó el orden y el signo del sesgo, pero lo subestimó (Δ_EO medido 0.363 frente a 0.403 verdadero; Anexo D). La causa identificada es la fragmentación: fragmentos pequeños de fuegos grandes heredan su detección e inflan la TPR de los grupos de baja FRP. En consecuencia, **el instrumento es conservador**: si detecta sesgo, el sesgo real probablemente es mayor."),
  H2("5.9. Diagnósticos y modelo explicativo"),
  P("Se evaluaron tres amenazas a la validez: el supuesto A3 (con una cota de peor caso que trata todos los eventos excluidos como no detectados), el desfase temporal entre satélites y la confusión día/noche. Se ajustó además un modelo logístico con errores estándar agrupados por día:"),
  EQ("logit P(Ŷ = 1) = β₀ + β₁·log₁₀(FRP) + β₂·scan_M + β₃·noche + β₄·|Δt|/10", "6"),
  P("Del modelo se deriva el umbral FRP₅₀, la potencia a la que el sistema detecta un fuego con probabilidad 0.5: FRP₅₀ = 10^{−(β₀ + β₂·scan + β₃·noche + β₄)/β₁}."),
  H2("5.10. Mitigación por ponderación inversa (IPW)"),
  P("Si los recursos se asignan en proporción a los fuegos detectados, se reproduce el sesgo. Como mitigación, cada detección se pondera por 1/P̂(detección | FRP, scan, noche) (Horvitz y Thompson, 1952), con P̂ recortada en 0.02 para evitar pesos extremos. La distorsión se mide con la distancia de variación total (DVT) entre la distribución real de eventos por cuartil, p, y la estimada, p̂:"),
  EQ("DVT = ½ · Σ_g | p̂_g − p_g |", "7"),
  P("La validación es honesta: se ajusta en la mitad de los días y se evalúa en la otra mitad, con 50 particiones aleatorias en ambos sentidos."),
  TABLE("Supuestos declarados de la auditoría.",
    ["Id.", "Supuesto", "Riesgo si es falso", "Tratamiento"],
    [
      ["A1", "VIIRS S-NPP es una referencia válida", "Se mide la sensibilidad relativa a VIIRS, no la absoluta", "Declarado; la TPR absoluta real es menor"],
      ["A2", "Scan ≈ dirección este-oeste; track ≈ norte-sur", "Error menor en el solapamiento", "Regla del círculo como alternativa"],
      ["A3", "Observable si hay MODIS a ≤ 150 km en la pasada", "Sesgo de selección", "Diagnóstico y cota de peor caso (6.5)"],
      ["A4", "FRP baja como proxy de pequeño productor", "La inferencia sobre personas no es directa", "Declarado como limitación principal"],
      ["A5", "Fuegos bajo nubes o humo son invisibles a ambos", "Datos faltantes no al azar (MNAR)", "Límite epistémico declarado"],
    ], [0.6, 2.8, 2.8, 2.8]),
);

// 6. Resultados
add(
  H1("6. Resultados"),
  H2("6.1. Descripción de los datos"),
  P("Se formaron 46 487 eventos (27 871 diurnos y 18 616 nocturnos). El 22.7 % de los eventos pertenece a pasadas VIIRS sin pasada Aqua pareada y otro 5.0 % no tiene detecciones MODIS a menos de 150 km, de modo que quedaron 33 615 eventos observables (72.3 %). El desfase entre pasadas pareadas tiene una mediana de 20 minutos (percentil 95: 44 minutos). La mediana del tamaño de evento es de 2 píxeles VIIRS (máximo: 578) y la FRP mediana de los eventos observables es de 7.8 MW. La correlación de Spearman entre FRP y tamaño del evento es 0.668, lo que confirma que la FRP funciona como medida de tamaño (Figura 2)."),
  ...FIGURE("fig2_eda.png", "Análisis exploratorio. Arriba: hora de adquisición por sensor (UTC), desfase entre pasadas pareadas y tamaño de píxel. Abajo: distribución de la FRP por evento, tamaño de los eventos y mapa de detecciones en la zona de estudio."),
  H2("6.2. Igualdad de oportunidades por intensidad del fuego"),
  P("En conjunto, el sistema detecta el 27.4 % de los eventos observables (9223 de 33 615). Esa tasa global oculta una fuerte disparidad: la TPR crece de forma monótona con la FRP, desde el 4.0 % en el cuartil inferior hasta el 61.7 % en el superior (Tabla 4, Figura 3a). Un fuego del cuartil superior tiene unas 15 veces más probabilidad de ser detectado que uno del inferior."),
  TABLE("TPR por cuartil de FRP (configuración base; IC 95 % por bootstrap por días, 110 bloques).",
    ["Cuartil de FRP", "Eventos", "Detectados", "TPR", "IC 95 %"],
    [
      ["Q1 (menor FRP; < 3.6 MW)", "8404", "336", "0.040", "[0.031; 0.052]"],
      ["Q2 (3.6–7.8 MW)", "8404", "1222", "0.145", "[0.114; 0.184]"],
      ["Q3 (7.8–22.4 MW)", "8403", "2478", "0.295", "[0.245; 0.351]"],
      ["Q4 (mayor FRP; > 22.4 MW)", "8404", "5187", "0.617", "[0.555; 0.676]"],
      ["**Δ_EO**", "", "", "**0.577**", "**[0.518; 0.631]**"],
    ], [3, 1.3, 1.3, 1.2, 2]),
  ...FIGURE("fig3_tpr.png", "(a) TPR por cuartil de FRP con IC 95 %. (b) TPR por cuartil dentro de cada estrato de tamaño de píxel MODIS: el gradiente persiste en los tres estratos, y la geometría añade una penalización propia."),
  H2("6.3. Control por la geometría del sensor"),
  P("Si los fuegos pequeños cayeran sobre todo en los bordes de la franja, el gradiente podría deberse a la geometría y no al tamaño. La Tabla 5 descarta esa explicación: el gradiente aparece dentro de los tres estratos de tamaño de píxel. La geometría agrega un efecto propio: en el borde de la franja, incluso los fuegos del cuartil superior se detectan solo el 34.9 % de las veces."),
  TABLE("TPR por cuartil de FRP dentro de cada estrato de tamaño de píxel MODIS.",
    ["Estrato (scan MODIS)", "Q1", "Q2", "Q3", "Q4", "Δ dentro del estrato"],
    [
      ["≤ 1.5 km (cerca del nadir)", "0.062", "0.226", "0.434", "0.764", "0.702"],
      ["1.5–3 km", "0.026", "0.099", "0.239", "0.605", "0.579"],
      ["> 3 km (borde de franja)", "0.017", "0.047", "0.083", "0.349", "0.332"],
    ], [2.8, 1, 1, 1, 1, 1.6]),
  H2("6.4. Día y noche"),
  P("La TPR es de 0.367 de día (IC 95 % [0.319; 0.418]) y de 0.127 de noche ([0.103; 0.157]). Los fuegos nocturnos tienen menor FRP (mediana de 3.8 MW frente a 11.8 MW), y el 74 % del cuartil Q1 son eventos nocturnos, así que parte del bajo desempeño en Q1 se debe a la noche. Sin embargo, el gradiente persiste dentro de cada momento: Δ_EO = 0.523 de día y 0.554 de noche (Anexo C)."),
  H2("6.5. Robustez"),
  P("**Sensibilidad.** La conclusión es robusta en **18 de 18** configuraciones: el orden de los grupos se mantiene y todos los intervalos de Δ_EO excluyen el cero. La magnitud varía entre 0.525 y 0.604 (Figura 4; Anexo B). A diferencia de lo observado con datos sintéticos, el parámetro eps tiene aquí un efecto pequeño."),
  ...FIGURE("fig5_sens.png", "Δ_EO e IC 95 % en las 18 configuraciones de sensibilidad. En naranja, la configuración base. Todos los intervalos están lejos del cero.", 0.85),
  P("**Supuesto A3.** Los eventos excluidos tienen una FRP mediana similar a la de los analizados (8.0 y 7.3 MW frente a 7.85 MW), así que la exclusión no se concentra en fuegos pequeños. En el peor caso, con todos los excluidos tratados como no detectados, Δ_EO baja a 0.419, pero la razón Q4/Q1 se mantiene en 15.4 (Anexo E). El supuesto cambia la magnitud del sesgo, no su existencia."),
  P("**Desfase temporal.** La TPR no decrece de forma monótona con |Δt| (Anexo E). Si solo se usan pares con |Δt| ≤ 20 minutos (18 004 eventos), Δ_EO sube a 0.617. Los fuegos no detectados no se explican por cambios del fuego entre una pasada y otra."),
  P("**Métrica secundaria.** El 18.7 % de las detecciones MODIS de las pasadas analizadas (3914 de 20 881) no tiene un píxel VIIRS que las respalde. Son posibles falsas alarmas, fuegos que empezaron o terminaron entre pasadas, o píxeles VIIRS de baja confianza excluidos. Esto es relevante para la sanción, porque cada falsa alarma puede recaer sobre un predio concreto."),
  H2("6.6. Modelo explicativo"),
  P("El modelo logístico (Tabla 6) atribuye la detección a tres factores significativos y descarta el desfase temporal. Cada orden de magnitud de FRP multiplica las odds de detección por 11.2; cada kilómetro adicional de tamaño de píxel las multiplica por 0.44; y la noche, por 0.55."),
  TABLE("Regresión logística de la detección (n = 33 615; errores estándar agrupados por día).",
    ["Variable", "Coef.", "E.E.", "z", "p", "Odds ratio [IC 95 %]"],
    [
      ["Intercepto", "−2.068", "0.213", "−9.73", "< 0.001", "0.126 [0.083; 0.192]"],
      ["log₁₀(FRP)", "2.419", "0.083", "29.08", "< 0.001", "11.23 [9.54; 13.22]"],
      ["Scan MODIS (km)", "−0.816", "0.063", "−12.95", "< 0.001", "0.442 [0.391; 0.500]"],
      ["Noche", "−0.598", "0.093", "−6.44", "< 0.001", "0.550 [0.458; 0.660]"],
      ["|Δt| / 10 min", "0.071", "0.050", "1.41", "0.159", "1.073 [0.973; 1.184]"],
    ], [2.2, 1, 1, 1, 1, 2.6]),
  TABLE("Umbral FRP₅₀: potencia a la que el sistema detecta un fuego con probabilidad 0.5.",
    ["Condición", "Scan 1.0 km (nadir)", "Scan 2.0 km", "Scan 3.5 km (borde)"],
    [["Día", "14.6 MW", "31.7 MW", "101.6 MW"], ["Noche", "25.7 MW", "56.0 MW", "179.5 MW"]],
    [2, 2, 2, 2], { note: "Referencia: percentiles de FRP de los eventos observables: P25 = 3.6, P50 = 7.8, P75 = 22.4, P90 = 67.6 MW." }),
  P("**El dato central para la discusión ética:** incluso en las mejores condiciones (de día y en el nadir), el 66.4 % de los fuegos está por debajo del umbral FRP₅₀. De noche y en el borde de la franja, el umbral (179.5 MW) supera el percentil 90. La Figura 5 muestra que el modelo reproduce bien las tasas observadas."),
  ...FIGURE("fig4_diag.png", "Izquierda: probabilidad de detección observada (puntos) y modelada (líneas) según la FRP, de día y de noche; la línea vertical marca la FRP mediana de los eventos. Derecha: efecto del tamaño de píxel MODIS sobre la curva de detección diurna.", 0.8),
  H2N("6.7. Mitigación medida"),
  P("Si los recursos se asignaran en proporción a lo que el sistema detecta, el cuartil Q4 recibiría el 56.2 % de la atención, aunque representa el 25 % de los fuegos, y Q1 apenas el 3.7 % (DVT = 0.331; IC 95 % [0.296; 0.361]). La corrección IPW, ajustada y evaluada en días distintos, reduce la DVT a 0.081 ([0.048; 0.115]), es decir, un **75 % menos de distorsión**. El total de fuegos estimado alcanza el 93 % del real. La corrección es incompleta en Q1 (17.2 % estimado frente a 25 %): no se puede recuperar por completo lo que el sistema casi nunca ve (Figura 6)."),
  ...FIGURE("fig6_mitig.png", "Participación de cada cuartil de FRP según la distribución real, según lo que ve el sistema y tras la corrección IPW (medias e IC 95 % de 100 evaluaciones con validación cruzada por días).", 0.85),
);

// 7. Discusión ética
add(
  H1("7. Discusión ética"),
  H2("7.1. Sesgos y análisis de equidad"),
  P("Los resultados responden afirmativamente a PI1 y negativamente a PI2: el sistema discrimina por intensidad del fuego, y la diferencia no se explica por la geometría, la hora, el desfase ni las decisiones del analista. En términos de Suresh y Guttag (2021), el sesgo dominante es de **medición**: el instrumento mide con distinta fidelidad a distintos tipos de fuego. Se suman un **sesgo de agregación** (una tasa global de 27.4 % oculta un rango de 4 % a 62 %) y un posible **sesgo de evaluación**, porque la referencia VIIRS tampoco es perfecta (A1) y sus propios fallos con los fuegos más pequeños hacen que la disparidad real sea, si acaso, mayor."),
  P("La elección de la igualdad de oportunidades se justifica porque el daño que importa es el falso negativo: un fuego real ignorado. El teorema de imposibilidad (Kleinberg et al., 2017; Chouldechova, 2017) tiene aquí una lectura concreta: igualar la TPR entre grupos exigiría umbrales de alerta distintos según la intensidad, lo que aumentaría las falsas alarmas sobre los fuegos pequeños y, con ellas, el riesgo de sanciones injustas a quienes menos recursos tienen para defenderse. No existe un umbral «neutral»; elegir uno es una decisión política que debe tomarse de forma explícita."),
  P("El sesgo tiene un **doble filo** que depende del uso. Si el sistema sirve para sancionar, los autores de quemas pequeñas quedan relativamente protegidos y la sanción se concentra en las quemas grandes. Si sirve para proteger —enviar brigadas, priorizar ayuda—, las zonas con fuegos pequeños quedan desatendidas aunque esos fuegos puedan crecer y unirse. Un mismo sesgo técnico es favorable o perjudicial según la decisión a la que se conecta. Por eso la auditoría no puede emitir un juicio sobre el algoritmo aislado, sino sobre el algoritmo dentro de su uso."),
  P("**Limitación principal (A4).** La auditoría demuestra que el sistema discrimina por tamaño de fuego; no demuestra todavía que discrimine por tipo de persona. El vínculo entre fuego pequeño y pequeño productor es plausible —el chaqueo tradicional fue defendido públicamente con el argumento de que «si las pequeñas familias no chaquean no tienen para comer» (Los Tiempos, 2019)—, pero cerrarlo exige cruzar las detecciones con datos de tenencia y uso del suelo, como los de Fundación Tierra (2019) o la cobertura MCD12Q1 (Friedl y Sulla-Menashe, 2019)."),
  H2("7.2. Privacidad"),
  P("Las detecciones FIRMS son datos ambientales públicos, pero una coordenada y una hora, cruzadas con el catastro, identifican un predio y, con él, a una persona o comunidad. El SAQ-M transforma datos ambientales en **datos personales inferidos** y somete a todo el territorio rural a una vigilancia continua, sin consentimiento posible y sin que las personas sepan cuándo son observadas. El riesgo se agrava porque Bolivia no tiene una ley integral de protección de datos ni una autoridad de control (AGETIC, 2024), y solo cuenta con la garantía constitucional del artículo 130."),
  P("Medidas mínimas exigibles: (i) **minimización**: cruzar con el catastro solo las alertas que pasan a verificación, no todas; (ii) **retención limitada** de los cruces predio-alerta; (iii) **registro de accesos** auditable; (iv) **publicación agregada**, sin identificar predios, en reportes públicos; y (v) **notificación** al titular, con acceso a la evidencia, antes de cualquier acto administrativo."),
  H2("7.3. Explicabilidad"),
  P("El detector MODIS no es una caja negra: su algoritmo está documentado (Giglio et al., 2016). El problema de explicabilidad está en el uso: ni el operador ni la persona afectada saben qué probabilidad tenía el sistema de ver un fuego concreto. La auditoría aporta una **explicación global** compacta y verificable: la curva de detección y el umbral FRP₅₀ (Tablas 6 y 7). Se propone que cada alerta incluya una **explicación local**: hora, tamaño de píxel, FRP estimada y probabilidad de detección según el modelo, de modo que la persona afectada pueda impugnarla con fundamento. El sistema debe publicar una ficha de modelo (Mitchell et al., 2019) con su desempeño desagregado por intensidad, hora y geometría."),
  P("Una implicación de explicabilidad es especialmente importante: **la ausencia de alerta no es evidencia de ausencia de fuego**. Con FRP₅₀ = 14.6 MW en el mejor caso, la falta de detección no puede usarse para acreditar el cumplimiento de un predio ni para cerrar una investigación."),
  H2("7.4. Supervisión humana"),
  P("Ninguna sanción puede basarse únicamente en una alerta. Se propone un esquema diferenciado: **humano en el circuito** (*human-in-the-loop*) para toda decisión sancionatoria, con verificación de campo obligatoria; y **humano sobre el circuito** (*human-on-the-loop*) para la priorización de brigadas, con revisión periódica de la distribución geográfica de los recursos. Existe un riesgo documentado de **sesgo de automatización** (Parasuraman y Manzey, 2010): los operadores tienden a confiar en exceso en las salidas automáticas y a no buscar lo que el sistema no muestra. La supervisión debe incluir, por tanto, búsqueda activa en las zonas de baja probabilidad de detección y no solo la validación de las alertas recibidas."),
  H2("7.5. Seguridad"),
  P("Se identifican cuatro riesgos de seguridad y robustez:"),
  B("**Dependencia de un solo sensor.** Durante la descarga de datos, FIRMS anunció que la entrega de nuevas observaciones del satélite Terra cesará el 1 de diciembre de 2026 (NASA FIRMS, 2026). Los sensores tienen vida útil, y un sistema atado a uno solo tiene un riesgo operativo explícito."),
  B("**Evasión estratégica.** Como la detección es peor de noche y en el borde de la franja, y las horas de paso son públicas, un actor informado puede quemar cuando el sistema no mira. El sistema sería más eficaz contra quien menos información tiene."),
  B("**Datos faltantes no aleatorios (A5).** Nubes y humo ocultan fuegos a ambos sensores, justo en los episodios más graves."),
  B("**Integridad y disponibilidad.** El sistema depende de un servicio externo con límites de uso y cambios no anunciados; durante este trabajo el límite real de la API (5 días por consulta) difería del documentado (10 días)."),
  H2("7.6. Responsabilidad"),
  P("La cadena de responsabilidad debe ser explícita. El proveedor de datos (NASA) publica productos científicos sin garantía para usos sancionatorios. El operador (la autoridad forestal) responde por la decisión de usar el sistema y por sus consecuencias. El inspector responde por la verificación de campo. Se requiere: un **registro auditable** de cada alerta y de la decisión tomada; un **procedimiento de apelación** con plazos y acceso a la evidencia; **reauditorías periódicas**, al menos una por temporada de fuego, con publicación de resultados; y la atribución clara de quién responde por una sanción basada en una falsa alarma (18.7 % de detecciones sin respaldo VIIRS) o por un fuego no detectado que escaló."),
  H2("7.7. Impacto social"),
  P("El impacto más directo es **distributivo**: un sistema que ve el 62 % de los fuegos grandes y el 4 % de los pequeños dirige la atención del Estado hacia donde ya hay más capacidad económica y legal para responder, y la retira de donde se concentran los actores más vulnerables. Si se usara para asignar recursos sin corrección, el 56 % de la atención iría a un cuartil que representa el 25 % de los fuegos. El impacto ambiental también es relevante: los fuegos pequeños no detectados pueden escapar y sumarse a los grandes incendios, como ocurrió en 2019. Un sistema que se presenta como neutral por ser «satelital» puede además dar legitimidad técnica a decisiones políticamente disputadas, en un contexto en que la propia norma sobre quemas fue objeto de controversia y abrogación (DS 3973, 2019; DS 4333, 2020)."),
  H2("7.8. Matriz de riesgos"),
  TABLE("Matriz de riesgos del despliegue del SAQ-M (P: probabilidad; I: impacto; A: alto; M: medio; B: bajo).",
    ["Riesgo", "P", "I", "Nivel", "Mitigación (sección 8)"],
    [
      ["Subdetección sistemática de fuegos pequeños (demostrado)", "A", "A", "Crítico", "M1, M2, M4"],
      ["Sanción basada en falsa alarma", "M", "A", "Alto", "M3, M5"],
      ["Uso de la no detección como prueba de cumplimiento", "M", "A", "Alto", "M3, M4"],
      ["Distorsión en la asignación de brigadas y ayuda", "A", "A", "Crítico", "M1, M2"],
      ["Reidentificación de titulares y vigilancia masiva", "A", "M", "Alto", "M6"],
      ["Evasión estratégica (quemar de noche o fuera de las pasadas)", "M", "M", "Medio", "M2, M3"],
      ["Discontinuidad del sensor o del servicio", "M", "A", "Alto", "M2, M5"],
      ["Sesgo de automatización de los operadores", "A", "M", "Alto", "M3, M5"],
      ["Legitimación técnica de decisiones políticamente disputadas", "M", "A", "Alto", "M5"],
    ], [4, 0.6, 0.6, 1, 2], { shade: (r) => r[3] === "Crítico" }),
);

// 8. Mitigación
add(
  H1("8. Medidas de mitigación"),
  TABLE("Medidas de mitigación propuestas y nivel de evidencia.",
    ["Id.", "Medida", "Riesgo que mitiga", "Evidencia en este trabajo"],
    [
      ["M1", "Corrección IPW de los conteos para cualquier asignación de recursos o estadística oficial", "Distorsión distributiva", "**Medida:** DVT de 0.331 a 0.081 (−75 %), con validación cruzada"],
      ["M2", "Fusión de sensores: VIIRS S-NPP y NOAA-20 (375 m) como fuente primaria y MODIS solo como complemento", "Subdetección; dependencia de un sensor; evasión", "Indirecta: VIIRS detecta mejor los fuegos pequeños (Schroeder et al., 2014). Siguiente auditoría: medir con datos NOAA-20"],
      ["M3", "Protocolo: ninguna sanción sin verificación de campo; búsqueda activa en zonas de baja probabilidad de detección", "Falsas alarmas; no detección como prueba; sesgo de automatización", "Justificada por la tasa del 18.7 % sin respaldo y por FRP₅₀"],
      ["M4", "Mapas públicos de probabilidad de detección por hora y geometría; explicación local en cada alerta", "Opacidad; uso indebido de la no detección", "Modelo de la Tabla 6, listo para operar"],
      ["M5", "Gobernanza: ficha de modelo, registro auditable, apelación y reauditoría anual con criterios fijados de antemano", "Responsabilidad difusa; deriva", "Este instrumento es reproducible y sirve para la reauditoría"],
      ["M6", "Privacidad: minimización del cruce con el catastro, retención limitada, publicación agregada y notificación al titular", "Reidentificación; vigilancia", "Normativa: CPE art. 130; anteproyecto AGETIC"],
    ], [0.6, 3.2, 2.2, 3.2], { size: 17 }),
  P("Las medidas no son equivalentes. M1 corrige la **estadística** pero no la **detección individual**: un fuego que el sistema no ve sigue sin generar alerta. Solo M2 actúa sobre la causa (la resolución del sensor), y por eso es la recomendación técnica prioritaria. M3 a M6 son condiciones de legitimidad: sin ellas, incluso un detector perfecto sería inaceptable para sancionar."),
);

// 9. Conclusión
add(
  H1("9. Conclusión: ¿debería desplegarse el sistema?"),
  P("La auditoría demuestra, con datos reales y de forma robusta, que el SAQ-M distribuye de forma muy desigual su capacidad de detección: ve el 4 % de los fuegos de menor intensidad y el 62 % de los de mayor intensidad. Esta disparidad sobrevive a todos los controles y a todas las configuraciones evaluadas. Se explica por una limitación física del sensor que ningún ajuste del umbral puede eliminar, y en las mejores condiciones dos de cada tres fuegos quedan por debajo del umbral de detección del 50 %."),
  P("**Dictamen: el SAQ-M no debe desplegarse como mecanismo de sanción automática.** Puede desplegarse **únicamente como herramienta de priorización y monitoreo** si se cumplen cinco condiciones:"),
  N("**C1.** Ninguna sanción ni acto administrativo se basa solo en una alerta: se exige verificación de campo y existe un procedimiento de apelación (M3, M5).", "cond"),
  N("**C2.** Toda estadística o asignación de recursos derivada del sistema se corrige por probabilidad de detección (M1).", "cond"),
  N("**C3.** Se incorpora VIIRS como fuente primaria en un plazo definido (M2).", "cond"),
  N("**C4.** Se publican la ficha de modelo, los mapas de probabilidad de detección y una explicación local en cada alerta; la no detección nunca se usa como prueba de cumplimiento (M4).", "cond"),
  N("**C5.** Se aplican medidas de privacidad y se realiza una reauditoría por temporada con este instrumento u otro equivalente (M5, M6).", "cond"),
  P("**Limitaciones.** La referencia VIIRS no es la verdad de campo (A1); el vínculo entre el tamaño del fuego y el tipo de actor no se demostró con datos de tenencia (A4); los fuegos invisibles para ambos sensores no pueden medirse (A5); el estudio cubre una temporada y una zona aproximada mediante un rectángulo; y la mitigación M2 se propone pero todavía no se mide."),
  P("**Trabajo futuro.** (i) Incorporar la cobertura del suelo MCD12Q1 y polígonos municipales como atributos de grupo; (ii) cruzar con datos de tenencia para contrastar el supuesto A4; (iii) medir la fusión con VIIRS NOAA-20, disponible desde 2018 en versión estándar; (iv) extender el análisis a otras temporadas para evaluar la estabilidad temporal del sesgo."),
);

// Referencias
const refs = [
  "AGETIC. (2024). *Anteproyecto de Ley de Protección de Datos Personales* [Presentación]. Agencia de Gobierno Electrónico y Tecnologías de Información y Comunicación.",
  "Barocas, S., Hardt, M., y Narayanan, A. (2023). *Fairness and machine learning: Limitations and opportunities*. MIT Press.",
  "Buolamwini, J., y Gebru, T. (2018). Gender shades: Intersectional accuracy disparities in commercial gender classification. *Proceedings of Machine Learning Research, 81*, 77–91.",
  "Chouldechova, A. (2017). Fair prediction with disparate impact: A study of bias in recidivism prediction instruments. *Big Data, 5*(2), 153–163.",
  "Constitución Política del Estado Plurinacional de Bolivia. (2009). Artículo 130.",
  "Decreto Supremo N.º 3973. (2019, 9 de julio). Modificación del artículo 5 del Decreto Supremo N.º 26075. Estado Plurinacional de Bolivia.",
  "Decreto Supremo N.º 4333. (2020, 16 de septiembre). Abrogación del Decreto Supremo N.º 3973. Estado Plurinacional de Bolivia.",
  "DPL News. (s. f.). *Bolivia avanza en regulación de “buen uso” de la Inteligencia Artificial*. https://dplnews.com/?p=293932",
  "Ester, M., Kriegel, H.-P., Sander, J., y Xu, X. (1996). A density-based algorithm for discovering clusters in large spatial databases with noise. En *Proceedings of KDD-96* (pp. 226–231). AAAI Press.",
  "FAN – Fundación Amigos de la Naturaleza. (2019). *Memoria anual 2019*. Santa Cruz de la Sierra.",
  "Friedl, M., y Sulla-Menashe, D. (2019). *MCD12Q1 MODIS/Terra+Aqua Land Cover Type Yearly L3 Global 500m SIN Grid* [Conjunto de datos]. NASA LP DAAC.",
  "Fundación Tierra. (2019). *Fuego en Santa Cruz: Balance de los incendios forestales 2019 y su relación con la tenencia de la tierra*. La Paz.",
  "Giglio, L., Schroeder, W., y Justice, C. O. (2016). The collection 6 MODIS active fire detection algorithm and fire products. *Remote Sensing of Environment, 178*, 31–41. https://doi.org/10.1016/j.rse.2016.02.054",
  "Hardt, M., Price, E., y Srebro, N. (2016). Equality of opportunity in supervised learning. En *Advances in Neural Information Processing Systems 29*.",
  "Horvitz, D. G., y Thompson, D. J. (1952). A generalization of sampling without replacement from a finite universe. *Journal of the American Statistical Association, 47*(260), 663–685.",
  "Kleinberg, J., Mullainathan, S., y Raghavan, M. (2017). Inherent trade-offs in the fair determination of risk scores. En *8th Innovations in Theoretical Computer Science Conference (ITCS 2017)*.",
  "Künsch, H. R. (1989). The jackknife and the bootstrap for general stationary observations. *The Annals of Statistics, 17*(3), 1217–1241.",
  "Los Tiempos. (2019, 19 de agosto). *Morales dice que si las pequeñas familias no chaquean no tienen para comer*. https://www.lostiempos.com/actualidad/pais/20190819/morales-dice-que-si-pequenas-familias-no-chaquean-no-tienen-comer",
  "Mitchell, M., Wu, S., Zaldivar, A., Barnes, P., Vasserman, L., Hutchinson, B., Spitzer, E., Raji, I. D., y Gebru, T. (2019). Model cards for model reporting. En *Proceedings of FAT∗ '19* (pp. 220–229). ACM.",
  "NASA FIRMS. (2026). *Fire Information for Resource Management System: API de área, archivo histórico y avisos del servicio*. https://firms.modaps.eosdis.nasa.gov/",
  "Parasuraman, R., y Manzey, D. H. (2010). Complacency and bias in human use of automation: An attentional integration. *Human Factors, 52*(3), 381–410.",
  "Raji, I. D., Smart, A., White, R. N., Mitchell, M., Gebru, T., Hutchinson, B., Smith-Loud, J., Theron, D., y Barnes, P. (2020). Closing the AI accountability gap: Defining an end-to-end framework for internal algorithmic auditing. En *Proceedings of FAT∗ '20* (pp. 33–44). ACM.",
  "Schroeder, W., Oliva, P., Giglio, L., y Csiszar, I. A. (2014). The new VIIRS 375 m active fire detection data product: Algorithm description and initial assessment. *Remote Sensing of Environment, 143*, 85–96.",
  "Suresh, H., y Guttag, J. (2021). A framework for understanding sources of harm throughout the machine learning life cycle. En *Proceedings of EAAMO '21*. ACM.",
  "UNESCO. (2021). *Recomendación sobre la ética de la inteligencia artificial*. París: UNESCO.",
  "Wooster, M. J., Roberts, G., Perry, G. L. W., y Kaufman, Y. J. (2005). Retrieval of biomass combustion rates and totals from fire radiative power observations. *Journal of Geophysical Research: Atmospheres, 110*, D24311.",
];
add(H1("Referencias"), ...refs.map((r) => new Paragraph({ children: runs(r, { size: 19 }), alignment: AlignmentType.LEFT,
  indent: { left: 567, hanging: 567 }, spacing: { after: 30, line: 228 } })));

// Anexos
add(H1("Anexos"),
  H2("Anexo A. Reproducibilidad"),
  P("El instrumento es un proyecto en Python que se ejecuta de punta a punta en Google Colab mediante el notebook auditoria_quemas.ipynb. Todas las decisiones metodológicas están centralizadas en config.py."),
  TABLE("Estructura del proyecto.",
    ["Archivo", "Función"],
    [
      ["config.py", "Zona, periodo, parámetros base y malla de sensibilidad"],
      ["descargar_firms.py", "Descarga por la API de FIRMS en bloques de 5 días, con reintentos y reanudación"],
      ["src/carga.py", "Lectura y filtrado (Aqua, S-NPP, zona, periodo, type = 0, confianza)"],
      ["src/geo.py", "Conversión de grados a km (ecuación 4) y semidiagonales"],
      ["src/pasadas.py", "Reconstrucción de pasadas y pareo temporal"],
      ["src/eventos.py", "DBSCAN por pasada y atributos de evento (ecuación 3)"],
      ["src/emparejamiento.py", "Construcción de Ŷ (ecuación 5), observabilidad y scan estimado"],
      ["src/metricas.py", "TPR, Δ_EO y bootstrap por bloques diarios"],
      ["src/pipeline.py", "Orquestación y malla de 18 configuraciones"],
      ["ejecutar_eda.py", "Análisis exploratorio (Figura 2)"],
      ["ejecutar_auditoria.py", "Métricas, estratificación y sensibilidad"],
      ["ejecutar_diagnosticos.py", "Diagnósticos de validez y modelo logístico"],
      ["ejecutar_mitigacion.py", "Corrección IPW con validación cruzada por días"],
      ["generar_sinteticos.py", "Datos sintéticos con sesgo conocido (Anexo D)"],
    ], [2.6, 6.4], { leftAll: true }),
  TABLE("Parámetros de la configuración base.",
    ["Parámetro", "Valor", "Justificación"],
    [
      ["Zona", "19.0°–15.0° S; 62.5°–58.0° O", "Rectángulo provisional de la Chiquitanía"],
      ["Periodo", "1 jul – 31 oct 2019", "Temporada de fuego de 2019"],
      ["Regla de solapamiento", "Rectángulo", "Fiel a la geometría del píxel"],
      ["k", "1.0", "Huellas nominales"],
      ["ε (geolocalización)", "0.1 km", "Orden del error de geolocalización"],
      ["eps (DBSCAN)", "0.75 km", "Adyacencia de píxeles VIIRS"],
      ["|Δt| máximo", "50 min", "Una pasada Aqua por pasada S-NPP"],
      ["Separación entre pasadas", "20 min", "Periodo orbital ~100 min"],
      ["Radio de observabilidad", "150 km", "Supuesto A3"],
      ["Réplicas bootstrap", "1000", "Bloques = días (110)"],
    ], [2.4, 2.6, 4]),
  new Paragraph({ heading: HeadingLevel.HEADING_2, pageBreakBefore: true, children: [new TextRun("Anexo B. Resultados de las 18 configuraciones")] }),
  ...TABLE("Sensibilidad completa (fila sombreada: configuración base).",
    ["Regla", "k", "eps", "Δ_EO", "IC 95 %", "TPR Q1", "TPR Q2", "TPR Q3", "TPR Q4", "Eventos", "Robusta"],
    DATA.sens, [1.4, .6, .6, .8, 1.6, .8, .8, .8, .8, 1, .9], { size: 15, shade: (r) => r[11] === true }),
  H2("Anexo C. Desagregación por día y noche"),
  TABLE("TPR por cuartil de FRP y momento del día.",
    ["Cuartil", "TPR día", "n día", "TPR noche", "n noche"],
    [["Q1", "0.103", "2214", "0.017", "6190"], ["Q2", "0.189", "5363", "0.069", "3041"], ["Q3", "0.323", "6176", "0.216", "2227"], ["Q4", "0.627", "6936", "0.572", "1468"], ["**Δ_EO**", "**0.523**", "", "**0.554**", ""]],
    [2, 1.5, 1.5, 1.5, 1.5]),
  H2("Anexo D. Validación con datos sintéticos"),
  TABLE("Sesgo plantado frente a sesgo medido por el instrumento.",
    ["Cuartil", "TPR verdadera", "TPR medida", "Diferencia"],
    [["Q1", "0.257", "0.326", "+0.069"], ["Q2", "0.417", "0.452", "+0.035"], ["Q3", "0.483", "0.534", "+0.051"], ["Q4", "0.659", "0.690", "+0.031"], ["**Δ_EO**", "**0.403**", "**0.363**", "**−0.040**"]],
    [2, 2, 2, 2], { note: "El instrumento sobrestima la TPR de los grupos de baja FRP por fragmentación de eventos; por ello es conservador." }),
  H2("Anexo E. Diagnósticos del supuesto A3 y del desfase temporal"),
  TABLE("Comparación entre eventos excluidos y analizados.",
    ["Grupo", "n", "FRP mediana (MW)", "Scan VIIRS mediano (km)", "% nocturnos"],
    [["Sin pasada MODIS pareada", "10 566", "8.02", "0.48", "43.4"], ["Pareado, sin MODIS cerca", "2306", "7.32", "0.45", "47.9"], ["Observable (analizado)", "33 615", "7.85", "0.43", "38.5"]],
    [3, 1.2, 1.6, 2, 1.4]),
  TABLE("Cota de peor caso del supuesto A3.",
    ["Cuartil", "TPR base", "TPR peor caso"],
    [["Q1", "0.040", "0.029"], ["Q2", "0.146", "0.105"], ["Q3", "0.295", "0.212"], ["Q4", "0.617", "0.448"], ["Δ_EO", "0.577", "0.419"], ["Razón Q4/Q1", "15.41", "15.39"]],
    [3, 2, 2]),
  TABLE("TPR según el desfase entre pasadas.",
    ["|Δt| (min)", "Eventos", "TPR", "FRP mediana (MW)"],
    [["0–10", "8149", "0.295", "8.61"], ["10–20", "9855", "0.278", "7.77"], ["20–30", "5804", "0.147", "6.40"], ["30–40", "6114", "0.307", "7.07"], ["40–50", "3693", "0.365", "10.46"]],
    [2, 2, 2, 2]),
  H2("Anexo F. Glosario"),
  ...[
    "**FRP (potencia radiativa del fuego):** energía radiante emitida por el fuego por unidad de tiempo, en megavatios (MW).",
    "**Pasada:** sobrevuelo de un satélite sobre la zona; produce una imagen en un instante.",
    "**Scan / track:** dimensiones del píxel en la dirección de barrido y en la de avance del satélite; crecen hacia los bordes de la franja.",
    "**TPR (tasa de verdaderos positivos):** proporción de fuegos reales que el sistema detecta.",
    "**Δ_EO:** diferencia entre la mayor y la menor TPR por grupo; mide la violación de la igualdad de oportunidades.",
    "**Bootstrap por bloques:** remuestreo de grupos completos de observaciones dependientes (aquí, días) para estimar la incertidumbre.",
    "**IPW:** ponderación por el inverso de la probabilidad de ser observado, para corregir conteos sesgados.",
    "**DVT (distancia de variación total):** medida de diferencia entre dos distribuciones; 0 indica que son idénticas.",
  ].map((t) => B(t)),
  H2("Anexo G. Correspondencia con la rúbrica de evaluación"),
  TABLE("Ubicación de cada criterio de la rúbrica en el artículo.",
    ["Criterio de la rúbrica", "Puntos", "Secciones"],
    [
      ["Descripción del sistema y objetivo", "10", "3.1–3.3"],
      ["Stakeholders y datos utilizados", "10", "4.1–4.2; Tablas 1–2"],
      ["Sesgos y análisis de fairness", "15", "5.1–5.8; 6.2–6.5; 7.1"],
      ["Privacidad y explicabilidad", "15", "6.6; 7.2–7.3"],
      ["Supervisión humana, seguridad y responsabilidad", "20", "7.4–7.6"],
      ["Impacto social y riesgos", "15", "7.7–7.8"],
      ["Medidas de mitigación y conclusión final", "15", "5.10; 6.7; 8; 9"],
    ], [4.5, 1, 3.5]),
);


const TITULO = "Quién queda fuera del radar: auditoría ética de un sistema hipotético de alerta de quemas basado en MODIS y su sesgo de detección según el tamaño del fuego en la Chiquitanía boliviana (2019)";
const cv = (label, valor) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 160 },
  children: [new TextRun({ text: label + ": ", bold: true, size: 24, font: BODY, color: "000000" }),
             new TextRun({ text: valor, size: 24, font: BODY, color: "000000" })] });
const CARATULA = [
  new Paragraph({ spacing: { before: 600 }, children: [] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 480 },
    children: [new ImageRun({ type: "png", data: fs.readFileSync("logo_ucb.png"),
      transformation: { width: 170, height: Math.round(170 * 148 / 155) },
      altText: { title: "Logo UCB", description: "Logo de la Universidad Católica Boliviana San Pablo", name: "logo" } })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 720, line: 300 },
    children: [new TextRun({ text: TITULO, bold: true, size: 32, font: HEAD, color: "000000" })] }),
  cv("Materia", "Aspectos éticos y sociales de la inteligencia artificial"),
  cv("Docente", "Ing. Edgar Jaldin"),
  cv("Alumno", "Erwin Alejandro Ojeda Justiniano"),
  cv("Carrera", "Ingeniería en Inteligencia Artificial"),
  new Paragraph({ spacing: { before: 1400 }, alignment: AlignmentType.CENTER,
    children: [new TextRun({ text: "Universidad Católica Boliviana “San Pablo”", size: 24, font: BODY, color: "000000" })] }),
  new Paragraph({ alignment: AlignmentType.CENTER,
    children: [new TextRun({ text: "Santa Cruz de la Sierra – Bolivia", size: 24, font: BODY, color: "000000" })] }),
  new Paragraph({ alignment: AlignmentType.CENTER,
    children: [new TextRun({ text: "Noviembre de 2026", size: 24, font: BODY, color: "000000" })] }),
];

// ---------- documento ----------
const doc = new Document({
  creator: "Erwin Alejandro Ojeda Justiniano",
  title: "Auditoría ética del SAQ-M",
  styles: {
    default: { document: { run: { font: BODY, size: 22 } } },
    paragraphStyles: [
      { id: "Title", name: "Title", basedOn: "Normal", next: "Normal", run: { font: HEAD, size: 32, bold: true, color: "000000" },
        paragraph: { spacing: { before: 120, after: 120 }, alignment: AlignmentType.CENTER } },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: HEAD, size: 26, bold: true, color: "000000" }, paragraph: { spacing: { before: 300, after: 120 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: HEAD, size: 22, bold: true, color: "000000" }, paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: HEAD, size: 21, italics: true }, paragraph: { spacing: { before: 140, after: 60 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [
    { reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 567, hanging: 283 } } } }] },
    ...["num", "pi", "flujo", "cond"].map((r) => ({ reference: r, levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 567, hanging: 340 } } } }] })),
  ] },
  sections: [{
    properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1418, bottom: 1418, left: 1418, right: 1418 } } },
    children: CARATULA,
  }, {
    properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1418, bottom: 1418, left: 1418, right: 1418 },
      pageNumbers: { start: 1 } } },
    headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT,
      children: [new TextRun({ text: "Ojeda Justiniano · Auditoría ética del SAQ-M", size: 16, color: "000000", font: HEAD })] })] }) },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ children: [PageNumber.CURRENT], size: 18, font: HEAD, color: "000000" })] })] }) },
    children: C,
  }],
});
Packer.toBuffer(doc).then((b) => { fs.writeFileSync("../Auditoria_etica_SAQ-M.docx", b); console.log("ok", nFig, nTab); });
