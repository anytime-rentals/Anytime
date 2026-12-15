export const anytimeTokens = {
  colors: {
    primary: "#172B40",
    secondary: "#34495E",
    accent: "#D99A36",
    accentHover: "#C48728",
    background: "#F2F4F5",
    surface: "#FFFFFF",
    surfaceSubtle: "#F8FAFB",
    text: "#252B32",
    textMuted: "#5C6873",
    border: "#DCE1E5",
    borderStrong: "#C6CDD4",
    success: "#1E7E4E",
    warning: "#C97A16",
    danger: "#B9382C",
  },
  fontFamily: {
    sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
  },
  radii: {
    sm: "0.375rem",
    md: "0.5rem",
    lg: "0.75rem",
    xl: "1rem",
    full: "9999px",
  },
  shadows: {
    xs: "0 1px 2px 0 rgba(23, 43, 64, 0.04)",
    sm: "0 1px 3px 0 rgba(23, 43, 64, 0.06), 0 1px 2px -1px rgba(23, 43, 64, 0.04)",
    md: "0 6px 16px -4px rgba(23, 43, 64, 0.08), 0 2px 6px -2px rgba(23, 43, 64, 0.04)",
    lg: "0 16px 32px -8px rgba(23, 43, 64, 0.14), 0 4px 12px -4px rgba(23, 43, 64, 0.06)",
  },
} as const;

export type AnytimeTokens = typeof anytimeTokens;
