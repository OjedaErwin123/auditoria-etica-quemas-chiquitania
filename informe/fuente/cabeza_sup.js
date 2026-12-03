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
const H1 = (t, nueva = false) => new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: nueva, children: [new TextRun(t)] });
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
        altText: { title: `Figura S${nFig}`, description: caption, name: `fig${nFig}` } })] }),
    new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 200 },
      children: [new TextRun({ text: `Figura S${nFig}. `, bold: true, size: 19, font: BODY }), ...runs(caption, { size: 19 })] }),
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
      children: [new TextRun({ text: `Tabla S${nTab}. `, bold: true, size: 19, font: BODY }), ...runs(caption, { size: 19 })] }),
    new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: ws,
      rows: [new TableRow({ tableHeader: true, children: headers.map((h, i) => cell(h, i, true)) }),
        ...rows.map((r, j) => new TableRow({ cantSplit: true, children: r.slice(0, headers.length).map((c, i) => cell(c, i, false, opts.shade && opts.shade(r), j === rows.length - 1)) }))] }),
    new Paragraph({ spacing: { after: 120 }, children: opts.note ? runs(opts.note, { size: 17 }) : [] }),
  ];
}

