import { useCallback, useEffect, useState } from "react";
import { Alert, Button, ConfirmDialog, DataTable, FormGrid, PageHeader, Section, TextField } from "@aadi/web-ui";
import { api, ApiError, Note } from "./api";

/** The sample feature, and the pattern for yours: load, show in a DataTable, add with a FormGrid, confirm a delete with a dialog, show errors in an Alert. */
export default function NotesPage() {
  const [rows, setRows] = useState<Note[]>([]);
  const [body, setBody] = useState("");
  const [err, setErr] = useState("");
  const [removing, setRemoving] = useState<Note | null>(null);
  const load = useCallback(() => api.notes().then(setRows).catch((e) => setErr((e as ApiError).message)), []);
  useEffect(() => { load(); }, [load]);
  const run = async (fn: () => Promise<unknown>) => { setErr(""); try { await fn(); await load(); } catch (e) { setErr((e as ApiError).message); } };
  return (
    <>
      <PageHeader title="Notes" subtitle="Shared inside your company only" />
      <Section title="Add a note">
        <FormGrid><TextField label="Note" value={body} onChange={setBody} /></FormGrid>
        <Button disabled={!body.trim()} onClick={() => run(async () => { await api.addNote(body); setBody(""); })}>Add</Button>
        {err && <Alert severity="error">{err}</Alert>}
      </Section>
      <Section title="Notes">
        <DataTable label="Notes" rows={rows} getRowId={(n) => n.id} emptyMessage="No notes yet." pageSize={25}
          columns={[{ key: "body", header: "Note" }, { key: "author", header: "By" }, { key: "when", header: "When", render: (n) => new Date(n.created_at).toLocaleString() },
            { key: "act", header: "", render: (n) => <Button variant="text" onClick={() => setRemoving(n)}>Delete</Button> }]} />
      </Section>
      <ConfirmDialog open={!!removing} danger title="Delete this note?" message={removing?.body ?? ""} confirmLabel="Delete" onCancel={() => setRemoving(null)}
        onConfirm={() => { const n = removing; setRemoving(null); if (n) run(() => api.deleteNote(n.id)); }} />
    </>
  );
}
