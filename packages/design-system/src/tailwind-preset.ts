import type { Config } from "tailwindcss";
import { anytimeTokens } from "./tokens";

export const anytimeTailwindPreset: Partial<Config> = {
  theme: {
    extend: {
      colors: {
        brand: {
          primary: anytimeTokens.colors.primary,
          secondary: anytimeTokens.colors.secondary,
          accent: anytimeTokens.colors.accent,
          background: anytimeTokens.colors.background,
          surface: anytimeTokens.colors.surface,
          text: anytimeTokens.colors.text,
          muted: anytimeTokens.colors.textMuted,
          border: anytimeTokens.colors.border,
          success: anytimeTokens.colors.success,
          warning: anytimeTokens.colors.warning,
          danger: anytimeTokens.colors.danger,
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "Inter", "system-ui", "sans-serif"],
      },
    },
  },
};

export default anytimeTailwindPreset;
