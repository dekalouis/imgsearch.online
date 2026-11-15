import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      {
        userAgent: "*",
        allow: ["/", "/blog/", "/pricing"],
        disallow: ["/dashboard", "/search/", "/settings", "/admin/", "/api/"],
      },
    ],
    sitemap: "https://imgsearch.online/sitemap.xml",
  };
}
