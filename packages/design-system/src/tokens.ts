export const anytimeTokens = {
  colors: {
    primary: "#172B40",
    secondary: "#34495E",
    accent: "#D99A36",
    background: "#F2F4F5",
    surface: "#FFFFFF",
    text: "#252B32",
    textMuted: "#5C6873",
    border: "#DCE1E5",
    success: "#1E7E4E",
    warning: "#C97A16",
    danger: "#B9382C",
  },
  typography: {
    fontFamily: "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
  },
  radius: {
    sm: "0.375rem",
    md: "0.5rem",
    lg: "0.75rem",
  },
} as const;

export type AnytimeTokens = typeof anytimeTokens;
