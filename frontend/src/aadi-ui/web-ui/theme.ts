import { createTheme, type Theme } from "@mui/material/styles";
import { tokens } from "@aadi/design-tokens";
import { platformDefaults, type UiConfig } from "@aadi/theme-engine";

const FONT_STACKS: Record<string, string> = {
  Roboto: '"Roboto", "Helvetica", "Arial", sans-serif',
  Inter: '"Inter", "Helvetica", "Arial", sans-serif',
  "Open Sans": '"Open Sans", "Helvetica", "Arial", sans-serif',
  Lato: '"Lato", "Helvetica", "Arial", sans-serif',
  system: 'system-ui, -apple-system, "Segoe UI", sans-serif',
};
const SHAPE_RADIUS = { rounded: 8, square: 0, pill: 999 } as const;

/** The MUI theme for a resolved configuration. Pure: the same configuration always gives the same theme. `prefersDark` decides "system" mode. */
export function buildTheme(config: UiConfig, prefersDark = false): Theme {
  const t = { ...platformDefaults.theme, ...config.theme };
  const mode = t.mode === "system" ? (prefersDark ? "dark" : "light") : (t.mode ?? "light");
  const button = { ...platformDefaults.components?.Button, ...config.components?.Button };
  return createTheme({
    palette: { mode, primary: { main: t.primaryColor ?? tokens.colors.primary }, secondary: { main: t.secondaryColor ?? tokens.colors.secondary } },
    typography: { fontFamily: FONT_STACKS[t.fontFamily ?? "Roboto"] ?? FONT_STACKS.Roboto },
    shape: { borderRadius: t.borderRadius ?? tokens.radii.md },
    components: {
      MuiCssBaseline: {
        styleOverrides: {
          // Safari and iOS: stop automatic text enlargement in landscape; keep long words from forcing sideways scrolling; use the dynamic viewport where supported.
          html: { WebkitTextSizeAdjust: "100%", textSizeAdjust: "100%" },
          body: { overflowWrap: "anywhere", minHeight: "100vh", "@supports (min-height: 100dvh)": { minHeight: "100dvh" } },
          "img, svg, video": { maxWidth: "100%" },
        },
      },
      // 16px inputs on small screens: iOS Safari zooms the page into any field below 16px.
      MuiInputBase: { styleOverrides: { input: { "@media (max-width:599.95px)": { fontSize: 16 } } } },
      MuiButton: { defaultProps: { size: button.size ?? "medium", disableElevation: true }, styleOverrides: { root: { borderRadius: SHAPE_RADIUS[button.shape ?? "rounded"], textTransform: "none", "@media (pointer: coarse)": { minHeight: 44, minWidth: 44 } } } },
      MuiIconButton: { styleOverrides: { root: { "@media (pointer: coarse)": { minHeight: 44, minWidth: 44 } } } },
      MuiTab: { styleOverrides: { root: { "@media (pointer: coarse)": { minHeight: 48 } } } },
      MuiListItemButton: { styleOverrides: { root: { "@media (pointer: coarse)": { minHeight: 48 } } } },
    },
  });
}
