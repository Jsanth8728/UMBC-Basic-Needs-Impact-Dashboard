export async function fileRequest(path = "", options = {}) {
  let response;
  try {
    response = await fetch(`/api/files${path}`, {
      ...options,
      headers: { ...options.headers, Authorization: `Bearer ${localStorage.getItem("access_token") || ""}` },
    });
  } catch {
    throw new Error("Unable to connect to the server. Check your connection and try again.");
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new Error(typeof data?.detail === "string" ? data.detail :
      response.status === 413 ? "Choose a file no larger than 10 MB." : "File transfer failed. Please try again.");
  }
  return response;
}

export async function loadFile(entry) {
  if (entry.file instanceof Blob) return entry.file;
  const response = await fileRequest(`/${encodeURIComponent(entry.id)}`);
  return new File([await response.blob()], entry.file.name);
}

export function downloadBlob(blob, name) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
