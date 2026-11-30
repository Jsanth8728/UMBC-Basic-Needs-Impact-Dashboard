import test from "node:test";
import assert from "node:assert/strict";
import { read, utils, write } from "xlsx";
import { createSpreadsheetPreview } from "../src/utils/spreadsheetPreview.js";
import { convertSpreadsheet } from "../src/utils/spreadsheetExport.js";

const csv = text => new TextEncoder().encode(text).buffer;
function workbook(type = "xlsx") {
  const book = utils.book_new();
  utils.book_append_sheet(book, utils.aoa_to_sheet([["ID", "Name"], ...Array.from({ length: 25 }, (_, i) => [`00${i}`, `Student ${i}`])]), "Students");
  utils.book_append_sheet(book, utils.aoa_to_sheet([["Total"], [25]]), "Summary");
  return write(book, { type: "array", bookType: type });
}

test("CSV preserves Unicode, quoted commas, multiline cells and leading zeros in Excel", () => {
  const source = csv('\uFEFFID,Name,Note\r\n001,"José, Smith","two\nlines"');
  assert.equal(createSpreadsheetPreview(source, "csv")[0].rows[1].cells[0], "001");
  const result = convertSpreadsheet(source, "csv", "xlsx");
  const book = read(result.bytes, { type: "array" });
  assert.deepEqual(utils.sheet_to_json(book.Sheets[book.SheetNames[0]], { header: 1 })[1], ["001", "José, Smith", "two\nlines"]);
});

for (const type of ["xls", "xlsx"]) {
  test(`${type} preview is limited, exports include all rows and sheets`, () => {
    const source = workbook(type);
    assert.equal(createSpreadsheetPreview(source, type)[0].rows.length, 10);
    const excel = read(convertSpreadsheet(source, type, "xlsx").bytes, { type: "array" });
    assert.deepEqual(excel.SheetNames, ["Students", "Summary"]);
    assert.equal(utils.sheet_to_json(excel.Sheets.Students, { header: 1 }).length, 26);
    const output = new TextDecoder().decode(convertSpreadsheet(source, type, "csv").bytes);
    assert.match(output, /0024,Student 24/);
    assert.doesNotMatch(output, /Total/);
  });
}

test("invalid, empty, corrupted and malformed files produce useful errors", () => {
  for (const [source, type, message] of [
    [csv(""), "csv", /empty/],
    [csv(" \r\n,,"), "csv", /no data/],
    [csv('a,b\n1,"unfinished'), "csv", /not closed/],
    [csv("a,b\n1,2,3"), "csv", /row 2.*3 columns.*2/],
    [csv('a,b\n1,"hello"oops'), "csv", /quotation/],
    [csv("a,b\n" + "1,2\n".repeat(20) + "3,4,5"), "csv", /row 22/],
    [csv("a\0b"), "csv", /valid CSV/],
    [new Uint8Array([255]).buffer, "csv", /UTF-8/],
    [csv("fake workbook"), "xlsx", /extension/],
    [new Uint8Array([0x50, 0x4b, 0x03, 0x04, 0]).buffer, "xlsx", /damaged/],
  ]) assert.throws(() => createSpreadsheetPreview(source, type), message);
});

test("blank Excel workbook is rejected", () => {
  const book = utils.book_new();
  utils.book_append_sheet(book, utils.aoa_to_sheet([]), "Empty");
  assert.throws(() => createSpreadsheetPreview(write(book, { type: "array", bookType: "xlsx" }), "xlsx"), /no data/);
});

test("CSV preview accepts a student stories section with its own column layout", () => {
  const source = csv('department,report_month,service_visits\nPantry,2026-11,12\n\nStudent stories\nname,date,department,quote\nAlex,2026-11-12,Pantry,"Thank you, team"');
  const preview = createSpreadsheetPreview(source, "csv");
  assert.equal(preview[0].rows.at(-1).cells[3], "Thank you, team");
  const invalid = csv('Student stories\nname,date,department,quote\nAlex,2026-11-12,Pantry');
  assert.throws(() => createSpreadsheetPreview(invalid, "csv"), /row 3.*3 columns.*4/);
});
