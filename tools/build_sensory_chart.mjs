import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { FileBlob, SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const SOURCE_SIZE_BYTES = 19039;
const OUTPUT_DIR = path.join(process.cwd(), "outputs", "sensory_chart");
const OUTPUT_XLSX = path.join(OUTPUT_DIR, "sensory_chart_teatree_yangmei.xlsx");
const OUTPUT_PNG = path.join(OUTPUT_DIR, "sensory_chart_teatree_yangmei.png");
const OUTPUT_SVG = path.join(OUTPUT_DIR, "sensory_chart_teatree_yangmei.svg");

function colName(indexZeroBased) {
  let n = indexZeroBased + 1;
  let name = "";
  while (n > 0) {
    const rem = (n - 1) % 26;
    name = String.fromCharCode(65 + rem) + name;
    n = Math.floor((n - 1) / 26);
  }
  return name;
}

async function findSourceWorkbook() {
  const downloads = path.join(os.homedir(), "Downloads");
  const entries = await fs.readdir(downloads, { withFileTypes: true });
  const candidates = [];
  for (const entry of entries) {
    if (!entry.isFile() || !entry.name.endsWith(".xlsx") || entry.name.startsWith("~$")) {
      continue;
    }
    const fullPath = path.join(downloads, entry.name);
    const stat = await fs.stat(fullPath);
    if (stat.size === SOURCE_SIZE_BYTES) candidates.push(fullPath);
  }
  if (candidates.length !== 1) {
    throw new Error(`Expected one source workbook, found ${candidates.length}.`);
  }
  return candidates[0];
}

function getNonEmptyRows(values) {
  return values.filter((row) => row.some((value) => value !== null && value !== undefined && value !== ""));
}

function styleHeader(range, fill = "#22577A") {
  range.format = {
    fill,
    font: { bold: true, color: "#FFFFFF" },
    wrapText: true,
  };
}

function styleBody(range) {
  range.format = {
    borders: { preset: "all", style: "thin", color: "#D9E2E7" },
    wrapText: true,
  };
}

function escapeXml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&apos;");
}

function svgText(x, y, text, options = {}) {
  const {
    size = 24,
    weight = 400,
    fill = "#1B1F23",
    anchor = "start",
    family = "Microsoft YaHei, Noto Sans CJK SC, SimHei, Arial, sans-serif",
    opacity = 1,
  } = options;
  return `<text x="${x}" y="${y}" font-family="${family}" font-size="${size}" font-weight="${weight}" fill="${fill}" text-anchor="${anchor}" opacity="${opacity}">${escapeXml(text)}</text>`;
}

function polarPoint(cx, cy, radius, angleRadians) {
  return [cx + radius * Math.cos(angleRadians), cy + radius * Math.sin(angleRadians)];
}

function pointsAttr(points) {
  return points.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
}

function buildReportSvg({ title, headers, sampleRows, metricHeaders, sortedRows, note }) {
  const width = 1800;
  const height = 1060;
  const colors = ["#126782", "#F28C28", "#256D3C", "#16A6C9", "#A23E9E", "#4E9F3D"];
  const bestName = sortedRows[0][0];
  const maxMetric = 20;
  const radar = { cx: 520, cy: 475, r: 285 };
  const bar = { x: 1060, y: 250, w: 590, h: 500 };
  const angles = metricHeaders.map((_, i) => -Math.PI / 2 + (i * 2 * Math.PI) / metricHeaders.length);
  const gridLevels = [4, 8, 12, 16, 20];
  const parts = [];

  parts.push(`<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">`);
  parts.push(`<rect width="${width}" height="${height}" fill="#FFFFFF"/>`);
  parts.push(`<rect x="54" y="48" width="1692" height="964" rx="0" fill="#FFFFFF" stroke="#D9E2E7"/>`);
  parts.push(svgText(90, 108, title, { size: 34, weight: 700, fill: "#16324F" }));
  parts.push(svgText(90, 148, `${bestName}  ${headers[6]} ${Number(sortedRows[0][6]).toFixed(1)}`, { size: 24, weight: 700, fill: "#226957" }));
  parts.push(svgText(1060, 198, `${headers[6]} / 100`, { size: 28, weight: 700, fill: "#16324F" }));

  for (const level of gridLevels) {
    const radius = (level / maxMetric) * radar.r;
    const points = angles.map((angle) => polarPoint(radar.cx, radar.cy, radius, angle));
    parts.push(`<polygon points="${pointsAttr(points)}" fill="none" stroke="#D8DEE4" stroke-width="2"/>`);
    const [lx, ly] = polarPoint(radar.cx, radar.cy, radius, -Math.PI / 2);
    parts.push(svgText(lx + 8, ly + 5, level, { size: 16, fill: "#9AA4AE" }));
  }
  angles.forEach((angle, i) => {
    const [x2, y2] = polarPoint(radar.cx, radar.cy, radar.r, angle);
    parts.push(`<line x1="${radar.cx}" y1="${radar.cy}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="#D8DEE4" stroke-width="2"/>`);
    const [tx, ty] = polarPoint(radar.cx, radar.cy, radar.r + 62, angle);
    const anchor = Math.abs(Math.cos(angle)) < 0.25 ? "middle" : Math.cos(angle) > 0 ? "start" : "end";
    parts.push(svgText(tx.toFixed(1), (ty + 7).toFixed(1), metricHeaders[i], { size: 24, weight: 700, fill: "#4A5560", anchor }));
  });

  sampleRows.forEach((row, rowIndex) => {
    const points = metricHeaders.map((_, metricIndex) => {
      const value = Number(row[1 + metricIndex]);
      const radius = (value / maxMetric) * radar.r;
      return polarPoint(radar.cx, radar.cy, radius, angles[metricIndex]);
    });
    const isBest = row[0] === bestName;
    parts.push(`<polygon points="${pointsAttr(points)}" fill="${colors[rowIndex]}" fill-opacity="${isBest ? 0.08 : 0.015}" stroke="${colors[rowIndex]}" stroke-width="${isBest ? 6 : 4}" stroke-linejoin="round" opacity="${isBest ? 1 : 0.9}"/>`);
  });

  const legendX = 130;
  const legendY = 820;
  sampleRows.forEach((row, i) => {
    const col = i % 3;
    const line = Math.floor(i / 3);
    const x = legendX + col * 245;
    const y = legendY + line * 42;
    parts.push(`<rect x="${x}" y="${y - 18}" width="24" height="24" fill="${colors[i]}" rx="3"/>`);
    parts.push(svgText(x + 36, y + 2, row[0], { size: 22, fill: "#38434D" }));
  });

  const barGap = 20;
  const barH = (bar.h - barGap * (sortedRows.length - 1)) / sortedRows.length;
  [0, 20, 40, 60, 80, 100].forEach((tick) => {
    const x = bar.x + (tick / 100) * bar.w;
    parts.push(`<line x1="${x.toFixed(1)}" y1="${bar.y - 20}" x2="${x.toFixed(1)}" y2="${bar.y + bar.h + 12}" stroke="#E5EAF0" stroke-width="2"/>`);
    parts.push(svgText(x.toFixed(1), bar.y + bar.h + 48, tick, { size: 18, fill: "#7A8490", anchor: "middle" }));
  });
  sortedRows.forEach((row, index) => {
    const score = Number(row[6]);
    const y = bar.y + index * (barH + barGap);
    const isBest = row[0] === bestName;
    parts.push(svgText(bar.x - 24, y + barH * 0.66, row[0], { size: 22, weight: isBest ? 700 : 500, fill: "#38434D", anchor: "end" }));
    parts.push(`<rect x="${bar.x}" y="${y}" width="${(bar.w * score / 100).toFixed(1)}" height="${barH.toFixed(1)}" fill="${isBest ? "#226957" : "#126782"}" rx="0"/>`);
    parts.push(svgText(bar.x + (bar.w * score / 100) + 14, y + barH * 0.66, score.toFixed(1), { size: 22, weight: 700, fill: "#1B1F23" }));
  });

  const conclusionY = 920;
  parts.push(`<line x1="90" y1="${conclusionY - 42}" x2="1710" y2="${conclusionY - 42}" stroke="#D9E2E7" stroke-width="2"/>`);
  parts.push(svgText(90, conclusionY, `${sortedRows[0][0]}: ${sortedRows[0][10]}`, { size: 24, weight: 700, fill: "#226957" }));
  parts.push(svgText(90, conclusionY + 46, `${sortedRows[1][0]}: ${sortedRows[1][10]}`, { size: 22, fill: "#38434D" }));
  if (note) {
    parts.push(svgText(90, conclusionY + 92, note, { size: 18, fill: "#6B7280" }));
  }

  parts.push(`</svg>`);
  return parts.join("\n");
}

const sourcePath = await findSourceWorkbook();
const sourceBlob = await FileBlob.load(sourcePath);
const sourceWorkbook = await SpreadsheetFile.importXlsx(sourceBlob);
const sourceSummary = sourceWorkbook.worksheets.getItemAt(2);
const summaryValues = getNonEmptyRows(sourceSummary.getRange("A1:K10").values);
const sourceIntro = sourceWorkbook.worksheets.getItemAt(0);
const introValues = getNonEmptyRows(sourceIntro.getRange("A1:B8").values);

const title = summaryValues[0][0];
const headers = summaryValues[1];
const sampleRows = summaryValues.slice(2, 8);
const metricHeaders = headers.slice(1, 6);
const sortedRows = [...sampleRows].sort((a, b) => Number(a[9]) - Number(b[9]));
const directionNote = introValues[3]?.[1] ?? "";

const workbook = Workbook.create();
const sourceSheet = workbook.worksheets.add("Source");
const chartSheet = workbook.worksheets.add("Sensory Chart");

sourceSheet.showGridLines = false;
chartSheet.showGridLines = false;

sourceSheet.getRange("A1:K1").merge();
sourceSheet.getRange("A1").values = [[title]];
sourceSheet.getRange("A1").format = {
  fill: "#16324F",
  font: { bold: true, color: "#FFFFFF", size: 14 },
};
sourceSheet.getRangeByIndexes(1, 0, 1, headers.length).values = [headers];
sourceSheet.getRangeByIndexes(2, 0, sampleRows.length, headers.length).values = sampleRows;
styleHeader(sourceSheet.getRange("A2:K2"));
styleBody(sourceSheet.getRange("A2:K8"));
sourceSheet.getRange("B3:I8").format.numberFormat = "0.0";
sourceSheet.getRange("J3:J8").format.numberFormat = "0";
sourceSheet.getRange("A:A").format.columnWidthPx = 128;
sourceSheet.getRange("B:J").format.columnWidthPx = 82;
sourceSheet.getRange("K:K").format.columnWidthPx = 248;
sourceSheet.freezePanes.freezeRows(2);

const radarHeader = ["Metric", ...sampleRows.map((row) => row[0])];
chartSheet.getRange("A1:G1").values = [radarHeader];
chartSheet.getRange("A2:A6").values = metricHeaders.map((metric) => [metric]);

const radarFormulas = metricHeaders.map((_, metricIndex) =>
  sampleRows.map((_, sampleIndex) => {
    const sourceCol = colName(1 + metricIndex);
    const sourceRow = 3 + sampleIndex;
    return `=Source!${sourceCol}${sourceRow}`;
  }),
);
chartSheet.getRange("B2:G6").formulas = radarFormulas;
styleHeader(chartSheet.getRange("A1:G1"), "#1F6F78");
styleBody(chartSheet.getRange("A1:G6"));
chartSheet.getRange("B2:G6").format.numberFormat = "0.0";

const totalHeader = [headers[0], headers[6]];
chartSheet.getRange("I1:J1").values = [totalHeader];
chartSheet.getRange("I2:I7").values = sortedRows.map((row) => [row[0]]);
chartSheet.getRange("J2:J7").formulas = sortedRows.map((row) => {
  const sourceRow = 3 + sampleRows.findIndex((candidate) => candidate[0] === row[0]);
  return [`=Source!G${sourceRow}`];
});
styleHeader(chartSheet.getRange("I1:J1"), "#5C4D7D");
styleBody(chartSheet.getRange("I1:J7"));
chartSheet.getRange("J2:J7").format.numberFormat = "0.0";

chartSheet.getRange("A30:K30").values = [headers];
chartSheet.getRange("A31:K36").formulas = sampleRows.map((_, rowIndex) =>
  headers.map((_, colIndex) => `=Source!${colName(colIndex)}${3 + rowIndex}`),
);
styleHeader(chartSheet.getRange("A30:K30"), "#22577A");
styleBody(chartSheet.getRange("A30:K36"));
chartSheet.getRange("B31:I36").format.numberFormat = "0.0";
chartSheet.getRange("J31:J36").format.numberFormat = "0";

chartSheet.getRange("A:A").format.columnWidthPx = 104;
chartSheet.getRange("B:G").format.columnWidthPx = 94;
chartSheet.getRange("H:H").format.columnWidthPx = 82;
chartSheet.getRange("I:I").format.columnWidthPx = 128;
chartSheet.getRange("J:J").format.columnWidthPx = 82;
chartSheet.getRange("K:K").format.columnWidthPx = 236;

const radarChart = chartSheet.charts.add("radar", chartSheet.getRange("A1:G6"));
radarChart.title = title;
radarChart.hasLegend = true;
radarChart.titleTextStyle.fontSize = 12;
radarChart.setPosition("A8", "H28");

const barChart = chartSheet.charts.add("bar", chartSheet.getRange("I1:J7"));
barChart.title = headers[6];
barChart.hasLegend = false;
barChart.titleTextStyle.fontSize = 12;
barChart.xAxis = { axisType: "textAxis" };
barChart.yAxis = { numberFormatCode: "0.0" };
barChart.setPosition("I8", "P28");

chartSheet.freezePanes.freezeRows(1);

await fs.mkdir(OUTPUT_DIR, { recursive: true });

const preview = await workbook.render({
  sheetName: "Sensory Chart",
  autoCrop: "all",
  scale: 2,
  format: "png",
});
await fs.writeFile(OUTPUT_PNG, new Uint8Array(await preview.arrayBuffer()));

const reportSvg = buildReportSvg({
  title,
  headers,
  sampleRows,
  metricHeaders,
  sortedRows,
  note: directionNote,
});
await fs.writeFile(OUTPUT_SVG, reportSvg, "utf8");

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(OUTPUT_XLSX);

const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 100 },
  summary: "formula error scan",
});

console.log(JSON.stringify({
  source: sourcePath,
  xlsx: OUTPUT_XLSX,
  png: OUTPUT_PNG,
  svg: OUTPUT_SVG,
  formulaErrors: errors.ndjson,
}, null, 2));
