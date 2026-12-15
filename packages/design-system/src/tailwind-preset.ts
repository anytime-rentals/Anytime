import type { Config } from "tailwindcss";

export const anytimeTailwindPreset: Partial<Config> = {
  theme: {
    extend: {
      colors: {
        brand: {
          primary: "#172B40",
          secondary: "#34495E",
          accent: "#D99A36",
          background: "#F2F4F5",
          surface: "#FFFFFF",
          subtle: "#F8FAFB",
          text: "#252B32",
          muted: "#5C6873",
          border: "#DCE1E5",
          success: "#1E7E4E",
          warning: "#C97A16",
          danger: "#B9382C",
        },
      },
      fontFamily: {
        sans: [
          "var(--font-inter)",
          "Inter",
          "system-ui",
          "-apple-system",
          "sans-serif",
        ],
      },
      boxShadow: {
        card: "0 1px 3px 0 rgba(23, 43, 64, 0.06), 0 1px 2px -1px rgba(23, 43, 64, 0.04)",
        "card-hover":
          "0 8px 20px -4px rgba(23, 43, 64, 0.1), 0 2px 6px -2px rgba(23, 43, 64, 0.05)",
      },
    },
  },
};
