import { useState } from "react";
import { loadFile, downloadBlob } from "../utils/fileTransfer.js";

export default function ExportPanel({ history }) {
  const files = history.filter(({ status }) => status === "good");
  const [selectedId, setSelectedId] = useState("");
  const [format, setFormat] = useState("csv");
  const [exporting, setExporting] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState(false);
  const selected = files.find(({ id }) => id === selectedId) || files[0];

  async function exportFile(event) {
    event.preventDefault();
    if (!selected || exporting) return;
    setExporting(true);
    setMessage("");
    setError(false);
    try {
      const [{ convertSpreadsheet }, buffer] = await Promise.all([
        import("../utils/spreadsheetExport.js"), loadFile(selected).then(file => file.arrayBuffer()),
      ]);
      const result = convertSpreadsheet(buffer, selected.file.name.split(".").pop().toLowerCase(), format);
      downloadBlob(new Blob([result.bytes], { type: result.mime }), selected.file.name.replace(/\.[^.]+$/, "") + "." + format);
      setMessage("Download started.");
    } catch (error) {
      setError(true);
      setMessage(error.message || "Export failed. Please try again.");
    } finally {
      setExporting(false);
    }
  }

  return (
    <form className="transfer-workspace export-workspace" onSubmit={exportFile}>
      <div className="export-controls">
        <label>File
          <select aria-label="File to export" value={selected?.id || ""} disabled={exporting}
            onChange={(event) => { setSelectedId(event.target.value); setMessage(""); }}>
            {!files.length && <option value="">Confirm an import first</option>}
            {files.map(({ id, file }) => <option key={id} value={id}>{file.name}</option>)}
          </select>
        </label>
        <label>Format
          <select aria-label="Export format" value={format} disabled={exporting} onChange={(event) => { setFormat(event.target.value); setMessage(""); }}>
            <option value="csv">CSV (.csv)</option>
            <option value="xlsx">Excel (.xlsx)</option>
          </select>
        </label>
        <button className="import-button" type="submit" disabled={!selected || exporting}>{exporting ? "Exporting..." : "Export"}</button>
      </div>
      <p className="import-file-hint">{format === "csv" ? "CSV exports the first sheet. Choose Excel to include all sheets." : "Excel exports all sheets."}</p>
      <p className={`import-file-status ${error ? "transfer-error" : ""}`} role={error ? "alert" : "status"}>{message}</p>
    </form>
  );
}
