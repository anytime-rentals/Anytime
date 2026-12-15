import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  transpilePackages: [
    "@anytime/design-system",
    "@anytime/shared-types",
    "@anytime/api-client",
  ],
};

export default nextConfig;
