import fs from "fs";
import path from "path";
import { Metadata } from "next";
import BlogPostClient from "./BlogPostClient";

interface Blog {
    slug: string;
    title: string;
    excerpt: string;
    category: string;
    author: string;
    authorRole: string;
    date: string;
    readTime: string;
    coverImage: string;
    content: string;
}

// Enable generateStaticParams for static export builds
export async function generateStaticParams() {
    const apiBaseUrl = process.env.API_BASE_URL || "https://panda2.medbro.life";
    let apiBlogs: Blog[] = [];
    let staticBlogs: Blog[] = [];

    // 1. Try fetching from the live API
    try {
        const response = await fetch(`${apiBaseUrl}/blog/posts`);
        if (response.ok) {
            apiBlogs = await response.json();
            console.log(`[Blog Static Params] Fetched ${apiBlogs.length} slugs from API`);
        } else {
            throw new Error(`API status ${response.status}`);
        }
    } catch (error) {
        console.warn("[Blog Static Params] API unavailable:", error);
    }

    // 2. Always load local static blogs as well
    try {
        const filePath = path.join(process.cwd(), "data", "blogs.json");
        const jsonData = fs.readFileSync(filePath, "utf-8");
        staticBlogs = JSON.parse(jsonData);
        console.log(`[Blog Static Params] Loaded ${staticBlogs.length} slugs from static JSON`);
    } catch (readError) {
        console.error("[Blog Static Params] Failed to read static fallback:", readError);
    }

    // 3. Merge and deduplicate by slug (API takes priority)
    const slugSet = new Set<string>();
    const merged: { slug: string }[] = [];

    for (const blog of [...apiBlogs, ...staticBlogs]) {
        if (!slugSet.has(blog.slug)) {
            slugSet.add(blog.slug);
            merged.push({ slug: blog.slug });
        }
    }

    console.log(`[Blog Static Params] Total unique slugs to pre-render: ${merged.length}`);
    merged.push({ slug: "test-blog" });
    return merged;
}

// Generate static metadata during build time for SEO
export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
    const { slug } = await params;
    const apiBaseUrl = process.env.API_BASE_URL || "https://panda2.medbro.life";
    let blog: Blog | null = null;

    try {
        const response = await fetch(`${apiBaseUrl}/blog/post/${slug}`);
        if (response.ok) {
            blog = await response.json();
        } else {
            throw new Error(`API status ${response.status}`);
        }
    } catch (error) {
        try {
            const filePath = path.join(process.cwd(), "data", "blogs.json");
            const jsonData = fs.readFileSync(filePath, "utf-8");
            const blogs: Blog[] = JSON.parse(jsonData);
            blog = blogs.find((b) => b.slug === slug) || null;
        } catch {}
    }

    if (!blog) {
        return {
            title: "Article Not Found | MedBro Pulse",
        };
    }

    return {
        title: `${blog.title} | MedBro Pulse`,
        description: blog.excerpt,
        openGraph: {
            title: `${blog.title} | MedBro Pulse`,
            description: blog.excerpt,
            url: `https://medbro.life/blog/${blog.slug}`,
            siteName: "MedBro",
            locale: "en_US",
            type: "article",
            publishedTime: blog.date,
            authors: [blog.author],
        },
    };
}

export default async function BlogPostPage({ params }: { params: Promise<{ slug: string }> }) {
    const { slug } = await params;
    return <BlogPostClient slug={slug} />;
}
