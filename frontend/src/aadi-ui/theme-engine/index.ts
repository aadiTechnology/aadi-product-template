import { tokens } from "@aadi/design-tokens";
import schema from "./schema.json";

export type Layer = "platform" | "product" | "tenant" | "user";
export type ThemeMode = "light" | "dark" | "system";
export type Density = "compact" | "comfortable" | "spacious";

/** The UI configuration a layer may set. Every key is declared in schema.json with its allowed values; anything else is rejected. */
export interface UiConfig {
  branding?: { name?: string; logoUrl?: string };
  theme?: { mode?: ThemeMode; primaryColor?: string; secondaryColor?: string; fontFamily?: string; borderRadius?: number };
  layout?: { navigationMode?: "sidebar" | "top"; contentWidth?: "standard" | "wide" | "full" };
  components?: {
    Button?: { size?: "small" | "medium" | "large"; shape?: "rounded" | "square" | "pill" };
    DataTable?: { density?: Density; pageSize?: number };
  };
  localization?: { defaultLanguage?: string; timezone?: string; currency?: string };
}

export { schema };
export const SCHEMA_VERSION: number = schema.schemaVersion;
export const APPROVED_FONTS: readonly string[] = schema.approvedFonts;

const COLOR = /^#[0-9a-fA-F]{6}$/;
type RuleSpec = { type: string; values?: unknown[]; min?: number; max?: number };
type Rule = (v: unknown) => boolean;

function compile(r: RuleSpec): Rule {
  switch (r.type) {
    case "enum": return (v) => (r.values ?? []).includes(v);
    case "int": return (v) => Number.isInteger(v) && (v as number) >= (r.min ?? -Infinity) && (v as number) <= (r.max ?? Infinity);
    case "text": return (v) => typeof v === "string" && v.length > 0 && v.length <= (r.max ?? 0);
    case "color": return (v) => typeof v === "string" && COLOR.test(v);
    case "font": return (v) => typeof v === "string" && APPROVED_FONTS.includes(v);
    case "https_url": return (v) => {
      if (typeof v !== "string" || v.length === 0 || v.length > (r.max ?? 0) || /\s/.test(v)) return false;
      try { const u = new URL(v); return u.protocol === "https:" && !u.username && !u.password; } catch { return false; }
    };
    default: return () => false; // an unknown rule type accepts nothing
  }
}

/** key path -> rule, and the layers that may set it (a user may change how things look to them, not the tenant's branding). */
const SCHEMA: Record<string, { rule: Rule; layers: Layer[] }> = Object.fromEntries(
  Object.entries(schema.settings as Record<string, { rule: RuleSpec; layers: Layer[] }>).map(([path, s]) => [path, { rule: compile(s.rule), layers: s.layers }]),
);

export interface Problem { path: string; message: string }

function flatten(obj: unknown, prefix = ""): [string, unknown][] {
  if (obj === null || typeof obj !== "object" || Array.isArray(obj)) return [[prefix, obj]];
  return Object.entries(obj as Record<string, unknown>).flatMap(([k, v]) => flatten(v, prefix ? `${prefix}.${k}` : k));
}

/** Everything wrong with one layer's configuration; empty when it is valid. Unknown keys, values outside the allowed set and keys the layer may not set are all problems. */
export function validate(layer: Layer, config: unknown): Problem[] {
  if (config === undefined || config === null) return [];
  if (typeof config !== "object" || Array.isArray(config)) return [{ path: "", message: "A configuration must be an object." }];
  const problems: Problem[] = [];
  for (const [path, value] of flatten(config)) {
    const entry = SCHEMA[path];
    if (!entry) problems.push({ path, message: "Unknown setting." });
    else if (!entry.layers.includes(layer)) problems.push({ path, message: `The ${layer} layer may not set this.` });
    else if (!entry.rule(value)) problems.push({ path, message: "Value not allowed." });
  }
  return problems;
}

export const platformDefaults: UiConfig = {
  branding: { name: "Aadi" },
  theme: { mode: "system", primaryColor: tokens.colors.primary, secondaryColor: tokens.colors.secondary, fontFamily: "Roboto", borderRadius: tokens.radii.md },
  layout: { navigationMode: "sidebar", contentWidth: "standard" },
  components: { Button: { size: "medium", shape: "rounded" }, DataTable: { density: "comfortable", pageSize: 25 } },
  localization: { defaultLanguage: "en", timezone: "Asia/Kolkata", currency: "INR" },
};

function setPath(target: Record<string, any>, path: string, value: unknown): void {
  const keys = path.split(".");
  let node = target;
  for (const k of keys.slice(0, -1)) node = node[k] ??= {};
  node[keys[keys.length - 1]] = value;
}

/** platform < product < tenant < user. A layer that is missing or invalid is ignored (the UI must never break), and `rejected` says what was ignored and why. */
export function resolve(layers: Partial<Record<Layer, UiConfig | undefined>>): { config: UiConfig; rejected: { layer: Layer; problems: Problem[] }[] } {
  const config: Record<string, any> = {};
  const rejected: { layer: Layer; problems: Problem[] }[] = [];
  for (const [path, value] of flatten(platformDefaults)) setPath(config, path, value);
  for (const layer of ["platform", "product", "tenant", "user"] as Layer[]) {
    const given = layers[layer];
    const problems = validate(layer, given);
    if (problems.length) {
      rejected.push({ layer, problems });
      continue;
    }
    for (const [path, value] of given ? flatten(given) : []) setPath(config, path, value);
  }
  return { config: config as UiConfig, rejected };
}

/** Fills any missing keys of an already-resolved configuration from the platform defaults. It does not validate: the configuration was validated by `resolve` (or by the server). */
export function fill(config: UiConfig | undefined): UiConfig {
  const out: Record<string, any> = {};
  for (const [path, value] of flatten(platformDefaults)) setPath(out, path, value);
  for (const [path, value] of config ? flatten(config) : []) if (path && value !== undefined) setPath(out, path, value);
  return out as UiConfig;
}
