type ExportJsonProps = {
  filename: string;
  payload: unknown;
  label?: string;
  className?: string;
};

export function ExportJson({ filename, payload, label = "Export JSON", className }: ExportJsonProps) {
  function download() {
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename.endsWith(".json") ? filename : `${filename}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <button type="button" className={className ?? "btn btn--xs btn--ghost"} onClick={download}>
      {label}
    </button>
  );
}
