import createMiddleware from "next-intl/middleware";
import { routing } from "./i18n/routing";

// Named `proxy.ts` per Next.js 16 convention (renamed from `middleware.ts`).
// next-intl's `createMiddleware` returns a standard Next.js proxy/middleware
// handler, so re-exporting it here as the default export works unchanged.
export default createMiddleware(routing);

export const config = {
  matcher: ["/((?!api|_next|_vercel|.*\\..*).*)"],
};
