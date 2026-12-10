import { utils, write } from "xlsx";
import { readSpreadsheet } from "./spreadsheetReader.js";

export function convertSpreadsheet(buffer, sourceExtension, format) {
  if (!["csv", "xlsx"].includes(format)) throw new Error("Choose CSV or Excel.");
  // Export the complete workbook, rather than the truncated preview.
  const workbook = readSpreadsheet(buffer, sourceExtension);
  if (!workbook.SheetNames.length) throw new Error("No sheets available to export.");
  if (format === "csv") {
    const csv = utils.sheet_to_csv(workbook.Sheets[workbook.SheetNames[0]]);
    return { bytes: new TextEncoder().encode("\uFEFF" + csv), mime: "text/csv;charset=utf-8" };
  }
  return { bytes: write(workbook, { bookType: "xlsx", type: "array" }), mime: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" };
}
