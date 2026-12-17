import type { NextConfig } from "next";

const config: NextConfig = {
  poweredByHeader: false,
  reactStrictMode: true,
  output: "standalone",          // 12.1: small self-contained server for the Docker image
};

export default config;
