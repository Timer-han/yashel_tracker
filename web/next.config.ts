import path from "node:path";
import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const API_INTERNAL_URL = process.env.API_INTERNAL_URL || "http://localhost:8000";

const nextConfig: NextConfig = {
  // Minimal, self-contained production output for the Docker image (see web/Dockerfile).
  output: "standalone",
  // Pin the workspace root to this directory -- otherwise Next.js may infer it from
  // an unrelated lockfile elsewhere on disk (e.g. in a parent directory).
  turbopack: {
    root: path.join(__dirname),
  },
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${API_INTERNAL_URL}/api/:path*`,
      },
    ];
  },
};

const withNextIntl = createNextIntlPlugin("./src/i18n/request.ts");

export default withNextIntl(nextConfig);
