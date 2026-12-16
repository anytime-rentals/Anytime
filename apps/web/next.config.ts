import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  outputFileTracingRoot: path.join(__dirname, "../.."),
  transpilePackages: [
    "@anytime/design-system",
    "@anytime/shared-types",
    "@anytime/api-client",
  ],
};

export default nextConfig;
