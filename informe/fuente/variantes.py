"""
Genera, a partir de la versión del curso (cabeza_v3.js + contenido_v3.js + cola_v3.js),
dos variantes:
  - Manuscrito para Revista 3I: sin carátula del curso ni Anexo G; encabezado editorial
    (título bilingüe, afiliación, ORCID, correspondencia, fechas), resumen estructurado,
    declaraciones y remisión al material suplementario.
  - Material suplementario: anexos A–F y H renumerados S1–S7, figuras y tablas con prefijo S.
"""
import re
from pathlib import Path

D = Path(__file__).resolve().parent
cab = (D / "cabeza_v3.js").read_text()
con = (D / "contenido_v3.js").read_text()
col = (D / "cola_v3.js").read_text()

MAPA = dict(A=1, B=2, C=3, D=4, E=5, F=6, H=7)


def a_sup(texto, mayus=False):
    def r(m):
        n = MAPA.get(m.group(1))
        return f"{'M' if mayus else 'm'}aterial suplementario S{n}"
    return re.sub(r"\bAnexo ([A-FH])\b", r, texto)


i_resumen = con.index("// Resumen")
i_intro = con.index("// 1. Introducción")
i_refs = con.index("// Referencias")
i_anexos = con.index("// Anexos")
cuerpo = con[i_intro:i_refs]
refs = con[i_refs:i_anexos]
anexos = con[i_anexos:]

# ------------------------------------------------------------------ manuscrito 3I
TIT_EN = ("Who falls off the radar: an ethical audit of a hypothetical MODIS-based burn-alert system "
          "and its sensitivity disparity by fire radiative power in the Bolivian Chiquitanía (2019)")

cabecera_3i = r'''
const TITULO_EN = "__TIT_EN__";
const L = (t, o = {}) => new Paragraph({ alignment: o.align ?? AlignmentType.LEFT, spacing: { after: o.after ?? 40, before: o.before ?? 0 },
  children: runs(t, { size: o.size ?? 19 }) });
const RES = (etq, t) => new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 80, line: 264 },
  children: [new TextRun({ text: etq + ": ", bold: true, size: 20, font: BODY }), ...runs(t, { size: 20 })] });
add(
  L("ARTÍCULO DE INVESTIGACIÓN · RESEARCH ARTICLE", { size: 16, after: 160 }),
  new Paragraph({ heading: HeadingLevel.TITLE, alignment: AlignmentType.LEFT, children: [new TextRun(TITULO)] }),
  new Paragraph({ alignment: AlignmentType.LEFT, spacing: { after: 200 },
    children: [new TextRun({ text: TITULO_EN, italics: true, size: 24, font: HEAD })] }),
  L("**Erwin Alejandro Ojeda Justiniano**¹ · ORCID: https://orcid.org/0000-0000-0000-0000 [completar]", { size: 21 }),
  L("¹ Carrera de Ingeniería en Inteligencia Artificial, Universidad Católica Boliviana “San Pablo”, Unidad Académica Regional Santa Cruz, Santa Cruz de la Sierra, Bolivia."),
  L("Autor de correspondencia: [correo institucional]"),
  L("Recibido: [fecha] · Aceptado: [fecha] · Publicado: [fecha] (las asigna la revista)", { after: 240 }),
);

add(
  H1("Resumen", false),
  RES("OBJETIVO", "Auditar si un sistema hipotético de alerta de quemas (SAQ-M), que emite alertas a partir de las detecciones de fuego activo de MODIS Aqua (~1 km), tiene una sensibilidad que depende de la potencia radiativa del fuego (FRP), y dictaminar si debería desplegarse."),
  RES("MÉTODO", "Con datos de NASA FIRMS de la Chiquitanía boliviana (julio–octubre de 2019) se formaron 46 487 eventos de fuego VIIRS S-NPP (375 m) por pasada; la cobertura real de MODIS se determinó con las huellas de 338 gránulos MYD14 y quedaron 33 700 eventos observables. La sensibilidad se midió **relativa** a VIIRS, que no es verdad de campo. El estimando prerregistrado fue C = TPR(Q4) − TPR(Q1) entre cuartiles de FRP con cortes fijos, con bootstrap bidireccional día × celda, umbral de relevancia δ = 0.10, 22 configuraciones de sensibilidad y una validación Monte Carlo con sesgo conocido. Se añadieron un modelo logístico, un diagnóstico de reponderación inversa (IPW), un cruce con cobertura del suelo y municipios y un prototipo de gobernanza probado."),
  RES("RESULTADOS", "La TPR relativa fue de 3.6 % en Q1 y de 62.8 % en Q4: C = 0.592 (IC 95 % [0.537; 0.641]). C superó δ en las 22 configuraciones (0.577–0.614) y fue 0.498 [0.444; 0.550] dentro de una misma pasada y celda. La FRP de detección al 50 % es de 16 MW en las mejores condiciones, por encima de la del 69 % de los eventos. La IPW recupera solo el 55 % de los eventos de Q1. La detección municipal (20.6 %–40.4 %) se explica casi por completo por la FRP de los fuegos (r = 0.95)."),
  RES("CONCLUSIÓN", "Es una **disparidad técnica de sensibilidad** entre tipos de fuego, no una discriminación entre grupos sociales, que no fue evaluada. El SAQ-M no debe usarse para sanción automática; su uso para priorización exige VIIRS como fuente primaria, verificación humana, apelación y reauditoría por temporada."),
  P("**Palabras clave:** auditoría algorítmica; igualdad de oportunidades; teledetección; incendios forestales; MODIS; VIIRS.", { after: 200 }),
  H1("Abstract", false),
  RES("OBJECTIVE", "To audit whether a hypothetical burn-alert system (SAQ-M), driven by MODIS Aqua active-fire detections (~1 km), has a sensitivity that depends on fire radiative power (FRP), and to decide whether it should be deployed."),
  RES("METHOD", "Using NASA FIRMS data for the Bolivian Chiquitanía (July–October 2019) we built 46,487 per-overpass VIIRS S-NPP (375 m) fire events; actual MODIS coverage was determined from 338 MYD14 granule footprints, leaving 33,700 observable events. Sensitivity was measured **relative** to VIIRS, which is not ground truth. The pre-registered estimand was C = TPR(Q4) − TPR(Q1) across fixed FRP quartiles, with a two-way day × cell bootstrap, a relevance threshold δ = 0.10, 22 sensitivity configurations and a Monte Carlo validation with known bias. A logistic model, an inverse-probability-weighting (IPW) diagnostic, a land-cover and municipal analysis and a tested governance prototype were added."),
  RES("RESULTS", "Relative TPR was 3.6% in Q1 and 62.8% in Q4: C = 0.592 (95% CI [0.537, 0.641]). C exceeded δ in all 22 configurations (0.577–0.614) and was 0.498 [0.444, 0.550] within the same overpass and cell. The 50% detection FRP is 16 MW in the best viewing conditions, above that of 69% of events. IPW recovers only 55% of Q1 events. Municipal detection (20.6%–40.4%) is almost entirely explained by fire FRP (r = 0.95)."),
  RES("CONCLUSION", "This is a **technical sensitivity disparity** between fire types, not discrimination between social groups, which was not assessed. SAQ-M should not be used for automatic sanctions; using it for prioritisation requires VIIRS as the primary source, human verification, appeal and seasonal re-audits."),
  P("**Keywords:** algorithmic audit; equal opportunity; remote sensing; wildfires; MODIS; VIIRS.", { after: 200 }),
);
'''.replace("__TIT_EN__", TIT_EN)

decl_3i = r'''
// Declaraciones (formato de revista)
add(
  H1("Declaraciones"),
  P("**Disponibilidad de datos y código.** El código, el cuaderno ejecutado en Google Colab, la tabla de eventos procesada, los resultados con sus sumas SHA-256 y el manifiesto de entorno están en https://github.com/OjedaErwin123/auditoria-etica-quemas-chiquitania (licencia MIT). Los datos crudos son públicos y se descargan de la API de área de NASA FIRMS con una MAP_KEY gratuita; las huellas MYD14, de NASA CMR sin clave. El material suplementario (S1–S7) acompaña a este artículo."),
  P("**Contribución del autor (CRediT).** E. A. Ojeda Justiniano: conceptualización, metodología, software, análisis formal, curación de datos, visualización, redacción del borrador original, revisión y edición."),
  P("**Uso de inteligencia artificial generativa.** En la preparación de este trabajo se utilizó un asistente de IA generativa (Claude, de Anthropic) para escribir y depurar código, ejecutar análisis y redactar y revisar el texto. El autor dirigió las decisiones del estudio, ejecutó el cuaderno con los datos reales, revisó los resultados y asume la responsabilidad total del contenido. [Revisar y ajustar esta declaración para que describa con exactitud el uso real.]"),
  P("**Conflictos de interés.** El autor declara no tener conflictos de interés."),
  P("**Financiación.** Este trabajo no recibió financiación externa."),
  P("**Aprobación ética.** No aplica: se usaron datos ambientales públicos y no se trataron datos de personas."),
);
'''

suplem_3i = r'''
add(
  H1("Material suplementario"),
  P("**S1.** Reproducibilidad: estructura del código, parámetros de la configuración base, control de versiones y licencias. **S2.** Resultados de las 22 configuraciones de sensibilidad. **S3.** Desagregación por día y noche. **S4.** Validación Monte Carlo del instrumento. **S5.** Observabilidad, desfase entre pasadas y corrección IPW. **S6.** Glosario. **S7.** Artefactos de gobernanza y disparadores de reauditoría."),
);
'''

cuerpo3 = cuerpo.replace(" El Anexo G relaciona cada sección con la rúbrica de evaluación.", "")
assert "Anexo G" not in cuerpo3
cuerpo3 = a_sup(cuerpo3)
i_tit_fin = con.index("// Resumen")
pre = con[:con.index("add(\n  new Paragraph({ heading: HeadingLevel.TITLE")]
con_3i = pre + cabecera_3i + "\n" + cuerpo3 + decl_3i + suplem_3i + refs
(D / "contenido_3i.js").write_text(con_3i)

col_3i = col
col_3i = col_3i.replace("""    properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1418, bottom: 1418, left: 1418, right: 1418 } } },
    children: CARATULA,
  }, {""", "")
col_3i = col_3i.replace("Ojeda Justiniano · Auditoría ética del SAQ-M", "Revista 3I · Ojeda Justiniano · Auditoría ética del SAQ-M")
col_3i = col_3i.replace("./Auditoria_etica_SAQ-M.docx", "/home/claude/informe/Manuscrito_3I_SAQ-M.docx")
col_3i = col_3i.replace('  sections: [{\n  }, {', '  sections: [{')
assert "CARATULA," not in col_3i.split("const doc")[1]
(D / "cola_3i.js").write_text(col_3i)

# ------------------------------------------------------------------ material suplementario
cab_3i = cab.replace("const H1 = (t, nueva = true)", "const H1 = (t, nueva = false)")
(D / "cabeza_3i.js").write_text(cab_3i)
cab_sup = cab_3i.replace("`Figura ${nFig}", "`Figura S${nFig}").replace("`Tabla ${nTab}", "`Tabla S${nTab}")
an = anexos
ini_g = an.index('  H2("Anexo G.')
fin_g = an.index('  H2("Anexo H.')
an = an[:ini_g] + an[fin_g:]
an = an.replace('add(H1("Anexos"),', 'add(')
for k, n in MAPA.items():
    an = re.sub(rf'Anexo {k}\. ', f"S{n}. ", an)
an = a_sup(an)
an = re.sub(r'H2\("S(\d)\.', r'H1("S\1.', an)
an = an.replace('heading: HeadingLevel.HEADING_2, pageBreakBefore: true, children: [new TextRun("S2.',
                'heading: HeadingLevel.HEADING_1, pageBreakBefore: true, children: [new TextRun("S2.')
cab_sup_bloque = r'''
add(
  new Paragraph({ heading: HeadingLevel.TITLE, alignment: AlignmentType.LEFT, children: [new TextRun("Material suplementario")] }),
  new Paragraph({ alignment: AlignmentType.LEFT, spacing: { after: 120 },
    children: [new TextRun({ text: TITULO, italics: true, size: 22, font: HEAD })] }),
  P("Erwin Alejandro Ojeda Justiniano · Universidad Católica Boliviana “San Pablo”, Santa Cruz de la Sierra, Bolivia. Las referencias citadas aquí figuran en el artículo principal. Las tablas y figuras de este documento se numeran con el prefijo S.", { after: 200 }),
);
'''
con_sup = pre + cab_sup_bloque + an
(D / "contenido_sup.js").write_text(con_sup)
(D / "cabeza_sup.js").write_text(cab_sup)
col_sup = col_3i.replace("Manuscrito_3I_SAQ-M.docx", "Material_suplementario_SAQ-M.docx") \
                .replace("Revista 3I · Ojeda Justiniano · Auditoría ética del SAQ-M",
                         "Material suplementario · Ojeda Justiniano · Auditoría ética del SAQ-M")
(D / "cola_sup.js").write_text(col_sup)
print("ok")
