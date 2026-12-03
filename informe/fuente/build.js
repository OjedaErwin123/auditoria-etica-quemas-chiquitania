const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, HeadingLevel, LevelFormat, Header, Footer, PageNumber, BorderStyle, PageBreak,
  TableOfContents, VerticalAlign,
} = require("docx");

const DATA = JSON.parse(fs.readFileSync(require("path").join(__dirname, "datos.json"), "utf8"));
const FIG = require("path").join(__dirname, "..", "..", "figuras") + "/";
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

// ---------- contenido (versión 3: correcciones de la revisión, grupos A–D) ----------
const C = [];
const add = (...x) => x.flat().forEach((e) => C.push(e));
const TITULO = "Quién queda fuera del radar: auditoría ética de un sistema hipotético de alerta de quemas basado en MODIS y su disparidad de sensibilidad según la potencia radiativa del fuego en la Chiquitanía boliviana (2019)";

add(
  new Paragraph({ heading: HeadingLevel.TITLE, alignment: AlignmentType.CENTER, children: [new TextRun(TITULO)] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 40 },
    children: [new TextRun({ text: "Erwin Alejandro Ojeda Justiniano", bold: true, size: 23, font: BODY })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 40 },
    children: [new TextRun({ text: "Ingeniería en Inteligencia Artificial · Universidad Católica Boliviana “San Pablo”, Santa Cruz de la Sierra, Bolivia", italics: true, size: 20, font: BODY })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 240 },
    children: [new TextRun({ text: "Diciembre de 2026", size: 20, font: BODY })] }),
);

// Resumen
add(
  H1("Resumen", false),
  P("Los sistemas de monitoreo satelital de incendios se usan cada vez más para decidir dónde inspeccionar, a quién sancionar y hacia dónde dirigir recursos de combate al fuego. Este trabajo audita un sistema hipotético de alerta de quemas (SAQ-M) que emite alertas a partir de las detecciones de fuego activo de MODIS Aqua (~1 km), y mide su sensibilidad **relativa** a las detecciones casi simultáneas de VIIRS S-NPP (375 m), que no son verdad de campo. Con datos de NASA FIRMS para la Chiquitanía boliviana (julio–octubre de 2019) se formaron 46 487 eventos de fuego por pasada; la cobertura real de MODIS se determinó con las huellas de 338 gránulos MYD14, y 33 700 eventos (72.5 %) resultaron observables por ambos sensores. El estimando primario, fijado antes del análisis, es el contraste C = TPR(Q4) − TPR(Q1) entre el cuartil de mayor y el de menor potencia radiativa del fuego (FRP), con intervalos por bootstrap bidireccional día × celda espacial."),
  P("La TPR relativa es de **3.6 %** en Q1 y de **62.8 %** en Q4: C = 0.592 (IC 95 % [0.537; 0.641]), por encima del umbral de relevancia δ = 0.10 en las 22 configuraciones de sensibilidad (rango 0.577–0.614) y en todos los subconjuntos evaluados (día, noche, geometría, desfase, mes). Comparando solo eventos vistos en la misma pasada y zona, C = 0.498 [0.444; 0.550]. Una validación Monte Carlo con 20 conjuntos sintéticos muestra que el instrumento subestima C en 0.041 (cobertura del IC 95 %: 95 %). Un modelo logístico estima que la FRP necesaria para una detección del 50 % es de 16 MW de día cerca del nadir, por encima de la FRP del 69 % de los eventos. Una reponderación inversa (IPW), útil solo como diagnóstico retrospectivo porque requiere etiquetas VIIRS, reduce la distorsión distributiva en 78 % pero recupera apenas el 55 % de los eventos de Q1. Se trata de una **disparidad técnica de sensibilidad** entre tipos de fuego, no de una discriminación entre grupos sociales, que no fue evaluada. Se concluye que el SAQ-M **no debe usarse para sanción automática** y que su uso para priorización requiere VIIRS como fuente primaria y salvaguardas de gobernanza."),
  P("**Palabras clave:** auditoría algorítmica; igualdad de oportunidades; disparidad de sensibilidad; teledetección; incendios; MODIS; VIIRS; Chiquitanía.", { after: 200 }),
  H1("Abstract"),
  P("Satellite fire monitoring increasingly informs where to inspect, whom to sanction and where to send firefighting resources. We audit a hypothetical burn-alert system (SAQ-M) driven by MODIS Aqua active-fire detections (~1 km) and measure its sensitivity **relative** to near-simultaneous VIIRS S-NPP detections (375 m), which are not ground truth. Using NASA FIRMS data for the Bolivian Chiquitanía (July–October 2019) we built 46,487 per-overpass fire events; MODIS coverage was determined from 338 MYD14 granule footprints, leaving 33,700 events (72.5%) observable by both sensors. The pre-specified estimand is C = TPR(Q4) − TPR(Q1) across fire radiative power (FRP) quartiles, with two-way day × spatial-cell bootstrap intervals. Relative TPR is 3.6% in Q1 and 62.8% in Q4: C = 0.592 (95% CI [0.537, 0.641]), above the relevance threshold δ = 0.10 in all 22 sensitivity configurations and all subsets examined; within the same overpass and cell, C = 0.498 [0.444, 0.550]. A 20-replicate Monte Carlo validation shows the instrument underestimates C by 0.041 with nominal CI coverage. The 50% detection FRP is 16 MW in the best viewing conditions, above 69% of events. Inverse-probability weighting, usable only as a retrospective diagnostic, cuts distributional distortion by 78% but recovers only 55% of Q1 events. The finding is a technical sensitivity disparity across fire types, not demonstrated discrimination among social groups. The system should not be used for automated sanctioning; prioritization use requires VIIRS as the primary source and governance safeguards."),
  P("**Keywords:** algorithmic audit; equal opportunity; sensitivity disparity; remote sensing; wildfires; MODIS; VIIRS; Chiquitanía.", { after: 200 }),
);

// 1. Introducción
add(
  H1("1. Introducción"),
  P("En 2019 Bolivia vivió una de sus peores temporadas de fuego: según el sistema de monitoreo de la Fundación Amigos de la Naturaleza, se quemaron aproximadamente 6.4 millones de hectáreas de vegetación en el país (FAN, 2019), con el Bosque Seco Chiquitano como el ecosistema más afectado. La temporada coincidió con el Decreto Supremo N.º 3973, que el 9 de julio de 2019 autorizó en Santa Cruz y Beni el desmonte y la quema «controlada» para actividades agropecuarias en tierras privadas y comunitarias (DS 3973, 2019), y que fue abrogado en septiembre de 2020 (DS 4333, 2020). La Fundación Tierra (2019) estimó además que el 52.7 % de los más de 3.6 millones de hectáreas quemadas en la Chiquitanía correspondía a tierras fiscales."),
  P("En ese contexto es natural proponer un sistema automático que detecte quemas desde el espacio y genere alertas para inspección y sanción. Los productos de fuego activo de la NASA son públicos, gratuitos y cubren el territorio varias veces al día. Pero la capacidad de un sensor para «ver» un fuego depende de la potencia radiativa de ese fuego, de la geometría de observación y de la hora. Si esa capacidad es desigual entre tipos de fuego, el sistema reparte de forma desigual la vigilancia y la atención, y si además esos tipos de fuego se asociaran con tipos de actor, la desigualdad técnica podría convertirse en desigualdad social. Esta auditoría mide lo primero y delimita qué haría falta para evaluar lo segundo."),
  P("Este artículo presenta una auditoría ética de un sistema hipotético de este tipo, el **Sistema de Alerta de Quemas basado en MODIS (SAQ-M)**. Las preguntas que guían el trabajo son:"),
  N("**PI1.** ¿La sensibilidad del sistema, relativa a VIIRS, es igual para fuegos de distinta potencia radiativa (FRP)?", "pi"),
  N("**PI2.** ¿La diferencia persiste tras controlar los factores evaluables con los datos disponibles (cobertura y geometría del sensor, hora, desfase entre satélites y decisiones del analista)?", "pi"),
  N("**PI3.** ¿Qué riesgos éticos (privacidad, explicabilidad, supervisión, seguridad, responsabilidad e impacto social) genera desplegar el sistema?", "pi"),
  N("**PI4.** ¿Qué mitigaciones son medibles y, en consecuencia, para qué usos debería desplegarse el sistema?", "pi"),
  P("Las contribuciones son: (i) la formulación de la disparidad de detección satelital como violación de la igualdad de oportunidades respecto de una referencia imperfecta; (ii) un instrumento reproducible que determina la observabilidad con las huellas reales de los gránulos MODIS y fija su estimando y su criterio de decisión antes de ver los resultados; (iii) una validación Monte Carlo del sesgo y la cobertura del propio instrumento; (iv) evidencia empírica de la disparidad con datos de 2019, con sus límites explícitos; y (v) un diagnóstico cuantitativo de lo que una corrección estadística puede y no puede recuperar. La sección 2 presenta el marco teórico; la 3, el sistema; la 4, los actores y datos; la 5, la metodología; la 6, los resultados; la 7 discute cada dimensión ética; la 8 propone las mitigaciones; y la 9 concluye. El Anexo G relaciona cada sección con la rúbrica de evaluación."),
);

// 2. Marco teórico
add(
  H1("2. Marco teórico y trabajos relacionados"),
  H2("2.1. Detección satelital de fuegos activos"),
  P("Los algoritmos de fuego activo identifican píxeles cuya radiancia en el infrarrojo medio supera a la de su entorno. El producto MODIS Colección 6 (Giglio et al., 2016) opera con píxeles de ~1 km en el nadir que crecen hacia los bordes de la franja de barrido; sus autores reportan que la probabilidad de detección depende fuertemente del tamaño y la intensidad de los fuegos. El producto VIIRS de 375 m (Schroeder et al., 2014) responde mejor a fuegos pequeños gracias a su mayor resolución. Ambos estiman la **potencia radiativa del fuego (FRP)** en megavatios, una magnitud física aditiva vinculada a la tasa de combustión de biomasa (Wooster et al., 2005). La FRP no es el área quemada: un fuego pequeño e intenso y uno extenso y de baja intensidad pueden tener la misma FRP. En este trabajo los grupos se definen por FRP y no por tamaño."),
  H2("2.2. Equidad algorítmica"),
  P("Sea Y la condición de referencia (VIIRS observó fuego), Ŷ la salida del sistema (alerta) y G un atributo de grupo. Entre los criterios de equidad, la **igualdad de oportunidades** exige igual tasa de verdaderos positivos (TPR) entre grupos (Hardt et al., 2016). Kleinberg et al. (2017) y Chouldechova (2017) mostraron que, cuando las tasas base difieren, un puntaje no puede ser a la vez calibrado y tener tasas de error balanceadas en positivos y negativos. **Esos resultados no se aplican directamente aquí**: en el diseño de esta auditoría Y = 1 para todos los eventos, así que no hay negativos, ni tasa de falsos positivos, ni un puntaje cuya calibración pueda evaluarse. Se citan solo para delimitar el alcance: la auditoría mide una sola dimensión de la equidad (la sensibilidad), y cualquier afirmación sobre falsas alarmas o calibración requeriría un diseño con negativos verificados que este trabajo no tiene. Suresh y Guttag (2021) clasifican las fuentes de daño a lo largo del ciclo de vida de un sistema; aquí resulta central el **sesgo de medición**, en el que el instrumento mide con distinta fidelidad a distintos casos, y Barocas et al. (2023) recuerdan que el criterio elegido debe justificarse por el daño que importa en el uso concreto."),
  H2("2.3. Auditoría algorítmica"),
  P("La auditoría externa con datos públicos tiene precedentes influyentes, como la evaluación de clasificadores comerciales de género por Buolamwini y Gebru (2018), que mostró disparidades entre grupos humanos. Este trabajo comparte el método (medir desagregadamente) pero no el objeto: aquí los grupos son niveles físicos de FRP, no grupos de personas. Raji et al. (2020) proponen un marco de auditoría **interna** de extremo a extremo, pensado para que las organizaciones evalúen sus propios sistemas antes de desplegarlos; esta auditoría es externa y académica, y toma de ese marco la exigencia de documentar supuestos, artefactos y responsables. Mitchell et al. (2019) proponen fichas de modelo que documentan el desempeño desagregado."),
  H2("2.4. Marco normativo"),
  P("La Recomendación de la UNESCO sobre la ética de la IA (2021) exige proporcionalidad, supervisión humana, transparencia y equidad. En Bolivia, la Constitución reconoce la acción de protección de privacidad (art. 130), pero el país no cuenta con una ley integral de protección de datos personales; la AGETIC elaboró en 2024 un anteproyecto que, según las fuentes consultadas, sigue pendiente (AGETIC, 2024). En octubre de 2025, la Cámara de Senadores aprobó el proyecto de ley 178/2024-2025 de promoción, gestión y uso de la IA y lo remitió a la Cámara de Diputados (Correo del Sur, 2025). El marco sobre quemas (DS 3973 y su abrogación) muestra que la regulación del fuego en la región es políticamente disputada."),
);

// 3. Sistema
add(
  H1("3. Descripción del sistema y objetivo"),
  H2("3.1. El sistema auditado: SAQ-M"),
  P("El SAQ-M es un sistema hipotético, pero técnicamente realista, que podría operar una autoridad forestal o una gobernación. Su flujo es el siguiente:"),
  N("**Ingesta:** recibe en cada pasada del satélite Aqua las detecciones de fuego activo MODIS publicadas por NASA FIRMS.", "flujo"),
  N("**Clasificación:** cada detección dentro del territorio vigilado se convierte en una alerta georreferenciada.", "flujo"),
  N("**Cruce:** la alerta se cruza con el catastro y los permisos de quema para identificar el predio y su titular.", "flujo"),
  N("**Decisión:** la alerta dispara (a) una inspección o un proceso sancionatorio y (b) la priorización de brigadas y recursos de combate.", "flujo"),
  P("**¿Es el SAQ-M un sistema de IA?** Según la OCDE (2024), un sistema de IA es un sistema basado en máquinas que, a partir de la entrada que recibe, infiere cómo generar salidas —predicciones, recomendaciones o decisiones— que influyen en entornos físicos o virtuales. El detector MODIS infiere la presencia de fuego a partir de radiancias mediante un algoritmo contextual (Giglio et al., 2016), y el SAQ-M convierte esa inferencia en decisiones. En cambio, el Reglamento europeo de IA aclara que su definición no cubre los sistemas basados en reglas definidas únicamente por personas para ejecutar operaciones de forma automática (Unión Europea, 2024, considerando 12), y un algoritmo de umbrales fijos podría caer en esa exclusión."),
  P("Esta auditoría adopta la primera lectura por dos razones. Primero, lo que se audita no es el detector aislado, sino el sistema sociotécnico completo: detección automática más una decisión con efectos sobre personas. Segundo, la igualdad de oportunidades se mide igual si el clasificador fue entrenado con datos o programado a mano. Quien adopte la definición estricta puede leer este trabajo como la auditoría de un sistema de decisión automatizada de alto impacto, a la que se aplican los mismos criterios."),
  H2("3.2. Objetivo del sistema y objetivo de la auditoría"),
  P("**Objetivo declarado del sistema:** reducir las quemas ilegales y la superficie quemada mediante la detección temprana y la disuasión. **Objetivo de la auditoría:** medir si el sistema distribuye su sensibilidad de forma pareja entre fuegos de distinta FRP, identificar los riesgos éticos de su despliegue y emitir una recomendación fundada sobre si debería desplegarse y para qué usos."),
  H2("3.3. Nivel de riesgo"),
  P("El sistema interviene en decisiones sancionatorias y en la asignación de recursos de emergencia, afecta derechos de propiedad y medios de vida de comunidades rurales e indígenas, y opera sobre un territorio con conflictos de tenencia documentados (Fundación Tierra, 2019). Por la magnitud del daño potencial y la asimetría de poder entre el operador y las personas afectadas, se clasifica como **sistema de alto riesgo**."),
);

// 4. Stakeholders y datos
add(
  H1("4. Partes interesadas y datos utilizados"),
  H2("4.1. Partes interesadas"),
  P("El mapa de actores es analítico: no se consultó a las comunidades ni a los productores, y sus intereses se describen a partir de fuentes secundarias. Una auditoría con fines de despliegue debería incluir esa consulta."),
  TABLE("Mapa de partes interesadas del SAQ-M.",
    ["Actor", "Interés principal", "Cómo podría afectarlo el sistema", "Poder sobre el sistema"],
    [
      ["Pequeños productores y comunidades campesinas", "Habilitar parcelas mediante chaqueo; no ser sancionados injustamente", "Si sus quemas son de baja FRP, se detectarían poco: menos sanción, pero también menos protección cuando el fuego escapa", "Bajo"],
      ["Comunidades y territorios indígenas", "Proteger su territorio y sus medios de vida", "Fuegos iniciados por terceros podrían quedar sin detectar al inicio; riesgo de atribución errónea", "Bajo"],
      ["Agroindustria y grandes propietarios", "Expandir la frontera agrícola con seguridad jurídica", "Si sus quemas son de alta FRP, quedarían más expuestas a la sanción", "Alto"],
      ["Autoridad forestal y de tierras (operador)", "Hacer cumplir la norma con recursos limitados", "Depende del sistema para priorizar; hereda su disparidad", "Alto"],
      ["Brigadas y bomberos", "Llegar a tiempo a los fuegos", "Reciben una imagen sesgada de dónde está el fuego", "Medio"],
      ["Gobiernos municipales y departamental", "Gestión de riesgos y reportes", "Sus estadísticas heredarían la subdetección", "Medio"],
      ["NASA / FIRMS (proveedor)", "Datos científicos abiertos", "Sus productos se usarían para fines no previstos", "Alto (técnico)"],
      ["Sociedad civil y academia (FAN, Fundación Tierra)", "Transparencia y conservación", "Pueden auditar si los datos y criterios son públicos", "Medio"],
      ["Ecosistema del Bosque Seco Chiquitano", "—", "Los fuegos no detectados pueden crecer y unirse", "Ninguno"],
    ], [2.2, 2.2, 3.2, 1.2], { size: 16, tight: true, note: "La relación entre la FRP de una quema y el tipo de actor es una hipótesis (A4), no un resultado de este trabajo." }),
  H2("4.2. Datos utilizados"),
  P("Las detecciones provienen de NASA FIRMS, obtenidas mediante su API de área en bloques de cinco días (NASA FIRMS, 2026), en la versión de procesamiento estándar (SP). Las huellas de los gránulos MODIS de fuego (MYD14) se obtuvieron del catálogo CMR de la NASA, sin autenticación. La zona de estudio es un rectángulo provisional de la Chiquitanía (19.0°–15.0° S, 62.5°–58.0° O) y el periodo, del 1 de julio al 31 de octubre de 2019. La Tabla 2 detalla los conteos en cada etapa, desde los datos crudos hasta los analizados."),
  TABLE("Conteos crudos, filtrados y analizados.",
    ["Etapa", "MODIS", "VIIRS", "Nota"],
    [
      ["Registros descargados", "40 641 (23 413 Aqua; 17 228 Terra)", "203 334", "MODIS_SP y VIIRS_SNPP_SP"],
      ["Tras filtros (Aqua y S-NPP, zona, type = 0, sin VIIRS de baja confianza)", "23 359 en 226 pasadas", "190 464 en 302 pasadas", "Terra se excluye por su hora de paso"],
      ["Cobertura MODIS", "338 gránulos MYD14 (168 día, 170 noche) en 276 órbitas", "—", "Huellas reales desde NASA CMR"],
      ["Pareo de pasadas", "214 órbitas pareadas; 20 881 detecciones en ellas", "214 de 302 pasadas", "Vecino temporal mutuo, |Δt| ≤ 50 min"],
      ["Eventos (unidad de análisis)", "—", "46 487 eventos", "DBSCAN por pasada, eps = 0.75 km"],
      ["Excluidos por cobertura", "—", "8 655 sin órbita Aqua pareada; 4 132 fuera de la huella", "27.5 % del total"],
      ["Analizados (observables)", "9 223 eventos detectados", "33 700 eventos", "TPR global relativa = 0.274"],
    ], [3.2, 2.6, 2.2, 2.2], { size: 16, tight: true }),
  P("Los datos no contienen información personal directa, pero sí coordenadas y horas que, cruzadas con el catastro, identifican predios y titulares (sección 7.2). Los datos sintéticos del Anexo D (20 conjuntos de ~3 200 fuegos) se usan solo para validar el instrumento."),
);

// 5. Metodología
add(
  H1("5. Metodología"),
  ...FIGURE("fig1_pipeline.png", "Flujo del instrumento de auditoría. Azul: obtención y preparación de datos; verde: construcción de la referencia Y, de la observabilidad y de la salida Ŷ; naranja: inferencia y validez."),
  H2("5.1. Formulación"),
  P("La unidad de análisis es el **evento de fuego por pasada**: un conjunto de píxeles VIIRS conectados espacialmente en una misma pasada. Para cada evento observable, Y = 1 por construcción (VIIRS lo observó) y Ŷ = 1 si MODIS Aqua lo detectó en la órbita pareada. Se escogió el evento y no el píxel porque una sola detección basta para disparar la alerta. El atributo de grupo es el cuartil de FRP del evento, con cortes fijos calculados una vez en la cohorte base (3.43, 7.60 y 21.49 MW). La FRP del evento es la suma de la de sus píxeles:"),
  EQ("FRP_evento = Σ_{i ∈ evento} FRP_i", "1"),
  P("La métrica por grupo es la TPR relativa a VIIRS, y el **estimando primario**, fijado antes de ver los resultados, es el contraste entre los cuartiles extremos:"),
  EQ("TPR_g = P( Ŷ = 1 | Y = 1, G = g )", "2"),
  EQ("C = TPR_{Q4} − TPR_{Q1}", "3"),
  P("Se reportan además la razón TPR_{Q4}/TPR_{Q1} y si el orden Q1 < Q2 < Q3 < Q4 es monótono. Se descartó la métrica Δ_EO = máx − mín de una versión anterior porque es no negativa por construcción y está sesgada hacia arriba: su intervalo «excluye el cero» incluso cuando no hay disparidad. Como Y = 1 en todos los eventos, el único error medible es el falso negativo; el estudio no mide falsas alarmas."),
  H2("5.2. Pasadas, órbitas y pareo"),
  P("FIRMS no publica un identificador de órbita, así que las pasadas VIIRS se reconstruyen con un hueco de 20 minutos entre detecciones. Las órbitas Aqua se forman a partir de los gránulos MYD14 de cinco minutos. Cada pasada VIIRS se parea con la órbita Aqua más cercana en el tiempo solo si ambas se eligen mutuamente y |Δt| ≤ 50 minutos. Se excluyó Terra porque pasa a media mañana, mientras Aqua y S-NPP pasan a primera hora de la tarde."),
  H2("5.3. Formación de eventos"),
  P("Dentro de cada pasada se aplicó DBSCAN (Ester et al., 1996) con métrica haversine, min_samples = 1 y radio eps = 0.75 km en la configuración base, del orden de la adyacencia entre píxeles VIIRS."),
  H2("5.4. Observabilidad: cobertura real de MODIS"),
  P("Un evento solo puede contarse como no detectado si MODIS efectivamente observó su ubicación. Un evento se considera **observable** si su centroide cae dentro de la huella de algún gránulo MYD14 de la órbita pareada. Este criterio no depende de que MODIS haya detectado algo: una versión anterior consideraba observable un evento si había alguna detección MODIS a ≤ 150 km, lo que condicionaba la muestra al resultado. El tamaño del píxel MODIS en el lugar de cada evento se calcula con un modelo de geometría orbital: a partir de la distancia transversal del evento a la traza del satélite (h = 705 km, ángulo máximo de barrido 55°) se obtienen el ángulo de visión θ y las dimensiones scan y track del píxel. Validado contra las detecciones reales, el modelo reproduce el scan reportado por FIRMS con un error mediano de 0.025 km, por debajo del redondeo de FIRMS (0.1 km)."),
  H2("5.5. Construcción de Ŷ: solapamiento de huellas"),
  P("Cada detección representa un rectángulo en el terreno de dimensiones scan × track, no un punto. Las diferencias de coordenadas se convierten a kilómetros con una aproximación equirrectangular local:"),
  EQ("Δx = R · cos(φ̄) · Δλ ,   Δy = R · Δφ", "4"),
  P("donde R = 6371.0088 km y φ̄ es la latitud media del par. Un evento se considera detectado si algún píxel MODIS de la órbita pareada se solapa con algún píxel VIIRS del evento según la regla del rectángulo, donde s y t son scan y track de cada sensor y ε = 0.1 km es la tolerancia por error de geolocalización:"),
  EQ("|Δx| ≤ k·(s_M + s_V)/2 + ε   y   |Δy| ≤ k·(t_M + t_V)/2 + ε", "5"),
  P("La regla alternativa del círculo usa la suma de las semidiagonales, ½√(s² + t²), de ambos píxeles. El multiplicador k (0.75; 1.0; 1.5) se somete a sensibilidad."),
  H2("5.6. Inferencia"),
  P("Los eventos no son independientes: comparten día (nubes, humo, geometría orbital) y lugar (un mismo frente de fuego se observa varios días). El intervalo primario se obtiene por **bootstrap bidireccional** (Owen, 2007): en cada una de 1000 réplicas se remuestrean de forma independiente los 118 días y las 69 celdas espaciales de 0.5°, y cada evento recibe el peso w_día · w_celda. Se reportan también los bootstraps solo por días (Künsch, 1989) y solo por celdas. Se fijó de antemano un **umbral de relevancia** δ = 0.10: la disparidad se considera material si el límite inferior del IC 95 % de C supera δ. El umbral es una decisión normativa, no estadística: una diferencia de sensibilidad menor a diez puntos se juzgó operativamente tolerable."),
  P("Se añaden dos análisis secundarios. El **contraste intra-estrato** compara eventos de Q1 y Q4 vistos en la misma pasada y la misma celda, promediado con pesos de Mantel-Haenszel; elimina la parte de la brecha debida a que los fuegos de alta FRP se concentren en pasadas o zonas favorables. La **prueba de permutación** reordena las etiquetas de cuartil dentro de cada estrato pasada × celda (2000 réplicas). Con un efecto de esta magnitud, el p-valor alcanzará su mínimo posible; la información relevante está en el tamaño del efecto y su intervalo."),
  H2("5.7. Sensibilidad con cortes y criterio fijos"),
  P("Se evaluaron 22 configuraciones: 18 de la malla regla de solapamiento × k × eps, dos ventanas de pareo más estrictas (|Δt| ≤ 30 y ≤ 40 min), un hueco de separación de pasadas de 30 min y la inclusión de píxeles VIIRS de baja confianza. En todas se usan los mismos cortes de FRP en MW, de modo que Q1 significa lo mismo en cada configuración. El criterio de robustez se fijó de antemano: C es material (IC 95 % bajo > δ) y el orden Q1 < Q2 < Q3 < Q4 se mantiene. Se evaluó además C en subconjuntos de la cohorte base: |Δt| ≤ 20 y ≤ 30 min, día, noche, píxel MODIS ≤ 1.5 y > 1.5 km y cada mes."),
  H2("5.8. Validación del instrumento"),
  P("Antes de interpretar los datos reales, el instrumento se probó con datos sintéticos en formato FIRMS, generados con geometría orbital realista y un sesgo conocido: P(detección) = σ(−1.2 + 1.4·log₁₀FRP − 0.55·(scan − 1)). Una sola réplica no basta, porque su valor realizado se aleja del verdadero por azar; se generaron 20 conjuntos con semillas distintas, se corrió el pipeline completo en cada uno y se midieron el sesgo de C, la cobertura del IC 95 % y la recuperación del orden de los grupos (Anexo D)."),
  H2("5.9. Diagnósticos y modelo explicativo"),
  P("Se evaluaron la composición de los eventos sin cobertura, el desfase temporal entre satélites y la confusión día/noche. Se ajustó además un modelo logístico con errores estándar agrupados por día:"),
  EQ("logit P(Ŷ = 1) = β₀ + β₁·log₁₀(FRP) + β₂·scan_M + β₃·noche + β₄·|Δt|/10", "6"),
  P("Del modelo se deriva el umbral FRP₅₀, la potencia a la que la detección tiene probabilidad 0.5, evaluado con Δt = 0 para no mezclar el umbral del sensor con el desfase entre satélites: FRP₅₀ = 10^{−(β₀ + β₂·scan + β₃·noche)/β₁}. Su IC 95 % se obtiene por bootstrap de días reajustando el modelo en cada réplica. El modelo es **asociativo**: describe cómo varía la detección con la FRP y la geometría, no establece relaciones causales."),
  H2("5.10. Corrección IPW como diagnóstico retrospectivo"),
  P("Si los recursos se asignan en proporción a los fuegos detectados, se reproduce la disparidad. Se evaluó una corrección por ponderación inversa (Horvitz y Thompson, 1952): cada detección pesa 1/P̂(detección | FRP, scan, noche). La distorsión se mide con la distancia de variación total entre la distribución real de eventos por cuartil, p, y la estimada, p̂:"),
  EQ("DVT = ½ · Σ_g | p̂_g − p_g |", "7"),
  P("La corrección **no es desplegable** en un sistema solo-MODIS: P̂ se ajusta con etiquetas VIIRS (hace falta saber qué fuegos no detectó MODIS) y el peso usa la FRP de VIIRS. Si esas etiquetas existieran en operación, la solución sería usar VIIRS. Por eso se presenta como diagnóstico de auditoría: cuánto de la distorsión sería recuperable y a qué costo. La validación es temporal hacia adelante (ajuste en julio–agosto, evaluación en septiembre–octubre, y cadena mes a mes) e incluye calibración (AUC, Brier, intercepto y pendiente de calibración), distribución de pesos, tamaño efectivo de muestra de Kish y sensibilidad al recorte de P̂ (0.005 a 0.10). El IC 95 % se obtiene por bootstrap de días reajustando el modelo."),
  TABLE("Supuestos declarados de la auditoría.",
    ["Id.", "Supuesto", "Riesgo si es falso", "Tratamiento"],
    [
      ["A1", "VIIRS S-NPP es una referencia válida", "Se mide sensibilidad relativa a VIIRS, no absoluta", "Declarado; la TPR absoluta sería menor"],
      ["A2", "Geometría del píxel según el modelo orbital", "Error en el solapamiento", "Validado (error mediano 0.025 km) y regla del círculo como alternativa"],
      ["A3", "Observable si el evento cae en la huella MYD14 de la órbita pareada", "Exclusión no aleatoria", "Comparación de excluidos y TPR operativa (6.5)"],
      ["A4", "La FRP baja se asocia con tipos de actor (p. ej., pequeños productores)", "La disparidad no se traduce en disparidad social", "No evaluado; limitación principal (7.1)"],
      ["A5", "Fuegos bajo nubes o humo son invisibles a ambos", "Datos faltantes no al azar", "Límite epistémico declarado"],
    ], [0.6, 2.8, 2.8, 2.8]),
);

// 6. Resultados
add(
  H1("6. Resultados"),
  H2("6.1. Descripción de los datos"),
  P("Se formaron 46 487 eventos (27 871 diurnos y 18 616 nocturnos). De ellos, 8 655 (18.6 %) pertenecen a pasadas VIIRS sin órbita Aqua pareada y 4 132 (8.9 %) caen fuera de la huella MYD14, de modo que quedaron 33 700 eventos observables (72.5 %). Todas las 20 881 detecciones MODIS de las órbitas pareadas caen dentro de las huellas, y ningún evento detectado quedó fuera de la cobertura, lo que confirma la consistencia entre gránulos y detecciones. El desfase entre pasadas pareadas tiene una mediana de 20.5 minutos (máximo: 47 minutos). La mediana del tamaño de evento es de 2 píxeles VIIRS (máximo: 578) y la FRP mediana de los eventos observables es de 7.6 MW. La FRP está asociada con el número de píxeles del evento (ρ de Spearman = 0.668), pero no equivale a su área (Figura 2)."),
  ...FIGURE("fig2_eda.png", "Análisis exploratorio. Arriba: hora de adquisición por sensor (UTC), desfase entre pasadas pareadas y tamaño de píxel. Abajo: distribución de la FRP por evento, tamaño de los eventos y mapa de detecciones en la zona de estudio."),
  H2("6.2. Sensibilidad relativa por cuartil de FRP"),
  P("En conjunto, el sistema detecta el 27.4 % de los eventos observables (9223 de 33 700). Esa tasa global oculta una fuerte disparidad: la TPR relativa crece de forma monótona con la FRP, desde el 3.6 % en el cuartil inferior hasta el 62.8 % en el superior (Tabla 4, Figura 3a)."),
  TABLE("TPR relativa a VIIRS por cuartil de FRP (configuración base; IC 95 % por bootstrap de días, 118 bloques).",
    ["Cuartil de FRP", "Eventos", "Detectados", "TPR", "IC 95 %"],
    [
      ["Q1 (≤ 3.43 MW)", "8437", "304", "0.036", "[0.028; 0.046]"],
      ["Q2 (3.43–7.60 MW)", "8422", "1187", "0.141", "[0.113; 0.175]"],
      ["Q3 (7.60–21.49 MW)", "8416", "2442", "0.290", "[0.246; 0.339]"],
      ["Q4 (> 21.49 MW)", "8425", "5290", "0.628", "[0.577; 0.678]"],
    ], [3, 1.3, 1.3, 1.2, 2]),
  TABLE("Estimando primario y análisis secundarios.",
    ["Análisis", "Estimación", "IC 95 %", "Lectura"],
    [
      ["**C = TPR(Q4) − TPR(Q1)**, bootstrap día × celda (primario)", "**0.592**", "**[0.537; 0.641]**", "Material: IC bajo > δ = 0.10"],
      ["C, bootstrap solo por días", "0.592", "[0.545; 0.631]", "—"],
      ["C, bootstrap solo por celdas", "0.592", "[0.570; 0.614]", "—"],
      ["Razón TPR(Q4)/TPR(Q1)", "17.4", "[13.4; 23.0]", "Orden Q1 < Q2 < Q3 < Q4 monótono"],
      ["C intra-estrato (misma pasada y celda; 1334 estratos)", "0.498", "[0.444; 0.550]", "Persiste al comparar eventos en las mismas condiciones"],
      ["Permutación estratificada (2000 réplicas)", "p = 0.0005", "—", "p mínimo alcanzable; ver el tamaño del efecto"],
    ], [3.6, 1.3, 1.6, 2.6], { size: 17 }),
  P("El contraste primario es de 0.592 y su intervalo queda muy por encima del umbral de relevancia. El bootstrap bidireccional es el más ancho de los tres esquemas, como se espera al considerar a la vez la dependencia temporal y la espacial. Al comparar solo eventos de Q1 y Q4 observados en la misma pasada y la misma celda, el contraste baja a 0.498: unos 0.09 puntos de la brecha se asocian a que los eventos de alta FRP se concentran en pasadas o zonas con mejores condiciones de observación, y el resto persiste dentro de condiciones comparables."),
  ...FIGURE("fig3_tpr.png", "(a) TPR relativa por cuartil de FRP con IC 95 %. (b) TPR por cuartil dentro de cada estrato de tamaño de píxel MODIS: el gradiente persiste en los tres estratos, y la geometría añade una penalización propia."),
  H2("6.3. Geometría del sensor"),
  P("Si los fuegos de baja FRP cayeran sobre todo en los bordes de la franja, el gradiente podría deberse a la geometría. La Tabla 6 muestra que el gradiente aparece dentro de los tres estratos de tamaño de píxel. La geometría agrega un efecto propio: en el borde de la franja, incluso los eventos de Q4 se detectan solo el 41.8 % de las veces."),
  TABLE("TPR por cuartil de FRP dentro de cada estrato de tamaño de píxel MODIS.",
    ["Estrato (scan MODIS)", "Eventos", "Q1", "Q2", "Q3", "Q4", "Q4 − Q1"],
    [
      ["≤ 1.5 km (cerca del nadir)", "14 262", "0.059", "0.221", "0.429", "0.763", "0.703"],
      ["1.5–3 km", "12 774", "0.023", "0.096", "0.231", "0.599", "0.576"],
      ["> 3 km (borde de franja)", "6 194", "0.014", "0.054", "0.091", "0.418", "0.404"],
    ], [2.8, 1.1, .9, .9, .9, .9, 1.2], { note: "470 eventos observables sin estimación de geometría no se asignan a estrato." }),
  H2("6.4. Día y noche"),
  P("La TPR es de 0.380 de día (IC 95 % [0.335; 0.424]) y de 0.119 de noche ([0.099; 0.144]). Los eventos nocturnos tienen menor FRP (mediana de 3.7 MW frente a 11.8 MW) y el 77 % del cuartil Q1 son eventos nocturnos, así que parte del bajo desempeño en Q1 se asocia a la noche. Aun así, el contraste persiste dentro de cada momento: 0.541 [0.488; 0.594] de día y 0.537 [0.455; 0.617] de noche (Anexo C)."),
  H2("6.5. Robustez y validez"),
  P("**Sensibilidad.** El criterio prerregistrado se cumple en **22 de 22** configuraciones, con C entre 0.577 y 0.614 (Figura 4; Anexo B). La variante con hueco de pasadas de 30 minutos dio un resultado idéntico al de la base, porque las órbitas están separadas por ~100 minutos: la definición de pasada no es frágil. Las ventanas de pareo de 30 y 40 minutos reducen la muestra a 23 820 y 30 093 eventos sin cambiar la conclusión (C = 0.582 y 0.584). En los once subconjuntos de la cohorte base, C supera δ y el orden se mantiene; el menor valor corresponde a octubre (0.487 [0.368; 0.596]; n = 2877)."),
  ...FIGURE("fig5_sens.png", "Contraste C e IC 95 % (bootstrap día × celda) en las 22 configuraciones de sensibilidad, con los mismos cortes de FRP. En naranja, la configuración base. La línea discontinua marca el umbral de relevancia δ = 0.10.", 0.85),
  P("**Validación del instrumento.** En las 20 réplicas sintéticas, el instrumento subestimó C en 0.041 en promedio (IC 95 % del sesgo [−0.049; −0.032]; atenuación media 0.89), recuperó el orden de los cuatro grupos en las 20 y su IC 95 % contuvo el valor verdadero en el 95 % de los casos. El instrumento es, por tanto, levemente conservador: si el sesgo de atenuación fuese similar en los datos reales, el contraste real estaría más cerca de 0.66 que de 0.59. El IC bidireccional resultó más ancho que la variabilidad real entre réplicas (error estándar implícito 0.041 frente a 0.023); en datos sintéticos sin correlación espacial eso es esperable, y en los reales esa holgura protege contra la dependencia espacial."),
  P("**Observabilidad.** Los eventos sin órbita Aqua pareada tienen FRP mediana mayor (9.4 MW) que los analizados (7.6 MW), y los que caen fuera de la huella, menor (7.1 MW) y más nocturna (52 %). La proporción de eventos observables es algo mayor en Q1 (76.0 %) que en Q4 (70.9 %): la cobertura no explica la brecha. Si se cuentan todos los eventos y los no observables como no detectados, se obtiene la **TPR operativa**, la que experimentaría quien dependa del sistema: 2.7 % en Q1 y 44.5 % en Q4 (Anexo E)."),
  P("**Desfase temporal.** La TPR bruta no decrece con |Δt| y sube en el tramo de 40–50 minutos, donde la FRP mediana también es mayor (10.7 MW). Ajustando por FRP, geometría y noche, el desfase no tiene un efecto significativo (OR por 10 minutos = 1.08, p = 0.11). Con |Δt| ≤ 20 minutos, C = 0.604 [0.536; 0.667]."),
  P("**Métrica secundaria.** El 18.7 % de las detecciones MODIS de las órbitas analizadas (3914 de 20 881) no tiene un píxel VIIRS coincidente. Esta cifra mide **no correspondencia entre sensores** y no es una tasa de falsos positivos: puede deberse a falsas alarmas de MODIS, a fuegos que cambiaron entre pasadas o a píxeles VIIRS de baja confianza excluidos, y el diseño no permite separar esas causas."),
  H2("6.6. Modelo explicativo"),
  P("En el modelo logístico (Tabla 7), cada orden de magnitud de FRP multiplica las odds de detección por 12.0; cada kilómetro adicional de tamaño de píxel las multiplica por 0.47; y la noche, por 0.53. El desfase temporal no es significativo."),
  TABLE("Regresión logística de la detección (n = 33 230 eventos con geometría estimada; errores estándar agrupados por día).",
    ["Variable", "Coef.", "E.E.", "z", "p", "Odds ratio [IC 95 %]"],
    [
      ["Intercepto", "−2.251", "0.202", "−11.13", "< 0.001", "0.105 [0.071; 0.157]"],
      ["log₁₀(FRP)", "2.486", "0.072", "34.61", "< 0.001", "12.02 [10.44; 13.84]"],
      ["Scan MODIS (km)", "−0.746", "0.071", "−10.55", "< 0.001", "0.474 [0.413; 0.545]"],
      ["Noche", "−0.641", "0.096", "−6.68", "< 0.001", "0.527 [0.437; 0.636]"],
      ["|Δt| / 10 min", "0.075", "0.048", "1.59", "0.113", "1.078 [0.982; 1.184]"],
    ], [2.2, 1, 1, 1, 1, 2.6]),
  TABLE("Umbral FRP₅₀ (Δt = 0) con IC 95 % por bootstrap de días.",
    ["Condición", "Scan 1.0 km (nadir)", "Scan 2.0 km", "Scan 3.5 km (borde)"],
    [["Día", "16.0 [11.9; 20.8] MW", "32.0 [24.5; 40.7] MW", "90.3 [66.7; 133.1] MW"], ["Noche", "29.1 [20.9; 37.3] MW", "58.0 [43.6; 75.7] MW", "163.5 [120.1; 243.2] MW"]],
    [1.4, 2.4, 2.4, 2.6], { note: "Referencia: percentiles de FRP de los eventos observables: P25 = 3.4, P50 = 7.6, P75 = 21.5, P90 = 65.2 MW." }),
  P("**El dato central para la discusión ética:** incluso en las mejores condiciones de observación (de día y en el nadir), el 69.4 % de los eventos tiene una FRP inferior a FRP₅₀. De noche y en el borde de la franja, el umbral (163.5 MW) supera el percentil 90 (Figura 5)."),
  ...FIGURE("fig4_diag.png", "Izquierda: probabilidad de detección observada (puntos) y modelada (líneas) según la FRP, de día y de noche; la línea vertical marca la FRP mediana de los eventos. Derecha: curva de detección diurna para tres tamaños de píxel MODIS.", 0.8),
  H2N("6.7. Corrección IPW: qué se puede recuperar"),
  P("Si los recursos se asignaran en proporción a lo que el sistema detecta, en septiembre–octubre el cuartil Q4 recibiría el 57.5 % de la atención, aunque reúne el 25 % de los eventos, y Q1 apenas el 2.8 % (DVT = 0.333; IC 95 % [0.289; 0.380]). El modelo de P̂, ajustado en julio–agosto, ordena bien los eventos en el periodo de prueba (AUC = 0.856; Brier skill = 0.33), pero **sobreestima la detección**: intercepto de calibración −0.27 y pendiente 0.93, con peor ajuste en octubre (pendiente 0.73). Para un mismo evento, MODIS detectó menos en septiembre–octubre que en julio–agosto, un cambio temporal que una partición aleatoria de días no habría revelado."),
  TABLE("Corrección IPW (ajuste jul–ago, evaluación sep–oct, P̂ recortada en 0.02; IC 95 % por bootstrap de días con reajuste).",
    ["Indicador", "Estimación", "IC 95 %"],
    [
      ["DVT sin corrección", "0.333", "[0.289; 0.380]"],
      ["DVT con IPW", "0.074", "[0.037; 0.126]"],
      ["Reducción de la distorsión", "78 %", "[65 %; 88 %]"],
      ["Total de eventos estimado / real", "0.79", "[0.61; 1.03]"],
      ["Eventos de Q1 estimados / reales", "0.55", "[0.33; 0.86]"],
    ], [4, 2, 2.5]),
  P("La corrección recupera bien la **forma** de la distribución, pero no los **conteos**: el total queda 21 % por debajo y Q1, 45 % por debajo. El recorte de P̂ define un compromiso: con un recorte de 0.005 se recupera el 61 % de Q1 con un tamaño efectivo de 66 detecciones; con 0.10, el 29 % con 141. La estimación de Q1 descansa en 147 detecciones para reconstruir unos 4400 eventos (Anexo E). Lo que el sistema casi nunca ve no puede reconstruirse con precisión reponderando lo poco que ve (Figura 6)."),
  ...FIGURE("fig6_mitig.png", "(a) Calibración de P̂ en septiembre–octubre para el modelo ajustado en julio–agosto: la curva bajo la diagonal indica sobreestimación. (b) Participación de cada cuartil de FRP según la referencia VIIRS, según lo que ve el sistema y tras la corrección IPW (IC 95 % por bootstrap de días).", 0.9),
);

// 7. Discusión ética
add(
  H1("7. Discusión ética"),
  H2("7.1. Sesgos y análisis de equidad"),
  P("Respecto de PI1, la sensibilidad del sistema relativa a VIIRS es muy desigual entre cuartiles de FRP. Respecto de PI2, la disparidad **persiste tras los controles evaluados**: cobertura real del sensor, tamaño del píxel, día y noche, desfase entre satélites, comparación dentro de la misma pasada y zona, y 22 variantes de las decisiones del analista. No se evaluaron otros factores que podrían contribuir: nubosidad y humo más allá de lo que comparten los eventos de una misma pasada, tipo de cobertura del suelo, tipo de quema (agrícola o incendio forestal), duración del fuego, saturación del sensor y errores de geolocalización mayores a los supuestos. La persistencia tras los controles no demuestra que la FRP **cause** la diferencia; muestra que la diferencia no se explica por los factores evaluados."),
  P("La lectura más precisa es una **disparidad técnica de sensibilidad relativa MODIS–VIIRS según la FRP**. En términos de Suresh y Guttag (2021), corresponde a un **sesgo de medición**: el instrumento mide con distinta fidelidad a distintos tipos de fuego. Se suma un **sesgo de agregación**, porque una tasa global de 27.4 % oculta un rango de 3.6 % a 62.8 %. La referencia VIIRS tampoco es perfecta (A1): también pierde fuegos de muy baja FRP, por lo que la sensibilidad absoluta de MODIS para esos fuegos sería todavía menor."),
  P("La elección de la igualdad de oportunidades se justifica porque el daño que importa en este uso es el falso negativo: un fuego real que el sistema ignora. Como se explicó en 2.2, los resultados de imposibilidad de Kleinberg et al. (2017) y Chouldechova (2017) no se aplican a este diseño, que no mide falsas alarmas ni calibración. Lo que sí puede afirmarse es que la disparidad nace de la resolución del sensor y no de un umbral ajustable por el operador: MODIS aplica un algoritmo fijo, y ningún ajuste del SAQ-M sobre sus salidas puede crear detecciones que el sensor no produjo. Bajar umbrales en el algoritmo, si fuera posible, aumentaría también las falsas alarmas, un costo que este estudio no puede cuantificar."),
  P("La disparidad tiene un **doble filo** que depende del uso. Si el sistema sirve para sancionar, las quemas de baja FRP quedan menos expuestas y la sanción se concentra en las de alta FRP. Si sirve para proteger —enviar brigadas, priorizar ayuda—, las zonas con fuegos de baja FRP quedan desatendidas aunque esos fuegos puedan crecer y unirse. Por eso la auditoría no puede juzgar el algoritmo aislado, sino el algoritmo dentro de su uso."),
  P("**Limitación principal (A4): la equidad social no fue evaluada.** Los cuartiles de FRP son niveles físicos de intensidad, no grupos humanos. Este trabajo no demuestra discriminación contra pequeños productores, comunidades indígenas ni ningún otro grupo. El vínculo entre quemas de baja FRP y pequeños productores es plausible —el chaqueo tradicional fue defendido públicamente con el argumento de que las familias pequeñas dependen de él (Los Tiempos, 2019)—, pero evaluarlo exige cruzar los eventos con datos de tenencia y uso del suelo, como los de Fundación Tierra (2019) o la cobertura MCD12Q1 (Friedl y Sulla-Menashe, 2019), y consultar a los actores. Mientras eso no se haga, el término «discriminación» no corresponde."),
  H2("7.2. Privacidad"),
  P("Las detecciones FIRMS son datos ambientales públicos, pero una coordenada y una hora, cruzadas con el catastro, identifican un predio y, con él, a una persona o comunidad. El SAQ-M transforma datos ambientales en **datos personales inferidos** y somete el territorio rural a una vigilancia continua, sin consentimiento posible y sin que las personas sepan cuándo son observadas. El riesgo se agrava porque Bolivia no tiene una ley integral de protección de datos ni una autoridad de control (AGETIC, 2024), y solo cuenta con la garantía constitucional del artículo 130."),
  P("Medidas mínimas exigibles: (i) **minimización**: cruzar con el catastro solo las alertas que pasan a verificación; (ii) **retención limitada** de los cruces predio-alerta; (iii) **registro de accesos** auditable; (iv) **publicación agregada**, sin identificar predios; y (v) **notificación** al titular, con acceso a la evidencia, antes de cualquier acto administrativo. Estas medidas están implementadas como prototipo y probadas con pruebas automatizadas (sección 8.1), y se analizan en una evaluación de impacto en protección de datos; no se validaron con una institución ni con las personas afectadas."),
  H2("7.3. Explicabilidad"),
  P("El detector MODIS no es una caja negra: su algoritmo está documentado (Giglio et al., 2016). El problema de explicabilidad está en el uso: ni el operador ni la persona afectada saben qué probabilidad tenía el sistema de ver un fuego concreto. La auditoría aporta una **explicación global**, asociativa y verificable: la curva de detección y el umbral FRP₅₀ (Tablas 7 y 8). Se propone que cada alerta incluya una **explicación local** —hora, tamaño de píxel, FRP estimada y probabilidad de detección según el modelo—, de modo que la persona afectada pueda impugnarla con fundamento. Esa explicación local está implementada como **ficha de alerta** (sección 8.1), pero no se validó con inspectores ni con titulares."),
  P("Una implicación es especialmente importante: **la ausencia de alerta no es evidencia de ausencia de fuego**. Con FRP₅₀ = 16 MW en el mejor caso, la falta de detección no puede usarse para acreditar el cumplimiento de un predio ni para cerrar una investigación."),
  H2("7.4. Supervisión humana"),
  P("Ninguna sanción puede basarse únicamente en una alerta. Se propone un esquema diferenciado: **humano en el circuito** para toda decisión sancionatoria, con verificación de campo obligatoria; y **humano sobre el circuito** para la priorización de brigadas, con revisión periódica de la distribución geográfica de los recursos. Existe un riesgo documentado de **sesgo de automatización** (Parasuraman y Manzey, 2010): los operadores tienden a confiar en exceso en las salidas automáticas y a no buscar lo que el sistema no muestra. La supervisión debe incluir búsqueda activa en las zonas de baja probabilidad de detección."),
  H2("7.5. Seguridad"),
  P("Se identifican cuatro riesgos de seguridad y robustez:"),
  B("**Dependencia de un solo sensor.** Durante la descarga de datos, FIRMS anunció que la entrega de nuevas observaciones del satélite Terra cesará el 1 de diciembre de 2026 (NASA FIRMS, 2026). Un sistema atado a un solo sensor tiene un riesgo operativo explícito."),
  B("**Evasión estratégica.** Como la detección es peor de noche y en el borde de la franja, y las horas de paso son públicas, un actor informado podría quemar cuando el sistema detecta peor."),
  B("**Datos faltantes no aleatorios (A5).** Nubes y humo ocultan fuegos a ambos sensores, justo en los episodios más graves."),
  B("**Deriva temporal.** La calibración del modelo de detección cambió entre julio–agosto y septiembre–octubre (6.7): cualquier corrección o umbral fijado en un periodo puede dejar de ser válido en el siguiente."),
  H2("7.6. Responsabilidad"),
  P("La cadena de responsabilidad debe ser explícita. El proveedor de datos (NASA) publica productos científicos sin garantía para usos sancionatorios. El operador responde por la decisión de usar el sistema y por sus consecuencias. El inspector responde por la verificación de campo. Se requiere un **registro auditable** de cada alerta y de la decisión tomada, un **procedimiento de apelación** con plazos y acceso a la evidencia, **reauditorías periódicas** con publicación de resultados, y la atribución clara de quién responde por una sanción basada en una alerta errónea o por un fuego no detectado que escaló. Estos mecanismos existen como prototipo probado y documentado (sección 8.1 y Anexo H); su adopción real requiere una institución que los opere y los valide."),
  H2("7.7. Impacto social"),
  P("El impacto más directo es **distributivo**: un sistema que ve el 63 % de los eventos de mayor FRP y el 4 % de los de menor FRP dirige la atención del Estado hacia un tipo de fuego y la retira de otro. Si se usara para asignar recursos sin corrección, el 57 % de la atención iría a un cuartil que reúne el 25 % de los eventos. Si, como se hipotetiza (A4), las quemas de baja FRP se concentraran en actores con menos recursos, esa redistribución técnica tendría efectos sociales; este trabajo no lo comprobó. El impacto ambiental también es relevante: los fuegos no detectados pueden escapar y sumarse a grandes incendios. Un sistema que se presenta como neutral por ser «satelital» puede además dar legitimidad técnica a decisiones políticamente disputadas (DS 3973, 2019; DS 4333, 2020)."),
  H2("7.8. Matriz de riesgos"),
  TABLE("Matriz de riesgos del despliegue del SAQ-M (P: probabilidad; I: impacto; A: alto; M: medio; B: bajo).",
    ["Riesgo", "P", "I", "Nivel", "Mitigación (sección 8)"],
    [
      ["Subdetección sistemática de fuegos de baja FRP (medida)", "A", "A", "Crítico", "M2, M4"],
      ["Sanción basada en una alerta errónea", "M", "A", "Alto", "M3, M5"],
      ["Uso de la no detección como prueba de cumplimiento", "M", "A", "Alto", "M3, M4"],
      ["Distorsión en la asignación de brigadas y ayuda", "A", "A", "Crítico", "M1, M2"],
      ["Reidentificación de titulares y vigilancia masiva", "A", "M", "Alto", "M6"],
      ["Evasión estratégica (quemar de noche o fuera de las pasadas)", "M", "M", "Medio", "M2, M3"],
      ["Discontinuidad del sensor o deriva de su desempeño", "M", "A", "Alto", "M2, M5"],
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
      ["M1", "Diagnóstico IPW de la distorsión en cualquier estadística o asignación derivada del sistema, en auditorías retrospectivas con referencia VIIRS", "Distorsión distributiva", "**Medida (retrospectiva):** DVT de 0.333 a 0.074 (−78 %), pero Q1 recuperado al 55 %; no desplegable sin etiquetas VIIRS"],
      ["M2", "Fusión de sensores: VIIRS S-NPP y NOAA-20 (375 m) como fuente primaria y MODIS como complemento", "Subdetección; dependencia de un sensor; evasión", "Indirecta: VIIRS detecta mejor los fuegos pequeños (Schroeder et al., 2014). No medida aquí"],
      ["M3", "Protocolo: ninguna sanción sin verificación de campo; búsqueda activa en zonas de baja probabilidad de detección", "Alertas erróneas; no detección como prueba; sesgo de automatización", "Procedimiento implementado y probado (controles C1–C4); sin piloto con inspectores"],
      ["M4", "Mapas públicos de probabilidad de detección por hora y geometría; explicación local en cada alerta", "Opacidad; uso indebido de la no detección", "Ficha de alerta y mapa de detectabilidad implementados con datos reales; no validados con usuarios"],
      ["M5", "Gobernanza: ficha de modelo, registro auditable, apelación y reauditoría por temporada con criterios fijados de antemano", "Responsabilidad difusa; deriva", "Registro encadenado, RACI, umbrales de reauditoría e incidentes implementados o documentados; sin institución que los opere"],
      ["M6", "Privacidad: minimización del cruce con el catastro, retención limitada, publicación agregada y notificación al titular", "Reidentificación; vigilancia", "Bóveda con retención y borrado probada; evaluación de impacto en borrador; falta revisión legal y cifrado"],
    ], [0.6, 3.2, 2.2, 3.2], { size: 17 }),
  P("Las medidas no son equivalentes. M1 no corrige la **detección individual**: un fuego que el sistema no ve sigue sin generar alerta, y la corrección estadística solo es posible donde existe una referencia mejor. Solo M2 actúa sobre la causa técnica (la resolución del sensor), y por eso es la recomendación prioritaria. M3 a M6 son condiciones de legitimidad: sin ellas, incluso un detector perfecto sería inaceptable para sancionar. M1 tiene evidencia cuantitativa; M3 a M6 están implementadas como prototipo y probadas (sección 8.1), lo que demuestra que son técnicamente realizables, pero no que funcionen en una institución real; M2 no se evaluó."),
  H2("8.1. Prototipo de gobernanza: implementado, probado, no validado"),
  P("Para no dejar las medidas M3 a M6 solo como recomendaciones, se implementó un prototipo de la capa de gobernanza del SAQ-M (carpeta gobernanza/ del repositorio) y se probaron sus controles con 15 pruebas automatizadas. El procedimiento de verificación, notificación y apelación es una máquina de estados que hace cumplir seis controles: **C1**, ninguna decisión sin verificación de campo con evidencia mínima; **C2**, quien verifica no decide y quien resuelve una apelación no participó antes; **C3**, el sistema nunca certifica cumplimiento por ausencia de alertas; **C4**, no se decide antes de que venza el plazo de apelación ni se apela después; **C5**, el catastro solo se consulta por roles autorizados y en casos en verificación; y **C6**, los datos personales viven en una bóveda separada y se borran al vencer la retención. Cada acción, permitida o denegada, queda en un registro de auditoría encadenado por hash, de modo que cualquier alteración o borrado se detecta."),
  P("Cada alerta va acompañada de una **ficha** generada por código: la huella del píxel, la corroboración con VIIRS, la FRP₅₀ en esa geometría con su IC 95 %, la probabilidad de detectar fuegos de 5, 10 y 50 MW, y avisos fijos de uso (Tabla 12). Aplicada a la pasada con más alertas de la temporada (16 de agosto de 2019, 1167 alertas), el 77 % de las alertas fue corroborado por VIIRS y el 23 % no. El mapa de detectabilidad (Figura 7) muestra por qué la ausencia de alerta no informa lo mismo en todas las pasadas: en esa pasada diurna cerca del nadir, la FRP₅₀ es de 16–22 MW en toda la zona; en la pasada nocturna más desfavorable, solo la mitad de la zona queda cubierta y la FRP₅₀ supera los 120 MW (mediana de 222 MW, una extrapolación hacia el borde del rango del modelo)."),
  TABLE("Ejemplo real de ficha de alerta (pasada del 16/08/2019, 17:51 UTC).",
    ["Campo", "Contenido"],
    [
      ["Identificador y estado", "SAQ-6C4DC1B1CF · EMITIDA"],
      ["Ubicación pública", "−18.9; −59.1 (redondeada a 0.1°, ~11 km; la exacta solo es interna y su acceso se registra)"],
      ["Huella", "1.1 × 1.1 km: el fuego puede estar en cualquier punto de este rectángulo"],
      ["Señal", "FRP MODIS 26.3 MW; confianza MODIS 83"],
      ["Corroboración", "Corroborada por VIIRS (2 píxeles)"],
      ["Detectabilidad local", "FRP₅₀ = 17.2 MW [13.3; 22.4]; P(detección) 21 % para 5 MW, 36 % para 10 MW y 76 % para 50 MW"],
      ["Uso permitido / prohibido", "Priorización y verificación de campo / sanción automática y prueba de cumplimiento por ausencia de alerta"],
      ["Avisos", "No prueba infracción ni autoría; requiere verificación; la ausencia de alerta no prueba ausencia de fuego"],
    ], [2.4, 6.6], { leftAll: true, size: 17 }),
  ...FIGURE("fig7_mapa.png", "Mapa de detectabilidad: FRP necesaria para que el sistema detecte la mitad de los fuegos, según la geometría real de cada pasada (huellas MYD14 y modelo orbital). (a) Pasada diurna con más alertas de la temporada. (b) Pasada nocturna más desfavorable para la zona; en gris, la parte no observada.", 0.95),
  TABLE("Estado de los controles de gobernanza tras la corrección.",
    ["Control", "Implementado", "Probado", "Validado institucionalmente"],
    [
      ["Verificación de campo con evidencia (C1)", "Sí", "Sí", "No"],
      ["Separación de funciones (C2)", "Sí", "Sí", "No"],
      ["Bloqueo de la certificación por ausencia de alerta (C3)", "Sí", "Sí", "No"],
      ["Plazos de apelación (C4)", "Sí", "Sí", "No (plazos propuestos)"],
      ["Acceso restringido y registrado al catastro (C5)", "Sí", "Sí", "No"],
      ["Bóveda, retención y borrado (C6)", "Sí", "Sí", "No (sin cifrado ni revisión legal)"],
      ["Registro de auditoría a prueba de manipulación", "Sí", "Sí", "No"],
      ["Ficha de alerta con incertidumbre (explicación local)", "Sí", "Sí, con datos reales", "No (sin prueba con usuarios)"],
      ["Mapa de detectabilidad por pasada", "Sí", "Sí, con datos reales", "No"],
      ["Ficha de modelo generada desde los resultados", "Sí", "Sí", "No"],
      ["Evaluación de impacto, RACI, incidentes y reauditoría", "Documentados", "—", "No (borradores académicos)"],
      ["VIIRS como fuente primaria (M2)", "No", "No", "No"],
    ], [4.2, 1.6, 1.8, 2.4], { size: 17 }),
  P("El prototipo demuestra que los controles exigidos son **técnicamente realizables** y verificables, no que funcionen en una institución real. Su validez operativa depende de factores que el código no controla: la capacidad de verificación en campo, la independencia efectiva de los revisores, la seguridad de la infraestructura y la confianza de las comunidades. La evaluación de impacto deja además un riesgo residual alto que ningún control técnico elimina: la vigilancia continua del territorio sin conocimiento de las personas observadas, y la posibilidad de reconocer predios grandes aun con la ubicación redondeada."),
);

// 9. Conclusión
add(
  H1("9. Conclusión: ¿debería desplegarse el sistema?"),
  P("La auditoría mide una disparidad grande en la sensibilidad del SAQ-M relativa a VIIRS: detecta el 3.6 % de los eventos del cuartil de menor FRP y el 62.8 % de los del cuartil de mayor FRP (C = 0.592; IC 95 % [0.537; 0.641]). La disparidad persiste tras todos los controles evaluados y en las 22 configuraciones de sensibilidad, y la validación Monte Carlo indica que el instrumento, si se equivoca, la subestima. En las mejores condiciones de observación, el 69 % de los eventos queda por debajo del umbral de detección del 50 %. Es una disparidad técnica entre tipos de fuego; su traducción en desigualdad entre grupos sociales no fue evaluada."),
  P("**Dictamen: el SAQ-M no debe desplegarse como mecanismo de sanción automática ni como evidencia administrativa autónoma.** Su uso para priorización de brigadas solo sería aceptable como piloto controlado y si se cumplen cinco condiciones:"),
  N("**C1.** Ninguna sanción ni acto administrativo se basa solo en una alerta: se exige verificación de campo y existe un procedimiento de apelación (M3, M5).", "cond"),
  N("**C2.** VIIRS se incorpora como fuente primaria (M2); las estadísticas y asignaciones se calculan sobre la fuente de mayor sensibilidad y la distorsión se audita retrospectivamente (M1).", "cond"),
  N("**C3.** La no detección nunca se usa como prueba de cumplimiento, y se publican la ficha de modelo y los mapas de probabilidad de detección (M4).", "cond"),
  N("**C4.** Se implementan las medidas de privacidad y se define la cadena de responsabilidad antes del piloto (M5, M6).", "cond"),
  N("**C5.** Se reaudita por temporada, con estimando y criterios fijados de antemano, incluyendo la deriva temporal del desempeño.", "cond"),
  P("**Limitaciones.** La referencia VIIRS no es la verdad de campo (A1); la equidad entre grupos sociales no se evaluó (A4); los fuegos invisibles para ambos sensores no pueden medirse (A5); no se midieron falsas alarmas; el estudio cubre una temporada y una zona aproximada por un rectángulo; M2 no se midió y M3 a M6 existen como prototipo probado, sin validación institucional; y el mapa de actores no incluyó consulta directa."),
  P("**Trabajo futuro.** (i) Incorporar la cobertura del suelo MCD12Q1 y los límites municipales como atributos de grupo; (ii) cruzar con datos de tenencia y consultar a los actores para evaluar A4; (iii) medir la fusión con VIIRS NOAA-20; (iv) extender el análisis a otras temporadas para cuantificar la deriva temporal; (v) diseñar una validación con negativos verificados para medir falsas alarmas."),
);

// Referencias
const refs = [
  "AGETIC. (2024). *Anteproyecto de Ley de Protección de Datos Personales* [Presentación]. Agencia de Gobierno Electrónico y Tecnologías de Información y Comunicación.",
  "Barocas, S., Hardt, M., y Narayanan, A. (2023). *Fairness and machine learning: Limitations and opportunities*. MIT Press.",
  "Buolamwini, J., y Gebru, T. (2018). Gender shades: Intersectional accuracy disparities in commercial gender classification. *Proceedings of Machine Learning Research, 81*, 77–91.",
  "Chouldechova, A. (2017). Fair prediction with disparate impact: A study of bias in recidivism prediction instruments. *Big Data, 5*(2), 153–163. https://doi.org/10.1089/big.2016.0047",
  "Constitución Política del Estado Plurinacional de Bolivia. (2009). Artículo 130.",
  "Correo del Sur. (2025, 23 de octubre). *Senado aprueba proyecto de ley para regular el uso de inteligencia artificial en Bolivia*. https://correodelsur.com/politica/20251023/senado-aprueba-proyecto-de-ley-para-regular-el-uso-de-inteligencia-artificial-en-bolivia.html",
  "Decreto Supremo N.º 3973. (2019, 9 de julio). Modificación del artículo 5 del Decreto Supremo N.º 26075. Estado Plurinacional de Bolivia.",
  "Decreto Supremo N.º 4333. (2020, 16 de septiembre). Abrogación del Decreto Supremo N.º 3973. Estado Plurinacional de Bolivia.",
  "Ester, M., Kriegel, H.-P., Sander, J., y Xu, X. (1996). A density-based algorithm for discovering clusters in large spatial databases with noise. En *Proceedings of KDD-96* (pp. 226–231). AAAI Press.",
  "FAN – Fundación Amigos de la Naturaleza. (2019). *Memoria anual 2019*. Santa Cruz de la Sierra.",
  "Friedl, M., y Sulla-Menashe, D. (2019). *MCD12Q1 MODIS/Terra+Aqua Land Cover Type Yearly L3 Global 500m SIN Grid* [Conjunto de datos]. NASA LP DAAC.",
  "Fundación Tierra. (2019). *Fuego en Santa Cruz: Balance de los incendios forestales 2019 y su relación con la tenencia de la tierra*. La Paz.",
  "Giglio, L., Schroeder, W., y Justice, C. O. (2016). The collection 6 MODIS active fire detection algorithm and fire products. *Remote Sensing of Environment, 178*, 31–41. https://doi.org/10.1016/j.rse.2016.02.054",
  "Hardt, M., Price, E., y Srebro, N. (2016). Equality of opportunity in supervised learning. En *Advances in Neural Information Processing Systems 29*.",
  "Horvitz, D. G., y Thompson, D. J. (1952). A generalization of sampling without replacement from a finite universe. *Journal of the American Statistical Association, 47*(260), 663–685.",
  "Kleinberg, J., Mullainathan, S., y Raghavan, M. (2017). Inherent trade-offs in the fair determination of risk scores. En *8th Innovations in Theoretical Computer Science Conference (ITCS 2017)*, LIPIcs 67, 43:1–43:23. https://doi.org/10.4230/LIPIcs.ITCS.2017.43",
  "Künsch, H. R. (1989). The jackknife and the bootstrap for general stationary observations. *The Annals of Statistics, 17*(3), 1217–1241. https://doi.org/10.1214/aos/1176347265",
  "Los Tiempos. (2019, 19 de agosto). *Morales dice que si las pequeñas familias no chaquean no tienen para comer*. https://www.lostiempos.com/actualidad/pais/20190819/morales-dice-que-si-pequenas-familias-no-chaquean-no-tienen-comer",
  "Mitchell, M., Wu, S., Zaldivar, A., Barnes, P., Vasserman, L., Hutchinson, B., Spitzer, E., Raji, I. D., y Gebru, T. (2019). Model cards for model reporting. En *Proceedings of FAT∗ '19* (pp. 220–229). ACM. https://doi.org/10.1145/3287560.3287596",
  "NASA FIRMS. (2026). *Fire Information for Resource Management System: API de área, archivo histórico y avisos del servicio*. https://firms.modaps.eosdis.nasa.gov/",
  "OCDE. (2024). *Explanatory memorandum on the updated OECD definition of an AI system* (OECD Artificial Intelligence Papers, n.º 8). OECD Publishing.",
  "Owen, A. B. (2007). The pigeonhole bootstrap. *The Annals of Applied Statistics, 1*(2), 386–411. https://doi.org/10.1214/07-AOAS122",
  "Parasuraman, R., y Manzey, D. H. (2010). Complacency and bias in human use of automation: An attentional integration. *Human Factors, 52*(3), 381–410. https://doi.org/10.1177/0018720810376055",
  "Raji, I. D., Smart, A., White, R. N., Mitchell, M., Gebru, T., Hutchinson, B., Smith-Loud, J., Theron, D., y Barnes, P. (2020). Closing the AI accountability gap: Defining an end-to-end framework for internal algorithmic auditing. En *Proceedings of FAT∗ '20* (pp. 33–44). ACM. https://doi.org/10.1145/3351095.3372873",
  "Schroeder, W., Oliva, P., Giglio, L., y Csiszar, I. A. (2014). The new VIIRS 375 m active fire detection data product: Algorithm description and initial assessment. *Remote Sensing of Environment, 143*, 85–96. https://doi.org/10.1016/j.rse.2013.12.008",
  "Suresh, H., y Guttag, J. (2021). A framework for understanding sources of harm throughout the machine learning life cycle. En *Proceedings of EAAMO '21*. ACM. https://doi.org/10.1145/3465416.3483305",
  "UNESCO. (2021). *Recomendación sobre la ética de la inteligencia artificial*. París: UNESCO.",
  "Unión Europea. (2024). Reglamento (UE) 2024/1689 del Parlamento Europeo y del Consejo, de 13 de junio de 2024, por el que se establecen normas armonizadas en materia de inteligencia artificial (Reglamento de Inteligencia Artificial). *Diario Oficial de la Unión Europea*, considerando 12.",
  "Wooster, M. J., Roberts, G., Perry, G. L. W., y Kaufman, Y. J. (2005). Retrieval of biomass combustion rates and totals from fire radiative power observations: FRP derivation and calibration relationships between biomass consumption and fire radiative energy release. *Journal of Geophysical Research: Atmospheres, 110*(D24), D24311. https://doi.org/10.1029/2005JD006318",
];
add(H1("Referencias"), ...refs.map((r) => new Paragraph({ children: runs(r, { size: 18 }), alignment: AlignmentType.LEFT,
  indent: { left: 567, hanging: 567 }, spacing: { after: 0, line: 210 } })));

// Anexos
add(H1("Anexos"),
  H2("Anexo A. Reproducibilidad"),
  P("El instrumento es un proyecto en Python que se ejecuta de punta a punta en Google Colab mediante el notebook auditoria_quemas.ipynb. Las decisiones metodológicas están centralizadas en config.py. La MAP_KEY de FIRMS se pide en tiempo de ejecución y no se guarda."),
  TABLE("Estructura del proyecto.",
    ["Archivo", "Función"],
    [
      ["config.py", "Zona, periodo, parámetros base, malla y variantes de sensibilidad"],
      ["descargar_firms.py", "Descarga FIRMS en bloques de 5 días y huellas MYD14 desde NASA CMR"],
      ["src/carga.py", "Lectura y filtrado (Aqua, S-NPP, zona, periodo, type = 0, confianza)"],
      ["src/geo.py", "Conversión de grados a km (ecuación 4) y semidiagonales"],
      ["src/geometria_orbital.py", "Modelo de píxel MODIS (scan, track) según la distancia a la traza"],
      ["src/cobertura.py", "Consulta, caché y prueba de pertenencia a las huellas MYD14"],
      ["src/pasadas.py", "Reconstrucción de pasadas"],
      ["src/eventos.py", "DBSCAN por pasada y atributos de evento (ecuación 1)"],
      ["src/emparejamiento.py", "Pareo mutuo de órbitas, observabilidad por huella y Ŷ (ecuación 5)"],
      ["src/metricas.py", "TPR por grupo con bootstrap por días"],
      ["src/inferencia.py", "Contraste C, bootstraps por conglomerados, intra-estrato, permutación y FRP₅₀"],
      ["src/pipeline.py", "Orquestación y sensibilidad con cortes fijos"],
      ["ejecutar_cobertura.py", "Comparación entre criterios de observabilidad y validación geométrica"],
      ["ejecutar_eda.py", "Análisis exploratorio (Figura 2)"],
      ["ejecutar_auditoria.py", "TPR, inferencia prerregistrada, subconjuntos y 22 configuraciones"],
      ["ejecutar_diagnosticos.py", "Observabilidad, desfase, día/noche, modelo logístico y FRP₅₀"],
      ["ejecutar_mitigacion.py", "Diagnóstico IPW con validación temporal, calibración y truncamiento"],
      ["generar_sinteticos.py / validar_instrumento.py", "Datos sintéticos con sesgo conocido y validación Monte Carlo (Anexo D)"],
      ["gobernanza/ y ejecutar_gobernanza.py", "Prototipo de gobernanza: ficha de alerta, registro, procedimiento, mapa y ficha de modelo (Anexo H)"],
      ["tests/test_gobernanza.py", "15 pruebas automatizadas de los controles C1–C6"],
    ], [2.6, 6.4], { leftAll: true, size: 17 }),
  TABLE("Parámetros de la configuración base.",
    ["Parámetro", "Valor", "Justificación"],
    [
      ["Zona", "19.0°–15.0° S; 62.5°–58.0° O", "Rectángulo provisional de la Chiquitanía"],
      ["Periodo", "1 jul – 31 oct 2019", "Temporada de fuego de 2019"],
      ["Observabilidad", "Centroide dentro de la huella MYD14", "Independiente del resultado de MODIS"],
      ["Regla de solapamiento", "Rectángulo", "Fiel a la geometría del píxel"],
      ["k", "1.0", "Huellas nominales"],
      ["ε (geolocalización)", "0.1 km", "Orden del error de geolocalización"],
      ["eps (DBSCAN)", "0.75 km", "Adyacencia de píxeles VIIRS"],
      ["|Δt| máximo", "50 min", "Pareo mutuo de órbitas"],
      ["Separación entre pasadas", "20 min", "Periodo orbital ~100 min"],
      ["Cortes de FRP", "3.43; 7.60; 21.49 MW", "Cuartiles de la cohorte base, fijos en toda la sensibilidad"],
      ["Umbral de relevancia δ", "0.10", "Decisión normativa fijada de antemano"],
      ["Bootstrap", "1000 réplicas; día × celda de 0.5°", "118 días, 69 celdas"],
    ], [2.4, 2.8, 3.8]),
  new Paragraph({ heading: HeadingLevel.HEADING_2, pageBreakBefore: true, children: [new TextRun("Anexo B. Resultados de las 22 configuraciones")] }),
  ...TABLE("Sensibilidad completa con cortes de FRP fijos (fila sombreada: configuración base).",
    ["Regla", "k", "eps", "Variante", "C", "IC 95 %", "TPR Q1", "TPR Q2", "TPR Q3", "TPR Q4", "Eventos", "Robusta"],
    DATA.sens, [1.2, .5, .5, 1.1, .7, 1.5, .7, .7, .7, .7, .9, .8], { size: 14, tight: true, shade: (r) => r[12] === true }),
  H2("Anexo C. Desagregación por día y noche"),
  TABLE("TPR por cuartil de FRP y momento del día.",
    ["Cuartil", "TPR día", "n día", "TPR noche", "n noche"],
    [["Q1", "0.104", "1973", "0.015", "6464"], ["Q2", "0.190", "5145", "0.063", "3277"], ["Q3", "0.328", "5988", "0.196", "2428"], ["Q4", "0.645", "6873", "0.552", "1552"], ["**Q4 − Q1**", "**0.541**", "", "**0.537**", ""]],
    [2, 1.5, 1.5, 1.5, 1.5], { note: "IC 95 % (bootstrap día × celda) de Q4 − Q1: día [0.488; 0.594]; noche [0.455; 0.617]." }),
  H2("Anexo D. Validación Monte Carlo del instrumento"),
  TABLE("Resultados de 20 réplicas sintéticas con sesgo conocido.",
    ["Indicador", "Valor"],
    [
      ["C verdadero (media de las réplicas)", "0.385"],
      ["C estimado (media; desviación estándar)", "0.344 (0.023)"],
      ["Sesgo medio de C [IC 95 %]", "−0.041 [−0.049; −0.032]"],
      ["Atenuación media (estimado / verdadero)", "0.89"],
      ["Cobertura del IC 95 % bidireccional", "95 %"],
      ["Orden Q1 < Q2 < Q3 < Q4 recuperado", "20 de 20 réplicas"],
      ["Error estándar implícito en el IC / desviación real", "0.041 / 0.023"],
    ], [5, 3], { note: "Generador: P(detección) = σ(−1.2 + 1.4·log₁₀FRP − 0.55·(scan − 1)), con geometría orbital y gránulos sintéticos. Una réplica individual (semilla 7) dio C = 0.299 frente a 0.396 verdadero; por eso se usan 20." }),
  H2("Anexo E. Observabilidad, desfase y corrección IPW"),
  TABLE("Comparación entre eventos sin cobertura y analizados.",
    ["Grupo", "n", "FRP mediana (MW)", "Scan VIIRS mediano (km)", "% nocturnos"],
    [["Sin órbita Aqua pareada", "8 655", "9.38", "0.49", "31.6"], ["Órbita pareada, fuera de la huella MYD14", "4 132", "7.15", "0.46", "52.3"], ["Observable (analizado)", "33 700", "7.60", "0.43", "40.7"]],
    [3.2, 1.1, 1.6, 2, 1.3]),
  TABLE("TPR condicional (eventos observables) y TPR operativa (todos los eventos; los no observables cuentan como no detectados).",
    ["Cuartil", "TPR condicional", "TPR operativa"],
    [["Q1", "0.036", "0.027"], ["Q2", "0.141", "0.102"], ["Q3", "0.290", "0.206"], ["Q4", "0.628", "0.445"], ["Q4 − Q1", "0.592", "0.418"], ["Razón Q4/Q1", "17.4", "16.2"]],
    [3, 2, 2]),
  TABLE("TPR según el desfase entre pasadas.",
    ["|Δt| (min)", "Eventos", "TPR", "FRP mediana (MW)"],
    [["0–10", "9264", "0.265", "7.77"], ["10–20", "7630", "0.252", "7.19"], ["20–30", "6926", "0.234", "7.18"], ["30–40", "6273", "0.298", "6.98"], ["40–50", "3607", "0.374", "10.71"]],
    [2, 2, 2, 2]),
  TABLE("Validación temporal encadenada del modelo de P̂ (recorte 0.02).",
    ["Mes de prueba", "Ajuste / prueba", "AUC", "Pendiente", "Intercepto", "DVT sin / con IPW", "Total est./real"],
    [["Agosto", "2069 / 12 925", "0.867", "0.90", "−0.33", "0.346 / 0.074", "0.88"], ["Septiembre", "14 994 / 15 399", "0.862", "0.97", "−0.21", "0.327 / 0.068", "0.81"], ["Octubre", "30 393 / 2837", "0.818", "0.73", "−0.54", "0.370 / 0.111", "0.75"]],
    [1.5, 1.8, .8, .9, .9, 1.6, 1.2], { size: 16 }),
  TABLE("Sensibilidad de la corrección IPW al recorte de P̂ (prueba sep–oct).",
    ["Recorte de P̂", "DVT con IPW", "Q1 estimado / real", "Peso máximo", "Tamaño efectivo en Q1"],
    [["0.005", "0.058", "0.61", "151", "66"], ["0.01", "0.062", "0.60", "100", "73"], ["0.02", "0.074", "0.55", "50", "91"], ["0.05", "0.105", "0.42", "20", "121"], ["0.10", "0.138", "0.29", "10", "141"]],
    [1.6, 1.6, 1.8, 1.4, 2], { note: "Q1 tiene 147 detecciones en el periodo de prueba; el tamaño efectivo es de Kish, (Σw)²/Σw²." }),
  H2("Anexo F. Glosario"),
  ...[
    "**FRP (potencia radiativa del fuego):** energía radiante emitida por el fuego por unidad de tiempo, en megavatios (MW). No equivale al área quemada.",
    "**Pasada / órbita / gránulo:** sobrevuelo de un satélite sobre la zona; MODIS organiza cada órbita en gránulos de cinco minutos con una huella conocida.",
    "**Scan / track:** dimensiones del píxel en la dirección de barrido y en la de avance del satélite; crecen hacia los bordes de la franja.",
    "**TPR relativa:** proporción de los eventos observados por VIIRS que el sistema detecta.",
    "**Contraste C:** diferencia de TPR entre el cuartil de mayor y el de menor FRP; estimando primario de la auditoría.",
    "**Bootstrap bidireccional:** remuestreo independiente de días y celdas espaciales para estimar la incertidumbre con dependencia en ambas dimensiones.",
    "**IPW:** ponderación por el inverso de la probabilidad de detección, para estimar conteos que el sistema no ve.",
    "**DVT (distancia de variación total):** diferencia entre dos distribuciones; 0 indica que son idénticas.",
  ].map((t) => B(t)),
  H2("Anexo G. Correspondencia con la rúbrica de evaluación"),
  TABLE("Ubicación de cada criterio de la rúbrica en el artículo.",
    ["Criterio de la rúbrica", "Puntos", "Secciones"],
    [
      ["Descripción del sistema y objetivo", "10", "3.1–3.3"],
      ["Stakeholders y datos utilizados", "10", "4.1–4.2; Tablas 1–2"],
      ["Sesgos y análisis de fairness", "15", "5.1–5.8; 6.2–6.5; 7.1"],
      ["Privacidad y explicabilidad", "15", "6.6; 7.2–7.3; 8.1; Anexo H"],
      ["Supervisión humana, seguridad y responsabilidad", "20", "7.4–7.6; 8.1; Anexo H"],
      ["Impacto social y riesgos", "15", "7.7–7.8"],
      ["Medidas de mitigación y conclusión final", "15", "5.10; 6.7; 8–8.1; 9"],
    ], [4.5, 1, 3.5]),
  H2("Anexo H. Artefactos de gobernanza"),
  TABLE("Artefactos del prototipo de gobernanza (carpeta gobernanza/ del repositorio).",
    ["Artefacto", "Contenido"],
    [
      ["DPIA.md", "Evaluación de impacto en protección de datos: tratamiento, flujo de datos, base jurídica en Bolivia, proporcionalidad, riesgos y riesgo residual, derechos y pendientes"],
      ["RACI.md", "Responsables, aprobadores, consultados e informados para 13 actividades y 9 roles"],
      ["PROCEDIMIENTO.md", "Procedimiento de verificación, notificación y apelación, con requisitos y plazos propuestos; búsqueda activa en zonas de baja detectabilidad"],
      ["INCIDENTES_Y_REAUDITORIA.md", "Seis tipos de incidente con detección, contención y responsables; siete disparadores de reauditoría con umbrales"],
      ["FICHA_MODELO.md", "Ficha de modelo generada por código desde los resultados"],
      ["esquema_registro.json", "Esquema JSON de cada entrada del registro de auditoría"],
      ["flujo.py, registro.py, ficha_alerta.py, mapa.py, modelo_deteccion.py", "Implementación de los controles C1–C6, el registro encadenado, la bóveda, la ficha de alerta y el mapa"],
    ], [3.4, 5.6], { leftAll: true, size: 17 }),
  TABLE("Disparadores de reauditoría propuestos.",
    ["Disparador", "Umbral"],
    [
      ["Calendario", "Una vez por temporada de fuego"],
      ["Disparidad", "IC 95 % bajo de C > 0.10: mantener VIIRS como fuente primaria"],
      ["Calibración", "Intercepto fuera de [−0.2; 0.2] o pendiente fuera de [0.8; 1.2] en una muestra mensual con VIIRS"],
      ["Correspondencia", "Más del 30 % de alertas del mes sin corroboración VIIRS (2019: 18.7 %)"],
      ["Cobertura", "Menos del 60 % de eventos observables en el mes (2019: 72.5 %)"],
      ["Cambio de sensor o producto", "Nueva colección, fin de un satélite o cambio de hora de paso"],
      ["Apelaciones", "Más del 20 % de apelaciones acogidas en un trimestre"],
    ], [3, 6], { leftAll: true, size: 17 }),
);

const cv = (label, valor) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 160 },
  children: [new TextRun({ text: label + ": ", bold: true, size: 24, font: BODY, color: "000000" }),
             new TextRun({ text: valor, size: 24, font: BODY, color: "000000" })] });
const CARATULA = [
  new Paragraph({ spacing: { before: 600 }, children: [] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 480 },
    children: [new ImageRun({ type: "png", data: fs.readFileSync(require("path").join(__dirname, "logo_ucb.png")),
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
    children: [new TextRun({ text: "Diciembre de 2026", size: 24, font: BODY, color: "000000" })] }),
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
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(require("path").join(__dirname, "..", "Auditoria_etica_SAQ-M.docx"), b); console.log("ok", nFig, nTab); });
