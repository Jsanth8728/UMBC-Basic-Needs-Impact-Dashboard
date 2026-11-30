import { read } from "xlsx";

// Check the entire CSV, including rows beyond the preview. SheetJS accepts
// malformed quotes and uneven rows, so validate those before parsing it.
export function validateCsv(text) {
  let quoted = false, closed = false, cell = "", columns = 1, expected;
  let row = 1, populated = false, anyData = false;
  let cells = [];
  function finishRow() {
    populated ||= Boolean(cell.trim());
    const values = [...cells, cell];
    const storySection = values[0].trim().toLowerCase().replace(/[\s-]+/g, "_") === "student_stories" && values.slice(1).every(value => !value.trim());
    if (storySection) {
      expected = undefined;
    } else if (populated) {
      anyData = true;
      expected ??= columns;
      if (columns !== expected) throw new Error(`CSV row ${row} has ${columns} columns; expected ${expected}.`);
    }
    row++; columns = 1; cell = ""; cells = []; closed = false; populated = false;
  }
  for (let index = 0; index < text.length; index++) {
    const char = text[index];
    if (quoted) {
      if (char === '"') {
        if (text[index + 1] === '"') { cell += '"'; index++; }
        else { quoted = false; closed = true; }
      } else cell += char;
    } else if (char === ",") {
      populated ||= Boolean(cell.trim());
      cells.push(cell);
      columns++; cell = ""; closed = false;
    } else if (char === "\r" || char === "\n") {
      if (char === "\r" && text[index + 1] === "\n") index++;
      finishRow();
    } else if (char === '"' && !cell && !closed) quoted = true;
    else {
      if (closed || char === '"') throw new Error(`Malformed CSV near row ${row}: check the quotation marks.`);
      cell += char;
    }
  }
  if (quoted) throw new Error(`Malformed CSV near row ${row}: a quoted field is not closed.`);
  finishRow();
  if (!anyData) throw new Error("This file contains no data.");
}

export function readSpreadsheet(buffer, extension) {
  if (!["csv", "xlsx", "xls"].includes(extension)) throw new Error("Choose a CSV or Excel file.");
  const bytes = new Uint8Array(buffer);
  if (!bytes.length) throw new Error("This file is empty. Choose a file containing data.");
  if (bytes.length > 10 * 1024 * 1024) throw new Error("Choose a file no larger than 10 MB.");
  let input = bytes;
  if (extension === "csv") {
    try { input = new TextDecoder("utf-8", { fatal: true }).decode(bytes); }
    catch { throw new Error("CSV files must use UTF-8 encoding. Save as CSV UTF-8 and try again."); }
    if (input.includes("\0")) throw new Error("This is not a valid CSV file. Save it as CSV UTF-8 and try again.");
    validateCsv(input);
  } else {
    const zip = [0x50, 0x4b, 0x03, 0x04].every((value, index) => bytes[index] === value);
    const ole = [0xd0, 0xcf, 0x11, 0xe0, 0xa1, 0xb1, 0x1a, 0xe1].every((value, index) => bytes[index] === value);
    const legacy = bytes[0] === 0x09 && [0x00, 0x02, 0x04, 0x08].includes(bytes[1]);
    if (extension === "xlsx" ? !zip : !(ole || legacy)) throw new Error("The file contents do not match its Excel extension.");
  }
  try {
    return read(input, { type: extension === "csv" ? "string" : "array", raw: true, cellHTML: false });
  } catch {
    throw new Error("Unable to read this workbook. It may be damaged or password protected.");
  }
}
