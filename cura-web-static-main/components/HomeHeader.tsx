'use client';

import Link from 'next/link';
import Image from 'next/image';

export default function HomeHeader() {
    return (
        <header className="fixed top-0 left-0 right-0 z-50 bg-white/80 backdrop-blur-md border-b border-slate-200/60 shadow-sm">
            <div className="max-w-6xl mx-auto px-6 sm:px-12 xl:px-24 h-16 flex items-center justify-between">
                {/* Logo + wordmark — LEFT */}
                <Link href="/" className="flex items-center gap-3 flex-shrink-0">
                    <Image 
                        src="/medbro-logo-v2.png" 
                        alt="MedBro Logo" 
                        width={32} 
                        height={32} 
                        className="object-cover rounded-lg shadow-sm border border-[#0AE5D1]/20 bg-white" 
                        priority
                    />
                    <span className="font-extrabold text-xl tracking-tight text-slate-900 hidden sm:block">MedBro</span>
                </Link>

                {/* Nav buttons — RIGHT */}
                <div className="flex items-center gap-3">
                    <a
                        href="https://hospital.medbro.life"
                        className="px-3 py-2 sm:px-5 sm:py-2 text-xs sm:text-sm font-semibold text-slate-700 border border-slate-200 bg-white hover:bg-slate-50 rounded-lg transition-all shadow-sm flex items-center gap-1 sm:gap-2"
                    >
                        <svg xmlns="http://www.w3.org/2000/svg" className="hidden sm:block w-4 h-4 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                            <path strokeLinecap="round" strokeLinejoin="round" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-2 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" />
                        </svg>
                        Hospital Portal
                    </a>
                    <a
                        href="https://web.medbro.life"
                        className="px-3 py-2 sm:px-5 sm:py-2 text-xs sm:text-sm font-bold text-white bg-slate-900 hover:bg-slate-800 rounded-lg flex items-center gap-1 sm:gap-2 shadow-md hover:-translate-y-px transition-all"
                    >
                        <svg xmlns="http://www.w3.org/2000/svg" className="hidden sm:block w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                            <path strokeLinecap="round" strokeLinejoin="round" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" />
                        </svg>
                        Patient Portal
                    </a>
                </div>
            </div>
        </header>
    );
}
