'use client';

import Link from 'next/link';
import Image from 'next/image';
import { usePathname } from 'next/navigation';

export default function BlogHeader() {
    const pathname = usePathname();

    const navLinks = [
        { name: 'Home', href: '/' },
        { name: 'Blogs', href: '/blog' },
        { name: 'Founders', href: '/founders' },
        { name: 'Contact', href: '/contact' }
    ];

    return (
        <header className="sticky top-0 z-50 bg-white/70 backdrop-blur-2xl border-b border-slate-200/60 shadow-[0_1px_12px_rgba(0,0,0,0.04)]">
            <div className="w-[90vw] max-w-[1600px] mx-auto py-4 px-2 md:px-6 flex items-center justify-between">
                {/* Logo + wordmark + Pulse badge — LEFT */}
                <Link href="/" className="flex items-center gap-3">
                    <Image 
                        src="/icon-only.png" 
                        alt="MedBro Logo" 
                        width={38} 
                        height={38} 
                        className="object-contain rounded-[9px]" 
                        priority
                    />
                    <div className="flex items-center gap-2">
                        <span className="text-xl font-extrabold text-slate-900 tracking-tight">MedBro</span>
                        <span className="h-4 w-[1px] bg-slate-300" />
                        <span className="text-xs font-black uppercase tracking-widest text-[#0AE5D1]">Pulse</span>
                    </div>
                </Link>
                
                {/* Navigation links — CENTER */}
                <nav className="hidden md:flex items-center gap-6 lg:gap-8 text-[11px] font-normal uppercase tracking-[0.18em] text-slate-400">
                    {navLinks.map((link) => {
                        const isActive = link.href === '/' 
                            ? pathname === '/' 
                            : pathname.startsWith(link.href);
                        return (
                            <Link 
                                key={link.href}
                                href={link.href} 
                                className={`hover:text-slate-800 transition-all relative py-1.5 ${isActive ? 'text-[#0AE5D1] hover:text-[#0AE5D1] font-extrabold tracking-[0.2em]' : ''}`}
                            >
                                {link.name}
                                {isActive && (
                                    <span className="absolute bottom-0 left-0 right-0 h-[2px] bg-[#0AE5D1] rounded-full shadow-[0_0_8px_#0AE5D1] animate-pulse" />
                                )}
                            </Link>
                        );
                    })}
                </nav>

                {/* Back to Home CTA — RIGHT */}
                <Link
                    href="/"
                    className="flex items-center gap-2 text-teal-600 hover:text-teal-700 font-normal text-sm transition-colors active:scale-95 group"
                >
                    <svg className="w-4 h-4 transition-transform group-hover:-translate-x-1" fill="none" stroke="currentColor" viewBox="0 0 24 24" strokeWidth="2.5">
                        <path strokeLinecap="round" strokeLinejoin="round" d="M10 19l-7-7m0 0l7-7m-7 7h18" />
                    </svg>
                    Back to Home
                </Link>
            </div>
        </header>
    );
}
