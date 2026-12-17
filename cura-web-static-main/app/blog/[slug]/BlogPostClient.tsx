'use client';

import { useState, useEffect } from "react";
import Link from "next/link";
import { Clock, User, ArrowLeft, Calendar } from "lucide-react";
import BlogHeader from "@/components/BlogHeader";
import { parseMarkdownToHtml } from "@/components/markdown";
import fallbackBlogs from "@/data/blogs.json";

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

export default function BlogPostClient({ slug }: { slug: string }) {
    const [blog, setBlog] = useState<Blog | null>(null);
    const [isLoading, setIsLoading] = useState(true);
    const [isOnline, setIsOnline] = useState(false);

    useEffect(() => {
        // Read the real slug from the browser URL.
        // This is required because Vercel rewrites unknown slugs (e.g. /blog/new-post)
        // to the pre-built test-blog template HTML. The prop has the baked-in slug
        // ("test-blog") but window.location.pathname has the actual slug ("new-post").
        const urlSlug = typeof window !== "undefined"
            ? (window.location.pathname.match(/\/blog\/([^/]+)/)?.[1] || slug)
            : slug;

        async function fetchPost() {
            try {
                // Fetch via the Vercel proxy (vercel.json rewrites /api/proxy/* → backend)
                const response = await fetch(`/api/proxy/blog/post/${urlSlug}`);
                if (response.ok) {
                    const data = await response.json();
                    if (data && data.slug) {
                        setBlog(data);
                        setIsOnline(true);
                        setIsLoading(false);
                    } else {
                        console.warn(`[Blog Post] Proxy returned no valid post for "${urlSlug}", falling back to static data.`);
                        setIsOnline(false);
                        const localPost = (fallbackBlogs as Blog[]).find((b) => b.slug === urlSlug);
                        setBlog(localPost ?? null);
                        setIsLoading(false);
                    }
                    return;
                }
                throw new Error(`API returned status ${response.status}`);
            } catch (error) {
                console.warn(`[Blog Post] Proxy unavailable for "${urlSlug}", falling back to static blogs.json:`, error);
                setIsOnline(false);
                const localPost = (fallbackBlogs as Blog[]).find((b) => b.slug === urlSlug);
                setBlog(localPost ?? null);
                setIsLoading(false);
            }
        }

        fetchPost();
    }, [slug]);

    if (isLoading) {
        /* Premium Pulsing Loading State for Post Detail */
        return (
            <div className="min-h-screen bg-[#FAFAFA] text-slate-800 font-sans pb-24 md:pb-0 flex flex-col">
                <BlogHeader />
                <main className="relative pt-12 pb-24 overflow-hidden flex-grow animate-pulse">
                    <div className="w-[90vw] max-w-[800px] mx-auto">
                        <div className="h-10 w-10 rounded-full bg-slate-200 mb-8" />
                        <div className="space-y-6 mb-10">
                            <div className="h-6 w-24 bg-slate-200 rounded-full" />
                            <div className="h-12 w-full bg-slate-200 rounded-xl" />
                            <div className="h-12 w-2/3 bg-slate-200 rounded-xl" />
                            <div className="flex gap-4 pt-6 border-t border-slate-200/60">
                                <div className="w-10 h-10 rounded-full bg-slate-200" />
                                <div className="space-y-2">
                                    <div className="h-4 w-28 bg-slate-200 rounded-full" />
                                    <div className="h-3 w-20 bg-slate-200 rounded-full" />
                                </div>
                            </div>
                        </div>
                        <div className="bg-white rounded-[2.5rem] border border-slate-100 p-8 sm:p-12 lg:p-14 min-h-[400px] space-y-6">
                            <div className="h-4 w-full bg-slate-200 rounded-full" />
                            <div className="h-4 w-full bg-slate-200 rounded-full" />
                            <div className="h-4 w-5/6 bg-slate-200 rounded-full" />
                            <div className="h-4 w-4/5 bg-slate-200 rounded-full" />
                            <div className="h-32 w-full bg-slate-100 rounded-3xl my-6" />
                            <div className="h-4 w-full bg-slate-200 rounded-full" />
                            <div className="h-4 w-full bg-slate-200 rounded-full" />
                        </div>
                    </div>
                </main>
            </div>
        );
    }

    if (!blog) {
        /* Premium 404/Not Found State */
        return (
            <div className="min-h-screen bg-[#FAFAFA] text-slate-800 font-sans pb-24 md:pb-0 flex flex-col">
                <BlogHeader />
                <main className="relative pt-24 pb-24 overflow-hidden flex-grow flex items-center justify-center">
                    <div className="text-center space-y-6 max-w-md px-6">
                        <div className="w-20 h-20 bg-teal-50 border border-teal-100/50 rounded-full flex items-center justify-center text-[#0AE5D1] mx-auto text-4xl font-black">
                            404
                        </div>
                        <h2 className="text-3xl font-black text-slate-900 tracking-tight">Article Not Found</h2>
                        <p className="text-slate-500 font-medium leading-relaxed">
                            The article you are looking for might have been deleted, had its name changed, or is temporarily unavailable.
                        </p>
                        <div className="pt-4">
                            <Link 
                                href="/blog"
                                className="inline-flex items-center gap-2 px-6 py-3 rounded-full bg-slate-900 text-white font-bold text-sm hover:bg-[#0AE5D1] transition-all hover:shadow-lg active:scale-95 group"
                            >
                                <ArrowLeft className="w-4 h-4 transition-transform group-hover:-translate-x-0.5" />
                                Back to Blog Index
                            </Link>
                        </div>
                    </div>
                </main>
            </div>
        );
    }

    const isHtml = /<[a-z][\s\S]*>/i.test(blog.content);
    const parsedContent = isHtml ? blog.content : parseMarkdownToHtml(blog.content);

    return (
        <div className="min-h-screen bg-[#FAFAFA] text-slate-800 font-sans selection:bg-teal-600 selection:text-white pb-24 md:pb-0 flex flex-col">
            <BlogHeader />

            <main className="relative pt-12 pb-24 overflow-hidden flex-grow">
                {/* Back Button in the corner */}
                <Link 
                    href="/blog"
                    className="absolute left-4 top-6 lg:left-12 lg:top-8 inline-flex items-center justify-center w-10 h-10 rounded-full bg-white shadow-[0_4px_12px_rgba(0,0,0,0.03)] border border-slate-200/80 text-slate-500 hover:text-teal-600 hover:border-teal-100 hover:shadow-md transition-all active:scale-95 group z-20"
                    title="Back to Blogs"
                >
                    <ArrowLeft className="w-5 h-5 transition-transform group-hover:-translate-x-0.5" />
                </Link>

                {/* Decorative Gradients */}
                <div className="absolute top-0 left-1/2 -translate-x-1/2 w-full h-full max-w-[1600px] pointer-events-none z-0">
                    <div className="absolute top-20 -right-20 w-96 h-96 bg-[#E6FCFA] rounded-full blur-3xl opacity-50" />
                    <div className="absolute top-80 -left-20 w-72 h-72 bg-[#0AE5D1] rounded-full blur-[100px] opacity-10" />
                </div>

                <div className="w-[90vw] max-w-[800px] mx-auto relative z-10">
                    {/* Meta info */}
                    <div className="space-y-6 mb-10">
                        <span className="inline-flex px-3.5 py-1 rounded-full bg-teal-50 border border-teal-100 text-[#0AE5D1] text-[11px] font-black uppercase tracking-widest w-fit">
                            {blog.category}
                        </span>

                        <h1 className="text-3xl sm:text-4xl md:text-5xl font-black text-slate-900 tracking-tight leading-tight">
                            {blog.title}
                        </h1>

                        <div className="flex flex-wrap items-center gap-6 pt-6 border-t border-slate-200/60">
                            {/* Author */}
                            <div className="flex items-center gap-3">
                                <div className="w-10 h-10 rounded-full bg-slate-100 flex items-center justify-center text-slate-500">
                                    <User className="w-5 h-5" />
                                </div>
                                <div>
                                    <div className="font-bold text-sm text-slate-800">{blog.author}</div>
                                    <div className="text-xs text-slate-400 font-semibold">{blog.authorRole}</div>
                                </div>
                            </div>

                            {/* Separator */}
                            <div className="hidden sm:block w-[1px] h-8 bg-slate-200" />

                            {/* Date & Read time */}
                            <div className="flex items-center gap-6 text-xs font-bold text-slate-400">
                                <span className="flex items-center gap-1.5">
                                    <Calendar className="w-4 h-4" />
                                    {blog.date}
                                </span>
                                <span className="flex items-center gap-1.5">
                                    <Clock className="w-4 h-4" />
                                    {blog.readTime}
                                </span>
                            </div>
                        </div>
                    </div>

                    {/* Body Content */}
                    <article 
                        className="mb-16 text-slate-700 font-medium leading-relaxed text-[15px] sm:text-base space-y-6 blog-content"
                        dangerouslySetInnerHTML={{ __html: parsedContent }}
                    />
                    
                    {/* Mermaid scripts dynamically initialized */}
                    <script 
                        type="module" 
                        dangerouslySetInnerHTML={{ __html: `
                            import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';
                            mermaid.initialize({ startOnLoad: true, theme: 'neutral' });
                        `}} 
                    />

                    {/* Bottom Newsletter Callout / Link Box */}
                    <div className="bg-slate-900 rounded-[2.5rem] p-10 sm:p-12 text-white text-center relative overflow-hidden shadow-xl">
                        <div className="absolute -top-12 -left-12 w-48 h-48 bg-[#0AE5D1]/10 rounded-full blur-2xl pointer-events-none" />
                        
                        <h3 className="font-extrabold text-2xl mb-4 relative z-10">Secure Your Medical Future Today</h3>
                        <p className="text-slate-400 text-sm max-w-md mx-auto mb-8 leading-relaxed font-semibold relative z-10">
                            Keep your encrypted medical records in your pocket, instantly accessible in case of emergency.
                        </p>

                        <div className="flex flex-wrap gap-4 justify-center relative z-10">
                            <Link 
                                href="/" 
                                className="px-6 py-3 rounded-full bg-[#0AE5D1] text-slate-900 font-bold text-xs sm:text-sm transition-all hover:bg-[#09c7b5] active:scale-95 shadow-md"
                            >
                                Sign Up to MedBro
                            </Link>
                            <Link 
                                href="/blog" 
                                className="px-6 py-3 rounded-full bg-white/10 border border-white/10 hover:bg-white/20 text-white font-bold text-xs sm:text-sm transition-all active:scale-95"
                            >
                                Read More Blogs
                            </Link>
                        </div>
                    </div>
                </div>
            </main>
        </div>
    );
}
