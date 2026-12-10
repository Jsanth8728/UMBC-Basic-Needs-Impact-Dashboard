import { utils } from "xlsx";
import { readSpreadsheet } from "./spreadsheetReader.js";

export function createSpreadsheetPreview(buffer, extension) {
  const workbook = readSpreadsheet(buffer, extension);
  const sheets = workbook.SheetNames.map((name) => {
    const sheet = workbook.Sheets[name];
    if (!sheet["!ref"]) return { name, columns: [], rows: [] };
    const range = utils.decode_range(sheet["!ref"]);
    range.e.c = Math.min(range.e.c, range.s.c + 11);
    // Show the first populated rows, even when a workbook starts with blank rows.
    const firstCell = Object.keys(sheet).find(key => !key.startsWith("!") &&
      sheet[key]?.v != null && String(sheet[key].v).trim());
    if (firstCell) range.s.r = Math.min(range.e.r, utils.decode_cell(firstCell).r);
    range.e.r = Math.min(range.e.r, range.s.r + 9);
    const columns = Array.from({ length: range.e.c - range.s.c + 1 }, (_, index) => utils.encode_col(range.s.c + index));
    const rows = utils.sheet_to_json(sheet, { header: 1, range, raw: false, defval: "", blankrows: true })
      .map((cells, index) => ({ number: range.s.r + index + 1, cells: columns.map((_, column) => String(cells[column] ?? "")) }));
    return { name, columns, rows };
  });
  if (!sheets.some((sheet) => sheet.rows.some((row) => row.cells.some((value) => value.trim())))) {
    throw new Error("This file has no data to preview.");
  }
  return sheets;
}
