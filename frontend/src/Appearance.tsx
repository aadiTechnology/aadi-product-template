import { useState } from "react";
import type { UiConfig } from "@aadi/theme-engine";
import { Alert, Button, PageHeader, Select, TextField } from "@aadi/web-ui";
import { api, ApiError } from "./api";

/** The company's look and feel. Only settings the Aadi UI kit allows can be saved; the server checks them again. Presentation only: it never changes what anyone may do. */
const FONTS = ["Roboto", "Inter", "Open Sans", "Lato", "system"].map((f) => ({ value: f, label: f === "system" ? "System font" : f }));

export default function AppearancePage({ current, onSaved }: { current: UiConfig; onSaved: (c: UiConfig) => void }) {
  const [f, setF] = useState({
    name: current.branding?.name ?? "", logoUrl: current.branding?.logoUrl ?? "", primary: current.theme?.primaryColor ?? "", secondary: current.theme?.secondaryColor ?? "",
    font: current.theme?.fontFamily ?? "", radius: String(current.theme?.borderRadius ?? ""), nav: current.layout?.navigationMode ?? "", shape: current.components?.Button?.shape ?? "",
  });
  const [msg, setMsg] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof f) => (v: string) => setF((p) => ({ ...p, [k]: v }));

  const build = (): Record<string, unknown> => {
    const out: Record<string, any> = {};
    if (f.name.trim()) (out.branding ??= {}).name = f.name.trim();
    if (f.logoUrl.trim()) (out.branding ??= {}).logoUrl = f.logoUrl.trim();
    if (f.primary.trim()) (out.theme ??= {}).primaryColor = f.primary.trim();
    if (f.secondary.trim()) (out.theme ??= {}).secondaryColor = f.secondary.trim();
    if (f.font) (out.theme ??= {}).fontFamily = f.font;
    if (f.radius.trim() !== "") (out.theme ??= {}).borderRadius = Number(f.radius);
    if (f.nav) (out.layout ??= {}).navigationMode = f.nav;
    if (f.shape) ((out.components ??= {}).Button ??= {}).shape = f.shape;
    return out;
  };
  const run = async (fn: () => Promise<UiConfig>, ok: string) => {
    setBusy(true); setMsg(null);
    try { const c = await fn(); onSaved(c); setMsg({ kind: "success", text: ok }); } catch (e) { setMsg({ kind: "error", text: (e as ApiError).message }); } finally { setBusy(false); }
  };
  const grid = { display: "grid", gap: 16, gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", margin: "16px 0" } as const;
  return (
    <>
      <PageHeader title="Appearance" subtitle="Your company's name, logo, colours and layout, for everyone in the company" />
      {msg && <Alert severity={msg.kind}>{msg.text}</Alert>}
      <div style={grid}>
        <TextField label="Company name shown in the menu" value={f.name} onChange={set("name")} helperText="Up to 60 characters" />
        <TextField label="Logo address (https only)" value={f.logoUrl} onChange={set("logoUrl")} placeholder="https://example.com/logo.png" />
        <TextField label="Main colour" value={f.primary} onChange={set("primary")} placeholder="#2457d6" helperText="Six-digit hex such as #2457d6" />
        <TextField label="Second colour" value={f.secondary} onChange={set("secondary")} placeholder="#00897b" />
        <Select label="Font" value={f.font} emptyLabel="Platform default" options={FONTS} onChange={set("font")} />
        <TextField label="Corner roundness (0 to 24)" type="number" value={f.radius} onChange={set("radius")} />
        <Select label="Menu position on wide screens" value={f.nav} emptyLabel="Platform default" options={[{ value: "sidebar", label: "Side" }, { value: "top", label: "Top" }]} onChange={set("nav")} />
        <Select label="Button shape" value={f.shape} emptyLabel="Platform default" options={[{ value: "rounded", label: "Rounded" }, { value: "square", label: "Square" }, { value: "pill", label: "Pill" }]} onChange={set("shape")} />
      </div>
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
        <Button loading={busy} onClick={() => run(async () => (await api.saveUiConfig(build())).config, "Saved. Everyone in the company sees this the next time they open the app.")}>Save</Button>
        <Button variant="secondary" disabled={busy} onClick={() => run(async () => { await api.resetUiConfig(); setF({ name: "", logoUrl: "", primary: "", secondary: "", font: "", radius: "", nav: "", shape: "" }); return {}; }, "Back to the Aadi look.")}>Reset to the Aadi look</Button>
      </div>
    </>
  );
}
