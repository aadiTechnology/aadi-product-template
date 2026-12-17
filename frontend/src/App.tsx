import { useEffect, useState } from "react";
import { resolve, type UiConfig } from "@aadi/theme-engine";
import { AadiProvider, AppShell, Button, PageHeader, Section } from "@aadi/web-ui";
import AppearancePage from "./Appearance";
import NotesPage from "./Notes";
import OrgAdmin from "./aadi-org/OrgAdmin";
import { api, ApiError, Me } from "./api";

/** Pages: add one entry here and one line in the render below. The shell, menu (drawer on phones), company theme and sign-in come from the Aadi kits. */
type Page = "home" | "notes" | "people" | "appearance";

function SignedOut({ reason }: { reason: string }) {
  return (
    <main style={{ maxWidth: 480, margin: "10vh auto", padding: 16 }}>
      <h1 style={{ fontSize: 24 }}>{document.title}</h1>
      <p>{reason}</p>
      <Button id="signin" href="/auth/login">Sign in with Aadi</Button>
    </main>
  );
}

export default function App() {
  const [me, setMe] = useState<Me | null>(null);
  const [reason, setReason] = useState("");
  const [page, setPage] = useState<Page>("home");
  const [tenantUi, setTenantUi] = useState<UiConfig>({});
  const [canStyle, setCanStyle] = useState(false);
  useEffect(() => {
    const err = new URLSearchParams(location.search).get("sign_in_error");
    api.me().then(setMe).catch((e) => setReason(err ? "Aadi Identity signed you in, but this product has no access for you yet. Ask your administrator." : (e as ApiError).status === 401 ? "Sign in to continue." : (e as ApiError).message));
  }, []);
  useEffect(() => { if (me) api.uiConfig().then((r) => { setTenantUi(r.config); setCanStyle(r.can_edit); }).catch(() => undefined); }, [me]);
  const { config } = resolve({ tenant: tenantUi });
  if (!me) return <AadiProvider config={config}>{reason ? <SignedOut reason={reason} /> : <main style={{ padding: 24 }}><p>Loading...</p></main>}</AadiProvider>;
  // What a person sees comes from their role's capabilities (/api/me caps). The server checks again on every call: hiding a page is only convenience.
  const nav = [{ key: "home", label: "Home" }, ...(me.caps.includes("notes.view") ? [{ key: "notes", label: "Notes" }] : []),
    ...(me.caps.includes("org.users.view") ? [{ key: "people", label: "People and roles" }] : []), ...(canStyle ? [{ key: "appearance", label: "Appearance" }] : [])];
  return (
    <AadiProvider config={config}>
      <AppShell nav={nav} current={page} onNavigate={(k) => setPage(k as Page)} userLabel={me.name || me.email} headerActions={<Button variant="text" href="/auth/logout">Sign out</Button>}>
        {page === "home" && (
          <>
            <PageHeader title="Home" subtitle={`Signed in to ${me.company_slug}`} />
            <Section title="Your product starts here">Replace this page with your first screen. Use the kit's Section, FormGrid, DataTable and dialogs so it looks and behaves like every other Aadi product.</Section>
          </>
        )}
        {page === "notes" && <NotesPage />}
        {/* People and roles comes from the organization kit, with its own markup; the styles are scoped to .legacy in styles.css. */}
        {page === "people" && <div className="legacy"><OrgAdmin base="/api" title="People and roles" /></div>}
        {page === "appearance" && canStyle && <AppearancePage current={tenantUi} onSaved={setTenantUi} />}
      </AppShell>
    </AadiProvider>
  );
}
