/** Platform defaults. Products and tenants may override only what @aadi/theme-engine allows. No React, MUI or React Native here. */
export const colors = {
  primary: "#2457d6",
  secondary: "#00897b",
  success: "#1b7f4b",
  warning: "#a56a00",
  danger: "#c0392b",
  ink: "#1c2540",
  muted: "#5d6785",
  line: "#dfe3ee",
  surface: "#ffffff",
  background: "#f6f7fb",
} as const;

export const typography = {
  fontFamily: 'system-ui, "Segoe UI", Roboto, sans-serif',
  size: { xs: 12, sm: 14, md: 16, lg: 20, xl: 26 },
  weight: { regular: 400, medium: 500, bold: 700 },
} as const;

export const spacing = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32 } as const;
export const radii = { none: 0, sm: 4, md: 8, lg: 12, pill: 999 } as const;
export const breakpoints = { sm: 600, md: 900, lg: 1200, xl: 1536 } as const;

export const tokens = { colors, typography, spacing, radii, breakpoints } as const;
export type Tokens = typeof tokens;
