'use client';

import { useState, useEffect } from "react";
import Link from "next/link";
import { Clock, User, ArrowRight, Star } from "lucide-react";
import BlogHeader from "@/components/BlogHeader";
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
}

export default function BlogClient() {
    const [blogs, setBlogs] = useState<Blog[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [isOnline, setIsOnline] = useState(false);

    useEffect(() => {
        async function fetchBlogs() {
            try {
                // Try fetching through the API proxy first
                const response = await fetch("/api/proxy/blog/posts");
                if (response.ok) {
                    const data = await response.json();
                    if (Array.isArray(data)) {
                        if (data.length > 0) {
                            setBlogs(data);
                            setIsOnline(true);
                            setIsLoading(false);
                            console.log(`[Blog Client] Successfully loaded ${data.length} posts from API proxy`);
                        } else {
                            console.warn("[Blog Client] API proxy returned empty array, falling back to static blogs.");
                            setIsOnline(false);
                            setBlogs(fallbackBlogs as Blog[]);
                            setIsLoading(false);
                        }
                        return;
                    }
                }
                throw new Error(`Proxy status ${response.status}`);
            } catch (error) {
                console.warn("[Blog Client] Proxy unavailable, trying direct API:", error);
                try {
                    const response = await fetch("https://panda2.medbro.life/blog/posts");
                    if (response.ok) {
                        const data = await response.json();
                        if (Array.isArray(data)) {
                            if (data.length > 0) {
                                setBlogs(data);
                                setIsOnline(true);
                                setIsLoading(false);
                                console.log(`[Blog Client] Successfully loaded ${data.length} posts from direct API`);
                            } else {
                                console.warn("[Blog Client] Direct API returned empty array, falling back to static blogs.");
                                setIsOnline(false);
                                setBlogs(fallbackBlogs as Blog[]);
                                setIsLoading(false);
                            }
                            return;
                        }
                    }
                    throw new Error(`Direct API status ${response.status}`);
                } catch (directError) {
                    console.warn("[Blog Client] Direct API failed, falling back to static blogs.json:", directError);
                    setIsOnline(false);
                    setBlogs(fallbackBlogs as Blog[]);
                    setIsLoading(false);
                }
            }
        }
        fetchBlogs();
    }, []);

    const featuredBlog = blogs[0];
    const otherBlogs = blogs.slice(1);

    return (
        <div className="min-h-screen bg-[#FAFAFA] text-slate-800 font-sans selection:bg-teal-600 selection:text-white pb-24 md:pb-0 flex flex-col">
            <BlogHeader />

            <main className="relative pt-12 pb-24 overflow-hidden flex-grow">
                {/* Decorative Gradients */}
                <div className="absolute top-0 left-1/2 -translate-x-1/2 w-full h-full max-w-[1600px] pointer-events-none z-0">
                    <div className="absolute top-20 -right-20 w-96 h-96 bg-[#E6FCFA] rounded-full blur-3xl opacity-50" />
                    <div className="absolute top-80 -left-20 w-72 h-72 bg-[#0AE5D1] rounded-full blur-[100px] opacity-10" />
                </div>

                <div className="w-[90vw] max-w-[1200px] mx-auto relative z-10">
                    {/* Header */}
                    <div className="text-center mb-16">
                        <h1 className="text-4xl md:text-5xl font-black text-slate-900 tracking-tight leading-tight mb-6">
                            Insights, Security & <br />
                            Digital <span className="text-[#0AE5D1]">Health</span>
                        </h1>
                        <p className="max-w-xl mx-auto text-slate-500 font-medium leading-relaxed">
                            Stay up-to-date with emerging protocols in emergency medicine, encryption, privacy legislation, and medical data sovereignty.
                        </p>
                    </div>

                    {isLoading ? (
                        /* Premium Shimmer Loading State */
                        <div className="space-y-16 animate-pulse">
                            {/* Featured Post Skeleton */}
                            <div className="bg-white rounded-[2.5rem] border border-slate-100 overflow-hidden flex flex-col lg:flex-row min-h-[480px]">
                                <div className="lg:w-[50%] bg-slate-900 p-8 sm:p-12 lg:p-16 flex flex-col justify-between min-h-[300px] lg:min-h-[480px]">
                                    <div className="h-6 w-32 bg-slate-800 rounded-full" />
                                    <div className="space-y-4 my-8 lg:my-0">
                                        <div className="h-4 w-24 bg-slate-800 rounded-full" />
                                        <div className="h-8 w-full bg-slate-800 rounded-lg" />
                                        <div className="h-8 w-2/3 bg-slate-800 rounded-lg" />
                                    </div>
                                    <div className="flex items-center gap-3">
                                        <div className="w-10 h-10 rounded-full bg-slate-800" />
                                        <div className="space-y-2">
                                            <div className="h-4 w-28 bg-slate-800 rounded-full" />
                                            <div className="h-3 w-20 bg-slate-800 rounded-full" />
                                        </div>
                                    </div>
                                </div>
                                <div className="lg:w-[50%] p-8 sm:p-12 lg:p-16 flex flex-col justify-between bg-white">
                                    <div className="space-y-6">
                                        <div className="flex gap-4">
                                            <div className="h-4 w-20 bg-slate-200 rounded-full" />
                                            <div className="h-4 w-16 bg-slate-200 rounded-full" />
                                        </div>
                                        <div className="space-y-3">
                                            <div className="h-4 w-full bg-slate-200 rounded-full" />
                                            <div className="h-4 w-full bg-slate-200 rounded-full" />
                                            <div className="h-4 w-3/4 bg-slate-200 rounded-full" />
                                        </div>
                                    </div>
                                    <div className="h-10 w-36 bg-slate-200 rounded-full mt-6" />
                                </div>
                            </div>

                            {/* Secondary Grid Header Skeleton */}
                            <div className="border-b border-slate-200/60 pb-4 flex justify-between">
                                <div className="h-6 w-44 bg-slate-200 rounded-full" />
                                <div className="h-4 w-24 bg-slate-200 rounded-full" />
                            </div>

                            {/* Other Blogs Grid Skeleton */}
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                                {[1, 2].map((i) => (
                                    <div key={i} className="bg-white rounded-[2.2rem] border border-slate-100 p-8 sm:p-10 space-y-6 min-h-[300px]">
                                        <div className="flex justify-between items-center">
                                            <div className="h-6 w-20 bg-slate-200 rounded-full" />
                                            <div className="h-4 w-24 bg-slate-200 rounded-full" />
                                        </div>
                                        <div className="space-y-3">
                                            <div className="h-6 w-5/6 bg-slate-200 rounded-lg" />
                                            <div className="h-4 w-full bg-slate-200 rounded-full" />
                                            <div className="h-4 w-full bg-slate-200 rounded-full" />
                                        </div>
                                        <div className="pt-4 border-t border-slate-50 flex items-center justify-between">
                                            <div className="flex items-center gap-3">
                                                <div className="w-8 h-8 rounded-full bg-slate-200" />
                                                <div className="space-y-2">
                                                    <div className="h-3.5 w-20 bg-slate-200 rounded-full" />
                                                    <div className="h-2.5 w-16 bg-slate-200 rounded-full" />
                                                </div>
                                            </div>
                                            <div className="w-10 h-10 rounded-full bg-slate-200" />
                                        </div>
                                    </div>
                                ))}
                            </div>
                        </div>
                    ) : (
                        <>
                            {/* Featured Post */}
                            {featuredBlog && (
                                <div className="mb-16">
                                    <div className="bg-white rounded-[2.5rem] shadow-[0_20px_50px_rgba(10,229,209,0.08)] border border-slate-100/80 overflow-hidden flex flex-col lg:flex-row group transition-all duration-500 hover:shadow-[0_25px_60px_rgba(10,229,209,0.14)] hover:-translate-y-1">
                                        {/* Left visual card */}
                                        <div className="lg:w-[50%] bg-gradient-to-br from-slate-950 to-slate-900 p-8 sm:p-12 lg:p-16 text-white flex flex-col justify-between relative overflow-hidden min-h-[300px] lg:min-h-[480px]">
                                            {/* Abstract Design Elements */}
                                            <div className="absolute -top-12 -left-12 w-64 h-64 bg-[#0AE5D1]/10 rounded-full blur-3xl pointer-events-none" />
                                            <div className="absolute -bottom-12 -right-12 w-64 h-64 bg-teal-500/10 rounded-full blur-3xl pointer-events-none" />
                                            
                                            {/* Star Rating Badge */}
                                            <div className="relative z-10 flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/10 backdrop-blur-md border border-white/10 text-[#0AE5D1] text-[10px] font-black uppercase tracking-widest w-fit">
                                                <Star className="w-3 h-3 fill-current" />
                                                Featured Article
                                            </div>

                                            {/* Category and Title for Screen Preview */}
                                            <div className="relative z-10 mt-12 lg:mt-0">
                                                <span className="text-[#0AE5D1] font-extrabold uppercase tracking-widest text-[11px] mb-3 block">
                                                    {featuredBlog.category}
                                                </span>
                                                <h2 className="text-2xl sm:text-3xl lg:text-4xl font-extrabold tracking-tight leading-tight text-white group-hover:text-[#0AE5D1] transition-colors">
                                                    {featuredBlog.title}
                                                </h2>
                                            </div>

                                            {/* Author tag */}
                                            <div className="relative z-10 flex items-center gap-3 pt-6 border-t border-white/10 mt-6 lg:mt-0">
                                                <div className="w-10 h-10 rounded-full bg-teal-500/20 border border-[#0AE5D1]/30 flex items-center justify-center text-[#0AE5D1]">
                                                    <User className="w-5 h-5" />
                                                </div>
                                                <div>
                                                    <div className="font-bold text-sm text-white">{featuredBlog.author}</div>
                                                    <div className="text-xs text-slate-400 font-semibold">{featuredBlog.authorRole}</div>
                                                </div>
                                            </div>
                                        </div>

                                        {/* Right Content Card */}
                                        <div className="lg:w-[50%] p-8 sm:p-12 lg:p-16 flex flex-col justify-between bg-white">
                                            <div className="space-y-6">
                                                <div className="flex items-center gap-4 text-xs font-bold text-slate-400">
                                                    <span>{featuredBlog.date}</span>
                                                    <span className="w-1.5 h-1.5 rounded-full bg-slate-200" />
                                                    <span className="flex items-center gap-1">
                                                        <Clock className="w-3.5 h-3.5" />
                                                        {featuredBlog.readTime}
                                                    </span>
                                                </div>

                                                <p className="text-slate-500 font-medium leading-relaxed text-base">
                                                    {featuredBlog.excerpt}
                                                </p>
                                            </div>

                                            <div className="pt-8 lg:pt-0">
                                                <Link 
                                                    href={`/blog/${featuredBlog.slug}`}
                                                    className="inline-flex items-center gap-2 px-6 py-3 rounded-full bg-slate-900 text-white font-bold text-sm hover:bg-[#0AE5D1] transition-all hover:shadow-lg active:scale-95 group/btn"
                                                >
                                                    Read Article
                                                    <ArrowRight className="w-4 h-4 transition-transform group-hover/btn:translate-x-1" />
                                                </Link>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            )}

                            {/* Secondary Grid Header */}
                            <div className="border-b border-slate-200/60 pb-4 mb-10 flex items-center justify-between">
                                <h3 className="font-extrabold text-xl text-slate-900 tracking-tight">Recent Publications</h3>
                                <span className="text-slate-400 text-xs font-semibold uppercase tracking-widest">{otherBlogs.length} Articles</span>
                            </div>

                            {/* Other Blogs Grid */}
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                                {otherBlogs.map((blog) => (
                                    <div 
                                        key={blog.slug}
                                        className="bg-white rounded-[2.2rem] shadow-[0_15px_40px_rgba(0,0,0,0.02)] border border-slate-100 overflow-hidden flex flex-col justify-between group transition-all duration-500 hover:shadow-[0_20px_50px_rgba(10,229,209,0.08)] hover:-translate-y-1"
                                    >
                                        <div className="p-8 sm:p-10 space-y-6">
                                            <div className="flex items-center justify-between">
                                                <span className="px-3 py-1 rounded-full bg-teal-50 border border-teal-100/50 text-[#0AE5D1] text-[10px] font-black uppercase tracking-widest">
                                                    {blog.category}
                                                </span>
                                                <div className="flex items-center gap-4 text-xs font-bold text-slate-400">
                                                    <span>{blog.date}</span>
                                                    <span className="w-1.5 h-1.5 rounded-full bg-slate-200" />
                                                    <span className="flex items-center gap-1">
                                                        <Clock className="w-3.5 h-3.5" />
                                                        {blog.readTime}
                                                    </span>
                                                </div>
                                            </div>

                                            <h4 className="text-xl font-extrabold text-slate-900 group-hover:text-teal-600 transition-colors leading-snug">
                                                <Link href={`/blog/${blog.slug}`}>
                                                    {blog.title}
                                                </Link>
                                            </h4>

                                            <p className="text-slate-500 text-sm font-medium leading-relaxed">
                                                {blog.excerpt}
                                            </p>
                                        </div>

                                        <div className="px-8 sm:px-10 pb-8 sm:pb-10 pt-4 border-t border-slate-50 flex items-center justify-between">
                                            <div className="flex items-center gap-2.5">
                                                <div className="w-8 h-8 rounded-full bg-slate-100 flex items-center justify-center text-slate-500">
                                                    <User className="w-4 h-4" />
                                                </div>
                                                <div>
                                                    <div className="font-bold text-xs text-slate-800">{blog.author}</div>
                                                    <div className="text-[10px] text-slate-400 font-semibold">{blog.authorRole}</div>
                                                </div>
                                            </div>

                                            <Link 
                                                href={`/blog/${blog.slug}`}
                                                className="w-10 h-10 rounded-full border border-slate-100 flex items-center justify-center text-slate-600 hover:bg-[#0AE5D1] hover:text-white hover:border-transparent transition-all active:scale-95 group/circle"
                                            >
                                                <ArrowRight className="w-4 h-4 transition-transform group-hover/circle:translate-x-0.5" />
                                            </Link>
                                        </div>
                                    </div>
                                ))}
                            </div>

                            {/* Status Indicator */}
                            <div className="flex justify-center mt-20">
                                {isOnline ? (
                                    <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-50 border border-emerald-100/80 text-emerald-600 text-[10px] font-black uppercase tracking-wider shadow-sm">
                                        <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" />
                                        Live Sync: Online
                                    </span>
                                ) : (
                                    <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-amber-50 border border-amber-100/80 text-amber-600 text-[10px] font-black uppercase tracking-wider shadow-sm">
                                        <span className="w-2.5 h-2.5 rounded-full bg-amber-500 animate-pulse" />
                                        Fallback Mode: Offline
                                    </span>
                                )}
                            </div>
                        </>
                    )}
                </div>
            </main>
        </div>
    );
}
