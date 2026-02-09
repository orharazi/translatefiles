/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  swcMinify: true,
  images: {
    domains: [],
  },
  // Disable source maps in production for better security
  productionBrowserSourceMaps: false,
};

module.exports = nextConfig;
