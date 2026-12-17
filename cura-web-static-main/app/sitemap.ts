import { MetadataRoute } from "next";
import fs from "fs";
import path from "path";

// In static export, this is executed once at build time to generate static sitemap.xml

export const dynamic = "force-static";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const baseUrl = "https://medbro.life";

  const routes = [
    "",
    "/tos",
    "/founders",
    "/contact",
    "/support",
    "/faq",
    "/privacy",
    "/delete-account",
    "/blog",
  ];

  // Dynamic blogs from API and static fallback (merged, deduplicated)
  const apiBaseUrl = process.env.API_BASE_URL || "https://panda2.medbro.life";
  let apiBlogs: any[] = [];
  let staticBlogs: any[] = [];

  try {
    const response = await fetch(`${apiBaseUrl}/blog/posts`);
    if (response.ok) {
      apiBlogs = await response.json();
      console.log(`[Sitemap] Loaded ${apiBlogs.length} blog entries from API`);
    } else {
      throw new Error(`Sitemap API returned status ${response.status}`);
    }
  } catch (error) {
    console.warn(`[Sitemap] API unavailable:`, error);
  }

  try {
    const filePath = path.join(process.cwd(), "data", "blogs.json");
    const jsonData = fs.readFileSync(filePath, "utf-8");
    staticBlogs = JSON.parse(jsonData);
    console.log(`[Sitemap] Loaded ${staticBlogs.length} blog entries from static JSON`);
  } catch {}

  // Merge and deduplicate by slug
  const slugSet = new Set<string>();
  for (const blog of [...apiBlogs, ...staticBlogs]) {
    if (!slugSet.has(blog.slug)) {
      slugSet.add(blog.slug);
      routes.push(`/blog/${blog.slug}`);
    }
  }

  return routes.map((route) => ({
    url: `${baseUrl}${route}`,
    lastModified: new Date(),
    changeFrequency: "weekly" as const,
    priority: route === "" ? 1 : 0.8,
  }));
}
