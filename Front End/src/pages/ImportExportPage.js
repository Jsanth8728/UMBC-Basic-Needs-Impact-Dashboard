import marylandFlag from "../assets/images/maryland-flag-header.jpg";
import { useEffect, useRef, useState } from "react";
import FilePreviewDialog from "../components/FilePreviewDialog.js";
import ExportPanel from "../components/ExportPanel.js";
import { fileRequest, loadFile, downloadBlob } from "../utils/fileTransfer.js";
import "./ImportExportPage.css";

const historyDateFormat = new Intl.DateTimeFormat(undefined, {
  year: "numeric", month: "short", day: "numeric",
  hour: "numeric", minute: "2-digit", second: "2-digit", timeZoneName: "short",
});

export default function ImportExportPage({ history, onHistoryChange }) {
  const fileInputRef = useRef(null);
  const [fileMessage, setFileMessage] = useState("");
  const [preview, setPreview] = useState(null);
  const [reading, setReading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [fileError, setFileError] = useState(false);
  const [historyMessage, setHistoryMessage] = useState("");
  const selectionVersion = useRef(0);

  useEffect(() => () => { selectionVersion.current++; }, []);

  useEffect(() => {
    let active = true;
    fileRequest().then(response => response.json()).then(entries => {
      if (active) onHistoryChange(entries.map(entry => ({ ...entry, file: { name: entry.name } })));
    }).catch(error => { if (active) setHistoryMessage(error.message); });
    return () => { active = false; };
  }, [onHistoryChange]);

  async function confirmImport() {
    if (saving) return;
    setSaving(true);
    setFileError(false);
    try {
      const body = new FormData();
      body.append("file", preview.file);
      const entry = await (await fileRequest("", { method: "POST", body })).json();
      onHistoryChange(previous => [{ ...entry, file: preview.file }, ...previous.filter(item => item.id !== entry.id)]);
      setFileMessage(`Imported ${preview.file.name} successfully. ${entry.dashboardRecords > 0 || entry.dashboardStories > 0
        ? `${entry.dashboardRecords || 0} metrics and ${entry.dashboardStories || 0} student stories imported. Return Home to view them.`
        : "File saved for export. No supported metrics or student stories were found."}`);
      setPreview(null);
    } catch (error) {
      setFileError(true);
      setFileMessage(error.message);
      setPreview(null);
    } finally {
      setSaving(false);
    }
  }

  async function downloadOriginal(entry) {
    setHistoryMessage("");
    try { downloadBlob(await loadFile(entry), entry.file.name); }
    catch (error) { setHistoryMessage(error.message); }
  }

  async function selectFile(event) {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file) return;
    setFileError(true);
    if (!/\.(csv|xlsx?)$/i.test(file.name)) {
      setFileMessage("Choose a CSV or Excel file.");
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setFileMessage("Choose a file no larger than 10 MB.");
      return;
    }
    const version = ++selectionVersion.current;
    setReading(true);
    setFileError(false);
    setFileMessage("Preparing preview...");
    try {
      const [{ createSpreadsheetPreview }, buffer] = await Promise.all([
        import("../utils/spreadsheetPreview.js"), file.arrayBuffer(),
      ]);
      const sheets = createSpreadsheetPreview(buffer, file.name.split(".").pop().toLowerCase());
      if (version !== selectionVersion.current) return;
      setPreview({ file, sheets });
      setFileMessage("");
    } catch (error) {
      if (version === selectionVersion.current) {
        setFileError(true);
        setFileMessage(error.message || "Unable to read this file. Check its format and try again.");
      }
    } finally {
      if (version === selectionVersion.current) setReading(false);
    }
  }

  return (
    <div className="transfer-page">
      <div className="transfer-heading">
        <img className="transfer-flag" src={marylandFlag} alt="" />
        <div className="transfer-heading-text">
          <h1>Import / Export</h1>
        </div>
      </div>

      <div className="transfer-layout">
        <section className="transfer-card" aria-labelledby="import-title">
          <h2 id="import-title">Import data</h2>
          <div className="transfer-workspace import-workspace">
            <button className="import-button" type="button" aria-describedby="import-file-types"
              disabled={reading} onClick={() => fileInputRef.current?.click()}>Import file</button>
            <p id="import-file-types" className="import-file-hint">CSV or Excel · Up to 10 MB</p>
            <input ref={fileInputRef} type="file" hidden accept=".csv,.xls,.xlsx"
              aria-label="Choose CSV or Excel file" onChange={selectFile} />
            <p className={`import-file-status ${fileError ? "transfer-error" : ""}`} role={fileError ? "alert" : "status"}>{fileMessage}</p>
          </div>
        </section>

        <section className="transfer-card" aria-labelledby="export-title">
          <h2 id="export-title">Export data</h2>
          <ExportPanel history={history} />
        </section>
      </div>

      {preview && <FilePreviewDialog preview={preview} saving={saving}
        onCancel={() => { if (!saving) setPreview(null); }} onConfirm={confirmImport} />}

      <section className="transfer-card file-history" aria-labelledby="history-title">
        <h2 id="history-title">File history</h2>
        <p className="import-file-status transfer-error" role="alert">{historyMessage}</p>
        <div className="history-table-scroll" role="region" aria-label="File history" tabIndex={0}>
          <table className="history-table">
            <thead>
              <tr>
                <th scope="col">Added</th>
                <th scope="col">File name</th>
                <th scope="col">Format</th>
                <th scope="col">Download</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {history.length === 0 ? (
                <tr><td colSpan={5} className="history-empty">No files added yet.</td></tr>
              ) : history.map((entry) => {
                const { id, addedAt, file } = entry;
                return (
                <tr key={id}>
                  <td>{addedAt ? <time dateTime={addedAt}>{historyDateFormat.format(new Date(addedAt))}</time> : "Unknown"}</td>
                  <th scope="row" className="history-filename">{file.name}</th>
                  <td><span className="history-format">{file.name.split(".").pop().toUpperCase()}</span></td>
                  <td><button className="history-download" type="button"
                    aria-label={`Download ${file.name}`} onClick={() => downloadOriginal(entry)}>Download</button></td>
                  <td>Completed</td>
                </tr>
              ); })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
