import { useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiJson } from "../lib/api";
import { parseImportWorkbook, templateHref, type ImportKind } from "../lib/imports";
import type { ImportSummary } from "../types";
import { summarizeError } from "../lib/utils";
import { Badge, Button, Card, Icon } from "./ui";

export function ExcelImportPanel({
  kind,
  title,
  description,
  invalidateKeys,
  existingCount,
}: {
  kind: ImportKind;
  title: string;
  description: string;
  invalidateKeys: string[];
  existingCount: number | undefined;
}) {
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [mode, setMode] = useState<"append" | "replace">("append");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [rowCount, setRowCount] = useState<number | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: async () => {
      if (!selectedFile) {
        throw new Error("Choose an Excel file first.");
      }
      const rows = await parseImportWorkbook(kind, selectedFile);
      if (!rows.length) throw new Error("The workbook contains no data rows.");
      setRowCount(rows.length);
      return apiJson<ImportSummary>(`/imports/${kind}`, {
        method: "POST",
        body: JSON.stringify({ mode, rows }),
      });
    },
    onSuccess: async (result) => {
      for (const key of [...invalidateKeys, "jobs"]) {
        await queryClient.invalidateQueries({ queryKey: [key] });
      }
      setSuccess(`${result.imported} rows synced to this session.`);
      setSelectedFile(null);
      setRowCount(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    },
  });

  return (
    <Card className="import-card">
      <div className="import-card-header">
        <div>
          <h3>{title}</h3>
          <p>{description}</p>
        </div>
        <Badge tone="info">Excel</Badge>
      </div>
      <div className="import-card-body">
        <div className="import-layout">
          <div className="import-zone">
            <div className="field">
              <label>Import mode</label>
              <select value={mode} onChange={(event) => setMode(event.target.value as "append" | "replace")}>
                <option value="replace">Replace current session data</option>
                <option value="append">Append or update matching rows</option>
              </select>
            </div>
            <div className="field">
              {mode === "replace" && <p role="status">This import replaces all {existingCount ?? "existing"} records of this type in the selected session.</p>}
              <label>Workbook</label>
              <input
                ref={fileInputRef}
                type="file"
                accept=".xlsx,.xls"
                onChange={(event) => {
                  const nextFile = event.target.files?.[0] ?? null;
                  setSelectedFile(nextFile);
                  setSuccess(null);
                  setRowCount(null);
                }}
              />
            </div>
            <div className="summary-pill-row">
              <a className="btn btn-secondary" href={templateHref(kind)} download>
                <Icon name="download" />
                <span>Download Demo Template</span>
              </a>
              <Button
                icon={<Icon name="upload" />}
                onClick={() => mutation.mutate()}
                disabled={mutation.isPending || !selectedFile}
              >
                {mutation.isPending ? "Importing..." : "Import Workbook"}
              </Button>
            </div>
          </div>

          <div className="import-sidecard">
            <strong>Expected flow</strong>
            <ul className="import-checklist">
              <li>Download the matching template first</li>
              <li>Keep the header row unchanged</li>
              <li>Upload one workbook for this data area</li>
              <li>Use replace mode for a clean session reset</li>
            </ul>
          </div>
        </div>
        {selectedFile ? (
          <div className="inline-note">
            Selected: <strong>{selectedFile.name}</strong>
            {rowCount !== null ? ` | Parsed ${rowCount} rows` : ""}
          </div>
        ) : null}
        {success ? <div className="form-success-banner">{success}</div> : null}
        {mutation.error ? <div className="form-error-banner">{summarizeError(mutation.error)}</div> : null}
      </div>
    </Card>
  );
}
