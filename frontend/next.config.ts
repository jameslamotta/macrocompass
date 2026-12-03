import type { NextConfig } from "next";

const isStaticMode = process.env.NEXT_PUBLIC_STATIC_MODE === "true";
const basePath = (process.env.NEXT_PUBLIC_BASE_PATH || "").replace(/\/$/, "");

const nextConfig: NextConfig = isStaticMode
  ? {
      output: "export",
      trailingSlash: true,
      basePath: basePath || undefined,
      assetPrefix: basePath ? `${basePath}/` : undefined,
      images: {
        unoptimized: true,
      },
      turbopack: {
        rules: {
          "*.css": {
            loaders: ["@tailwindcss/turbopack"],
            as: "*.css",
          },
        },
      },
    }
  : {
      cacheComponents: true,
      partialPrefetching: true,
      turbopack: {
        rules: {
          "*.css": {
            loaders: ["@tailwindcss/turbopack"],
            as: "*.css",
          },
        },
      },
    };

export default nextConfig;
