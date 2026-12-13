/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Build a self-contained production server (node .next/standalone/server.js).
  output: "standalone",
};

module.exports = nextConfig;
