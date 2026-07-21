/** @type {import('next').NextConfig} */
/* eslint-disable @typescript-eslint/no-require-imports */
const path = require("path");
const { loadEnvConfig } = require("@next/env");

// 로컬 개발에서는 저장소 루트의 공통 .env를 사용한다. Vercel에서는
// 프로젝트 환경변수가 동일한 이름으로 주입되어 우선 적용된다.
loadEnvConfig(
  path.resolve(__dirname, ".."),
  process.env.NODE_ENV !== "production",
  console,
  true,
);

const isPlaceholder = (value) => !value || /YOUR_PROJECT|REPLACE_ME|example\.com|replace-with/.test(value);
if (isPlaceholder(process.env.NEXT_PUBLIC_SUPABASE_URL) && process.env.SUPABASE_URL) {
  process.env.NEXT_PUBLIC_SUPABASE_URL = process.env.SUPABASE_URL;
}

if (process.env.VERCEL_ENV === "production") {
  for (const name of [
    "NEXT_PUBLIC_API_URL",
    "NEXT_PUBLIC_SUPABASE_URL",
    "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY",
  ]) {
    if (isPlaceholder(process.env[name])) throw new Error(`Missing production environment variable: ${name}`);
  }
}

const nextConfig = {
  reactStrictMode: true,
  // Next.js는 프로젝트 루트 밖에서 로드한 환경변수를 클라이언트 번들에
  // 자동 인라인하지 않을 수 있으므로 공개 값은 명시적으로 전달한다.
  env: {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL,
    NEXT_PUBLIC_SUPABASE_URL: process.env.NEXT_PUBLIC_SUPABASE_URL,
    NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY: process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY,
  },
  turbopack: {
    root: __dirname,
  },
};

module.exports = nextConfig;
