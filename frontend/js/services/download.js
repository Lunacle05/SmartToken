/** Browser file download helper. */
export function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.style.display = 'none';
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 3000);
  // The browser chooses its configured download directory; no filesystem path
  // is available to the page. Return the requested filename, not a saved path.
  return filename;
}
