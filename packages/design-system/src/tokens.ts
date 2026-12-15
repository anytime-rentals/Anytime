export const anytimeTokens = {
  colors: {
    primaryYellow: "#F5C542",
    secondaryYellow: "#E9AD16",
    amber: "#D99B00",
    lightYellow: "#FFF1BD",
    creamBackground: "#FFF9E8",
    whiteSurface: "#FFFFFF",
    primaryText: "#242424",
    secondaryText: "#737373",
    border: "#EAEAEA",
    success: "#166534",
    warning: "#B45309",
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
    "2xl": "1.25rem",
    full: "9999px",
  },
  shadows: {
    xs: "0 1px 2px 0 rgba(36, 36, 36, 0.04)",
    sm: "0 2px 8px -2px rgba(36, 36, 36, 0.06), 0 1px 3px -1px rgba(36, 36, 36, 0.04)",
    md: "0 8px 24px -6px rgba(36, 36, 36, 0.08), 0 2px 6px -2px rgba(36, 36, 36, 0.04)",
    lg: "0 18px 36px -10px rgba(36, 36, 36, 0.12), 0 4px 12px -4px rgba(36, 36, 36, 0.05)",
  },
} as const;

export type AnytimeTokens = typeof anytimeTokens;
