import type { NextConfig } from "next";

// Static export: FastAPI serves the built files, so the whole product runs on one port.
const nextConfig: NextConfig = { output: "export", trailingSlash: true, images: { unoptimized: true } };

export default nextConfig;
