import type { Config } from "tailwindcss";
import { anytimeTailwindPreset } from "@anytime/design-system/tailwind-preset";

const config: Config = {
  presets: [anytimeTailwindPreset],
  content: [
    "./src/**/*.{ts,tsx}",
    "../../packages/design-system/src/**/*.{ts,tsx}",
  ],
  plugins: [],
};

export default config;
