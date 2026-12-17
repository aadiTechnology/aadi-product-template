import { useEffect, useMemo, useState, type ReactNode } from "react";
import {
  Alert as MuiAlert, AppBar, Badge, Box, Button as MuiButton, Card, CardActionArea, CardContent, Checkbox as MuiCheckbox, Chip, CircularProgress, Container, Divider, FormControlLabel, Popover, TableFooter, Dialog, DialogActions, DialogContent,
  DialogContentText, DialogTitle, Drawer, IconButton, List, ListItemButton, ListItemText, MenuItem, Snackbar, Stack, Tab, Table, TableBody, TableCell,
  TableContainer, TableHead, TablePagination, TableRow, Tabs, TextField as MuiTextField, Toolbar, Typography, useMediaQuery, useTheme,
  type ButtonProps as MuiButtonProps,
} from "@mui/material";
import { useAadiConfig } from "./AadiProvider";

// ---- Buttons ---------------------------------------------------------------------------------------------------------------------
export interface ButtonProps extends Omit<MuiButtonProps, "color" | "variant"> {
  variant?: "primary" | "secondary" | "text" | "danger";
  /** Shows a spinner and blocks clicks while work is in progress. */
  loading?: boolean;
  /** Makes the button a link (for example a download); `target` and `rel` apply to it. */
  href?: string; target?: string; rel?: string;
}
/** Size and shape come from the tenant's configuration (components.Button). */
export function Button({ variant = "primary", loading = false, disabled, children, ...rest }: ButtonProps) {
  const muiVariant = variant === "primary" || variant === "danger" ? "contained" : variant === "secondary" ? "outlined" : "text";
  return (
    <MuiButton {...rest} variant={muiVariant} color={variant === "danger" ? "error" : "primary"} disabled={disabled || loading} aria-busy={loading || undefined}
      startIcon={loading ? <CircularProgress size={16} color="inherit" aria-hidden /> : rest.startIcon}>
      {children}
    </MuiButton>
  );
}

// ---- Form fields -----------------------------------------------------------------------------------------------------------------
export interface TextFieldProps {
  label: string; value: string; onChange: (value: string) => void; type?: "text" | "email" | "password" | "number" | "date" | "month" | "time" | "tel" | "search";
  required?: boolean; disabled?: boolean; error?: string; helperText?: string; placeholder?: string; multiline?: boolean; name?: string;
  /** For number, date and month fields. */
  min?: number | string; max?: number | string; step?: number | string;
}
export function TextField({ label, value, onChange, type = "text", required, disabled, error, helperText, placeholder, multiline, name, min, max, step }: TextFieldProps) {
  return (
    <MuiTextField label={label} value={value} onChange={(e) => onChange(e.target.value)} type={type} required={required} disabled={disabled} name={name}
      error={!!error} helperText={error || helperText} placeholder={placeholder} multiline={multiline} fullWidth size="small" slotProps={{ inputLabel: { shrink: ["date", "month", "time"].includes(type) ? true : undefined }, htmlInput: { min, max, step } }} />
  );
}

export interface SelectOption { value: string; label: string }
export function Select({ label, value, onChange, options, required, disabled, error, emptyLabel }: {
  label: string; value: string; onChange: (value: string) => void; options: SelectOption[]; required?: boolean; disabled?: boolean; error?: string; emptyLabel?: string;
}) {
  return (
    <MuiTextField select label={label} value={value} onChange={(e) => onChange(e.target.value)} required={required} disabled={disabled} error={!!error} helperText={error}
      fullWidth size="small" slotProps={{ select: { displayEmpty: !!emptyLabel }, inputLabel: { shrink: emptyLabel ? true : undefined } }}>
      {emptyLabel !== undefined && <MenuItem value="">{emptyLabel}</MenuItem>}
      {options.map((o) => <MenuItem key={o.value} value={o.value}>{o.label}</MenuItem>)}
    </MuiTextField>
  );
}

// ---- Data display ----------------------------------------------------------------------------------------------------------------
export interface Column<T> { key: string; header: string; render?: (row: T) => ReactNode; align?: "left" | "right" | "center" }

/** Density and page size come from the configuration (components.DataTable) unless the screen overrides them. Shows the empty and loading states itself. */
export function DataTable<T>({ columns, rows, getRowId, label, onRowClick, loading, emptyMessage = "Nothing to show yet.", pageSize, density, footer }: {
  columns: Column<T>[]; rows: T[]; getRowId: (row: T) => string; label: string; onRowClick?: (row: T) => void; loading?: boolean; emptyMessage?: string;
  pageSize?: number; density?: "compact" | "comfortable" | "spacious";
  /** A summary line (for example totals): cell content by column key. */
  footer?: Record<string, ReactNode>;
}) {
  const cfg = useAadiConfig().components?.DataTable;
  const size = pageSize ?? cfg?.pageSize ?? 25;
  const dens = density ?? cfg?.density ?? "comfortable";
  const [page, setPage] = useState(0);
  useEffect(() => { if (page > 0 && page * size >= rows.length) setPage(0); }, [rows.length, size, page]);
  const visible = useMemo(() => rows.slice(page * size, page * size + size), [rows, page, size]);
  const phone = useMediaQuery(useTheme().breakpoints.down("sm"));
  if (loading) return <LoadingState />;
  if (!rows.length) return <EmptyState title={emptyMessage} />;
  const pad = dens === "compact" ? 0.5 : dens === "spacious" ? 2 : 1;
  const paging = rows.length > size && (
    <TablePagination component="div" count={rows.length} page={page} rowsPerPage={size} rowsPerPageOptions={[size]} onPageChange={(_, p) => setPage(p)}
      sx={{ ".MuiTablePagination-toolbar": { flexWrap: "wrap", justifyContent: "center" }, ".MuiTablePagination-spacer": { display: phone ? "none" : undefined } }} />
  );
  if (phone) {
    // Phones: one card per row instead of a wide table (the architecture says not to force a desktop table onto a small screen).
    return (
      <Box>
        <Stack component="ul" spacing={1} aria-label={label} sx={{ listStyle: "none", p: 0, m: 0 }}>
          {visible.map((r) => {
            const body = (
              <CardContent sx={{ py: pad + 0.5 }}>
                {columns.map((c) => (
                  <Box key={c.key} sx={{ display: "flex", justifyContent: "space-between", gap: 2, py: 0.25 }}>
                    <Typography variant="body2" color="text.secondary" sx={{ flexShrink: 0 }}>{c.header}</Typography>
                    <Typography variant="body2" component="div" sx={{ textAlign: "right", minWidth: 0 }}>{c.render ? c.render(r) : String((r as Record<string, unknown>)[c.key] ?? "")}</Typography>
                  </Box>
                ))}
              </CardContent>
            );
            return (
              <Card component="li" key={getRowId(r)} variant="outlined">
                {onRowClick ? <CardActionArea onClick={() => onRowClick(r)}>{body}</CardActionArea> : body}
              </Card>
            );
          })}
        </Stack>
        {footer && (
          <Card variant="outlined" sx={{ mt: 1 }}><CardContent sx={{ py: pad + 0.5 }}>
            {columns.filter((c) => footer[c.key] !== undefined).map((c) => (
              <Box key={c.key} sx={{ display: "flex", justifyContent: "space-between", gap: 2 }}>
                <Typography variant="body2" color="text.secondary">{c.header}</Typography><Typography variant="body2" component="div" sx={{ fontWeight: 600 }}>{footer[c.key]}</Typography>
              </Box>
            ))}
          </CardContent></Card>
        )}
        {paging}
      </Box>
    );
  }
  return (
    <Box>
      <TableContainer sx={{ overflowX: "auto", WebkitOverflowScrolling: "touch" }}>
        <Table aria-label={label} size={dens === "compact" ? "small" : "medium"}>
          <TableHead><TableRow>{columns.map((c) => <TableCell key={c.key} align={c.align} sx={{ fontWeight: 600, py: pad }}>{c.header}</TableCell>)}</TableRow></TableHead>
          <TableBody>
            {visible.map((r) => (
              <TableRow key={getRowId(r)} hover={!!onRowClick} onClick={onRowClick ? () => onRowClick(r) : undefined} sx={onRowClick ? { cursor: "pointer" } : undefined}>
                {columns.map((c) => <TableCell key={c.key} align={c.align} sx={{ py: pad }}>{c.render ? c.render(r) : String((r as Record<string, unknown>)[c.key] ?? "")}</TableCell>)}
              </TableRow>
            ))}
          </TableBody>
          {footer && (
            <TableFooter><TableRow>{columns.map((c) => <TableCell key={c.key} align={c.align} sx={{ fontWeight: 700, py: pad }}>{footer[c.key] ?? ""}</TableCell>)}</TableRow></TableFooter>
          )}
        </Table>
      </TableContainer>
      {paging}
    </Box>
  );
}

// ---- Feedback --------------------------------------------------------------------------------------------------------------------
export function Alert({ severity = "error", children }: { severity?: "error" | "warning" | "info" | "success"; children: ReactNode }) {
  return <MuiAlert severity={severity} role="alert">{children}</MuiAlert>;
}

export function Toast({ open, message, severity = "success", onClose }: { open: boolean; message: string; severity?: "error" | "warning" | "info" | "success"; onClose: () => void }) {
  return (
    <Snackbar open={open} autoHideDuration={5000} onClose={onClose} anchorOrigin={{ vertical: "bottom", horizontal: "center" }}>
      <MuiAlert severity={severity} onClose={onClose} variant="filled" role="status">{message}</MuiAlert>
    </Snackbar>
  );
}

export function ConfirmDialog({ open, title, message, confirmLabel = "Confirm", cancelLabel = "Cancel", danger, busy, onConfirm, onCancel }: {
  open: boolean; title: string; message: ReactNode; confirmLabel?: string; cancelLabel?: string; danger?: boolean; busy?: boolean; onConfirm: () => void; onCancel: () => void;
}) {
  const phone = useMediaQuery(useTheme().breakpoints.down("sm"));
  return (
    <Dialog open={open} onClose={onCancel} aria-labelledby="aadi-confirm-title" fullScreen={phone} fullWidth maxWidth="xs">
      <DialogTitle id="aadi-confirm-title">{title}</DialogTitle>
      <DialogContent><DialogContentText component="div">{message}</DialogContentText></DialogContent>
      <DialogActions>
        <Button variant="text" onClick={onCancel} disabled={busy}>{cancelLabel}</Button>
        <Button variant={danger ? "danger" : "primary"} onClick={onConfirm} loading={busy} autoFocus>{confirmLabel}</Button>
      </DialogActions>
    </Dialog>
  );
}

// ---- Utility states --------------------------------------------------------------------------------------------------------------
export function EmptyState({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  return (
    <Stack alignItems="center" spacing={1} sx={{ py: 6, textAlign: "center" }} role="status">
      <Typography variant="h6">{title}</Typography>
      {description && <Typography color="text.secondary">{description}</Typography>}
      {action}
    </Stack>
  );
}
export function LoadingState({ label = "Loading" }: { label?: string }) {
  return (
    <Stack alignItems="center" sx={{ py: 6 }} role="status" aria-live="polite">
      <CircularProgress aria-label={label} />
    </Stack>
  );
}

// ---- Layout ----------------------------------------------------------------------------------------------------------------------
export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <Stack direction={{ xs: "column", sm: "row" }} justifyContent="space-between" alignItems={{ xs: "stretch", sm: "flex-start" }} sx={{ mb: 2 }} spacing={2}>
      <Box sx={{ minWidth: 0 }}><Typography variant="h5" component="h1">{title}</Typography>{subtitle && <Typography color="text.secondary">{subtitle}</Typography>}</Box>
      {actions && <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap">{actions}</Stack>}
    </Stack>
  );
}

export interface NavItem { key: string; label: string }
const WIDTHS = { standard: "lg", wide: "xl", full: false } as const;

/** The page frame: brand (name and logo from the tenant's branding), navigation, and the content width (layout.contentWidth).
 *  Laptop and tablet landscape: a sidebar, or top tabs when the tenant chose layout.navigationMode "top". Phones and tablet portrait: a menu button that opens a drawer.
 *  Notched phones: the frame keeps clear of the safe areas (add `viewport-fit=cover` to the page's viewport meta tag). */
export function AppShell({ nav, current, onNavigate, userLabel, headerActions, children }: {
  nav: NavItem[]; current: string; onNavigate: (key: string) => void; userLabel?: string; headerActions?: ReactNode; children: ReactNode;
}) {
  const cfg = useAadiConfig();
  const compact = useMediaQuery(useTheme().breakpoints.down("md"));
  const [drawer, setDrawer] = useState(false);
  const wantsTop = cfg.layout?.navigationMode === "top";
  const brand = cfg.branding?.name ?? "Aadi";
  const logo = cfg.branding?.logoUrl;
  const width = WIDTHS[cfg.layout?.contentWidth ?? "standard"];
  const go = (key: string) => { setDrawer(false); onNavigate(key); };
  const links = (
    <List>
      {nav.map((n) => (
        <ListItemButton key={n.key} selected={n.key === current} onClick={() => go(n.key)} aria-current={n.key === current ? "page" : undefined}>
          <ListItemText primary={n.label} />
        </ListItemButton>
      ))}
    </List>
  );
  const inset = { paddingLeft: "env(safe-area-inset-left)", paddingRight: "env(safe-area-inset-right)" };
  return (
    <Box sx={{ minHeight: "100vh", "@supports (min-height: 100dvh)": { minHeight: "100dvh" }, bgcolor: "background.default", display: "flex", flexDirection: "column" }}>
      <AppBar position="static" color="primary" elevation={0} sx={{ paddingTop: "env(safe-area-inset-top)", ...inset }}>
        <Toolbar sx={{ gap: 1, minWidth: 0 }}>
          {compact && (
            <IconButton color="inherit" edge="start" aria-label="Open menu" aria-expanded={drawer} onClick={() => setDrawer(true)}>
              <Box component="span" aria-hidden sx={{ fontSize: 24, lineHeight: 1 }}>☰</Box>
            </IconButton>
          )}
          {logo && <Box component="img" src={logo} alt="" sx={{ height: 32, maxWidth: 120, objectFit: "contain" }} />}
          <Typography variant="h6" component="div" noWrap sx={{ flexGrow: 1, minWidth: 0 }}>{brand}</Typography>
          {headerActions}
          {userLabel && <Typography variant="body2" noWrap sx={{ display: { xs: "none", sm: "block" }, maxWidth: 200 }}>{userLabel}</Typography>}
        </Toolbar>
        {!compact && wantsTop && (
          <Tabs value={current} onChange={(_, v) => onNavigate(v)} textColor="inherit" indicatorColor="secondary" variant="scrollable" scrollButtons="auto" aria-label="Main navigation">
            {nav.map((n) => <Tab key={n.key} value={n.key} label={n.label} />)}
          </Tabs>
        )}
      </AppBar>
      <Box sx={{ display: "flex", flex: 1, minWidth: 0, ...inset }}>
        {!compact && !wantsTop && (
          <Box component="nav" aria-label="Main navigation" sx={{ width: 220, flexShrink: 0, borderRight: 1, borderColor: "divider" }}>{links}</Box>
        )}
        <Container maxWidth={width} component="main" sx={{ py: { xs: 2, md: 3 }, px: { xs: 1.5, sm: 3 }, flex: 1, minWidth: 0, paddingBottom: "calc(16px + env(safe-area-inset-bottom))" }}>{children}</Container>
      </Box>
      {compact && (
        <Drawer open={drawer} onClose={() => setDrawer(false)} ModalProps={{ keepMounted: false }} PaperProps={{ component: "nav", "aria-label": "Main navigation", sx: { width: 260, maxWidth: "85vw" } } as object}>
          {links}
        </Drawer>
      )}
    </Box>
  );
}


// ---- Additional components used by Employee Management ---------------------------------------------------------------------------
/** A titled block of content (the "card" of a screen). Use one per task: a form, a table, a summary. */
export function Section({ title, actions, children, id }: { title?: string; actions?: ReactNode; children: ReactNode; id?: string }) {
  return (
    <Card variant="outlined" id={id} component="section" aria-label={title} sx={{ mb: 2 }}>
      <CardContent>
        {(title || actions) && (
          <Stack direction="row" justifyContent="space-between" alignItems="center" flexWrap="wrap" useFlexGap spacing={1} sx={{ mb: 1.5 }}>
            {title && <Typography variant="h6" component="h2">{title}</Typography>}
            {actions}
          </Stack>
        )}
        {children}
      </CardContent>
    </Card>
  );
}

/** Responsive form layout: as many columns as fit (each at least `min` px wide), one column on a phone. */
export function FormGrid({ children, min = 220 }: { children: ReactNode; min?: number }) {
  return <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: `repeat(auto-fit, minmax(min(100%, ${min}px), 1fr))`, my: 2 }}>{children}</Box>;
}

/** A row of buttons that wraps on small screens. */
export function ButtonRow({ children }: { children: ReactNode }) {
  return <Stack direction="row" spacing={1.5} useFlexGap flexWrap="wrap" sx={{ mt: 1 }}>{children}</Stack>;
}

/** Short secondary text. */
export function Caption({ children }: { children: ReactNode }) {
  return <Typography variant="body2" color="text.secondary" component="span">{children}</Typography>;
}

/** A status label: tone gives the meaning (success, warning, error, neutral), never colour alone: the text always says it. */
export function StatusChip({ label, tone = "neutral" }: { label: string; tone?: "success" | "warning" | "error" | "neutral" }) {
  const color = tone === "success" ? "success" : tone === "warning" ? "warning" : tone === "error" ? "error" : "default";
  return <Chip size="small" label={label} color={color} variant="outlined" />;
}

export function Checkbox({ label, checked, onChange, disabled }: { label: string; checked: boolean; onChange: (checked: boolean) => void; disabled?: boolean }) {
  return <FormControlLabel disabled={disabled} label={label} control={<MuiCheckbox checked={checked} onChange={(e) => onChange(e.target.checked)} />} />;
}

/** Tabs that scroll sideways on a phone instead of overflowing. */
export function TabBar({ tabs, value, onChange, label }: { tabs: { key: string; label: string }[]; value: string; onChange: (key: string) => void; label: string }) {
  return (
    <Tabs value={tabs.some((t) => t.key === value) ? value : false} onChange={(_, v) => onChange(v)} variant="scrollable" scrollButtons="auto" allowScrollButtonsMobile aria-label={label} sx={{ mb: 2, borderBottom: 1, borderColor: "divider" }}>
      {tabs.map((t) => <Tab key={t.key} value={t.key} label={t.label} />)}
    </Tabs>
  );
}

/** Asks for one line of text (replaces the browser's prompt box). `onSubmit` receives the trimmed text; an empty answer keeps the dialog open. */
export function PromptDialog({ open, title, label, initialValue = "", submitLabel = "Save", cancelLabel = "Cancel", multiline, onSubmit, onCancel }: {
  open: boolean; title: string; label: string; initialValue?: string; submitLabel?: string; cancelLabel?: string; multiline?: boolean; onSubmit: (value: string) => void; onCancel: () => void;
}) {
  const phone = useMediaQuery(useTheme().breakpoints.down("sm"));
  const [value, setValue] = useState(initialValue);
  useEffect(() => { if (open) setValue(initialValue); }, [open, initialValue]);
  return (
    <Dialog open={open} onClose={onCancel} aria-labelledby="aadi-prompt-title" fullScreen={phone} fullWidth maxWidth="xs">
      <DialogTitle id="aadi-prompt-title">{title}</DialogTitle>
      <DialogContent sx={{ pt: "8px !important" }}><TextField label={label} value={value} onChange={setValue} multiline={multiline} /></DialogContent>
      <DialogActions>
        <Button variant="text" onClick={onCancel}>{cancelLabel}</Button>
        <Button disabled={!value.trim()} onClick={() => onSubmit(value.trim())}>{submitLabel}</Button>
      </DialogActions>
    </Dialog>
  );
}

export interface NoticeItem { id: string; message: string; time: string; read: boolean }
/** A notices button with an unread count and a list that opens beneath it (a full-width sheet on phones). */
export function NoticeMenu({ items, unread, onOpenItem, onMarkAllRead, onOpen, label = "Notices" }: {
  items: NoticeItem[]; unread: number; onOpenItem: (item: NoticeItem) => void; onMarkAllRead?: () => void; onOpen?: () => void; label?: string;
}) {
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  return (
    <>
      <Button variant="secondary" aria-haspopup="dialog" aria-expanded={!!anchor} onClick={(e) => { setAnchor(e.currentTarget); onOpen?.(); }}>
        <Badge badgeContent={unread} color="error" max={99} sx={{ "& .MuiBadge-badge": { right: -14 } }}>{label}</Badge>
      </Button>
      <Popover open={!!anchor} anchorEl={anchor} onClose={() => setAnchor(null)} anchorOrigin={{ vertical: "bottom", horizontal: "right" }} transformOrigin={{ vertical: "top", horizontal: "right" }}
        slotProps={{ paper: { role: "dialog", "aria-label": label, sx: { width: "min(360px, 94vw)", maxHeight: "70vh" } } }}>
        <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ px: 2, pt: 1.5 }}>
          <Typography variant="subtitle1" component="h2">{label}</Typography>
          {unread > 0 && onMarkAllRead && <Button variant="text" onClick={onMarkAllRead}>Mark all read</Button>}
        </Stack>
        <Divider />
        {items.length === 0 && <Typography color="text.secondary" sx={{ p: 2 }}>Nothing yet.</Typography>}
        <List disablePadding>
          {items.map((n) => (
            <ListItemButton key={n.id} onClick={() => { setAnchor(null); onOpenItem(n); }}>
              <ListItemText primary={n.message} secondary={n.time} primaryTypographyProps={{ fontWeight: n.read ? 400 : 700 }} />
            </ListItemButton>
          ))}
        </List>
      </Popover>
    </>
  );
}
