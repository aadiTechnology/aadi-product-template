import { createContext, useContext, useMemo, type ReactNode } from "react";
import { CssBaseline, ThemeProvider, useMediaQuery } from "@mui/material";
import { fill, platformDefaults, type UiConfig } from "@aadi/theme-engine";
import { buildTheme } from "./theme";

const ConfigContext = createContext<UiConfig>(platformDefaults);

/** The resolved UI configuration of the current session (platform < product < tenant < user). Components read their defaults from here. */
export function useAadiConfig(): UiConfig {
  return useContext(ConfigContext);
}

/** Wrap the app once. `config` is the already-resolved configuration (for example from `resolve(...)` or the product's /api/ui-config); missing keys fall back to the platform defaults. */
export function AadiProvider({ config, children, baseline = true }: { config?: UiConfig; children: ReactNode; baseline?: boolean }) {
  const prefersDark = useMediaQuery("(prefers-color-scheme: dark)");
  const full = useMemo(() => fill(config), [config]);
  const theme = useMemo(() => buildTheme(full, prefersDark), [full, prefersDark]);
  return (
    <ConfigContext.Provider value={full}>
      <ThemeProvider theme={theme}>
        {baseline && <CssBaseline />}
        {children}
      </ThemeProvider>
    </ConfigContext.Provider>
  );
}
