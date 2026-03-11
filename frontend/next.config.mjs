import { PHASE_DEVELOPMENT_SERVER } from "next/constants.js";

/**
 * Keep separate build artifacts for dev/prod to avoid mixed webpack chunks
 * (e.g. MODULE_NOT_FOUND for ./<id>.js when switching between `next dev` and `next build`).
 *
 * @param {string} phase
 * @returns {import('next').NextConfig}
 */
export default function nextConfig(phase) {
  return {
    distDir: phase === PHASE_DEVELOPMENT_SERVER ? ".next-dev" : ".next-build",
  };
}
