import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  transpilePackages: ["@fin/ui", "@fin/contracts"],
};

export default nextConfig;
