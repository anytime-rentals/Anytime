import type { Config } from "tailwindcss";

export const anytimeTailwindPreset: Partial<Config> = {
  theme: {
    extend: {
      colors: {
        brand: {
          primary: "#F5C542",
          secondary: "#E9AD16",
          amber: "#D99B00",
          lightYellow: "#FFF1BD",
          cream: "#FFF9E8",
          surface: "#FFFFFF",
          text: "#242424",
          muted: "#737373",
          border: "#EAEAEA",
          success: "#166534",
          warning: "#B45309",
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
        card: "0 2px 8px -2px rgba(36, 36, 36, 0.06), 0 1px 3px -1px rgba(36, 36, 36, 0.04)",
        "card-hover":
          "0 10px 24px -6px rgba(36, 36, 36, 0.1), 0 2px 6px -2px rgba(36, 36, 36, 0.05)",
      },
    },
  },
};
