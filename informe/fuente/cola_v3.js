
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
