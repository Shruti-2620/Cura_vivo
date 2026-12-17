'use client'
import Image from "next/image";
import Link from "next/link";
import { useState, useEffect, useRef } from "react";
import SubHeader from "@/components/SubHeader";

const founders = [
    {
        name: "Shudharshan J",
        role: "CEO",
        image: "/sudarshan.jpg",
        desc: "Visionary leader driving the mission and growth of MedBro.",
        bio: "As CEO, Shudharshan shapes the strategic vision of MedBro, leading the company from concept to reality. His relentless focus on solving real-world medical emergencies has built the foundation of a product trusted by hospitals and users alike.",
        tag: "Product Vision & Strategy"
    },
    {
        name: "Anna Shajan",
        role: "COO",
        image: "/anna.jpg",
        desc: "Strategic leader shaping the direction and impact of MedBro.",
        bio: "Anna drives operational excellence at MedBro, translating strategy into execution. She ensures every team, process, and milestone aligns with MedBro's mission to make secure medical records universally accessible.",
        tag: "Operations & Execution"
    },
    {
        name: "Leena Esther A",
        role: "CMO",
        image: "/leena.jpg",
        desc: "Creative force behind MedBro's brand and market presence.",
        bio: "Leena leads MedBro's marketing strategy, crafting compelling narratives that connect with patients, healthcare professionals, and investors. Her work ensures MedBro's mission resonates across every channel and touchpoint.",
        tag: "Brand & Marketing"
    }
];

function useInView(threshold = 0.15) {
    const ref = useRef<HTMLDivElement>(null);
    const [inView, setInView] = useState(false);
    useEffect(() => {
        const el = ref.current;
        if (!el) return;
        const observer = new IntersectionObserver(
            ([entry]) => { if (entry.isIntersecting) setInView(true); },
            { threshold }
        );
        observer.observe(el);
        return () => observer.disconnect();
    }, [threshold]);
    return { ref, inView };
}

function RoleBadge({ role }: { role: string }) {
    return (
        <div className="flex items-center gap-3">
            <div className="w-1 h-7 rounded-full bg-[#0AE5D1]" />
            <span className="text-lg font-black tracking-wide text-[#0AE5D1] uppercase">
                {role}
            </span>
        </div>
    );
}

function FounderCard({ founder, index, onOpen }: { founder: typeof founders[number]; index: number; onOpen: () => void }) {
    const { ref, inView } = useInView(0.15);
    const isEven = index % 2 === 0;

    return (
        <div
            ref={ref}
            className={`flex flex-col ${isEven ? 'md:flex-row' : 'md:flex-row-reverse'} items-stretch rounded-[2.5rem] overflow-hidden
                border border-slate-100 shadow-[0_8px_40px_rgba(10,229,209,0.07)] bg-white
                transition-all duration-1000 ${inView ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-16'}`}
            style={{ transitionDelay: `${index * 120}ms` }}
        >
            {/* Image Panel */}
            <div className="relative w-full md:w-[45%] h-[320px] md:h-auto min-h-[320px] bg-slate-100 overflow-hidden">
                {founder.image.startsWith('/') && founder.image !== '/placeholder-avatar.png' ? (
                    <Image
                        src={founder.image}
                        alt={founder.name}
                        fill
                        className="object-cover transition-transform duration-700 hover:scale-105"
                    />
                ) : (
                    <div className="w-full h-full flex items-center justify-center bg-gradient-to-br from-[#E6FCFA] to-slate-100">
                        <div className="w-24 h-24 rounded-full bg-white border-2 border-[#0AE5D1]/30 flex items-center justify-center shadow-md">
                            <span className="text-3xl font-bold text-[#0AE5D1]">
                                {founder.name.split(' ').map(n => n[0]).join('')}
                            </span>
                        </div>
                    </div>
                )}
                {/* Subtle gradient edge blend */}
                <div className={`absolute inset-0 bg-gradient-to-r ${isEven ? 'from-transparent to-white' : 'from-white to-transparent'} opacity-20 pointer-events-none hidden md:block`} />
                {/* Tag badge on image */}
                <div className="absolute bottom-4 left-4">
                    <span className="text-[10px] font-bold uppercase tracking-widest text-slate-600 bg-white/80 backdrop-blur-sm border border-slate-200 px-3 py-1.5 rounded-full shadow-sm">
                        {founder.tag}
                    </span>
                </div>
            </div>

            {/* Text Panel */}
            <div className={`w-full md:w-[55%] flex flex-col justify-between p-8 md:p-12 bg-white ${isEven ? 'border-l border-slate-100' : 'border-r border-slate-100'}`}>
                <div>
                    {/* Popping role badge */}
                    <div className="mb-4">
                        <RoleBadge role={founder.role} />
                    </div>

                    <h3 className="text-3xl md:text-4xl font-extrabold text-slate-900 mb-4 tracking-tight">{founder.name}</h3>
                    <p className="text-slate-600 leading-relaxed font-medium mb-6">{founder.desc}</p>

                    {/* Divider */}
                    <div className="flex items-center gap-3 mb-5">
                        <div className="w-8 h-[1.5px] bg-[#0AE5D1]/50 rounded-full" />
                        <span className="text-xs text-slate-400 uppercase font-semibold tracking-wider">About</span>
                        <div className="flex-1 h-[1px] bg-slate-100" />
                    </div>

                    {/* Expanded bio */}
                    <p className="text-slate-500 text-sm leading-relaxed">{founder.bio}</p>
                </div>

                {/* Footer row */}
                <div className="mt-10 flex items-center justify-end">
                    <button
                        onClick={onOpen}
                        className="group flex items-center gap-2 text-sm font-bold text-[#0AE5D1] hover:text-[#0774a4] transition-colors"
                    >
                        View Full Profile
                        <svg className="w-4 h-4 transition-transform group-hover:translate-x-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M9 5l7 7-7 7" />
                        </svg>
                    </button>
                </div>
            </div>
        </div>
    );
}

export default function FoundersClient() {
    const [showBackToTop, setShowBackToTop] = useState(false);
    const [selectedFounder, setSelectedFounder] = useState<typeof founders[number] | null>(null);
    const { ref: heroRef, inView: heroInView } = useInView(0.1);

    useEffect(() => {
        const handleScroll = () => setShowBackToTop(window.scrollY > 400);
        window.addEventListener("scroll", handleScroll);
        return () => window.removeEventListener("scroll", handleScroll);
    }, []);

    useEffect(() => {
        const handleKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setSelectedFounder(null); };
        window.addEventListener('keydown', handleKey);
        return () => window.removeEventListener('keydown', handleKey);
    }, []);

    const scrollToTop = () => window.scrollTo({ top: 0, behavior: "smooth" });

    return (
        <div className="min-h-screen bg-[#FAFAFA] text-slate-800 font-sans selection:bg-teal-600 selection:text-white">

            {/* Subtle background blobs */}
            <div className="fixed inset-0 pointer-events-none z-0 overflow-hidden">
                <div className="absolute -top-32 -right-32 w-[600px] h-[600px] bg-[#0AE5D1]/6 rounded-full blur-[120px]" />
                <div className="absolute bottom-0 -left-32 w-[500px] h-[500px] bg-[#0774a4]/5 rounded-full blur-[120px]" />
            </div>

            <SubHeader />

            <main className="relative pt-16 pb-32 overflow-hidden z-10">
                {/* Hero heading */}
                <div
                    ref={heroRef}
                    className={`w-[85vw] max-w-[1100px] mx-auto text-center mb-20 transition-all duration-1000 ${heroInView ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-10'}`}
                >
                    <span className="text-[#0AE5D1] font-bold tracking-widest uppercase text-xs mb-4 block">Meet the Founders</span>
                    <h1 className="text-5xl md:text-7xl font-extrabold text-slate-900 mb-6 tracking-tight leading-none">
                        The Minds Behind{' '}
                        <span className="text-[#0AE5D1]">MedBro</span>
                    </h1>
                    <p className="max-w-xl mx-auto text-base text-slate-500 leading-relaxed">
                        Meet the visionaries reshaping the future of medical record accessibility and security.
                    </p>
                    <div className="flex items-center justify-center gap-4 mt-8">
                        <div className="w-16 h-[1px] bg-slate-200" />
                        <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                        <div className="w-16 h-[1px] bg-slate-200" />
                    </div>
                </div>

                {/* Cards */}
                <div className="w-[85vw] max-w-[1100px] mx-auto flex flex-col gap-8">
                    {founders.map((founder, index) => (
                        <FounderCard
                            key={index}
                            founder={founder}
                            index={index}
                            onOpen={() => setSelectedFounder(founder)}
                        />
                    ))}
                </div>
            </main>

            {/* Back to Top */}
            <button
                onClick={scrollToTop}
                className={`fixed right-6 bottom-10 z-[70] p-4 bg-white border border-slate-200 text-[#0AE5D1] rounded-full shadow-lg transition-all duration-500 hover:bg-[#0AE5D1] hover:text-white hover:border-transparent active:scale-95 ${showBackToTop ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-10 pointer-events-none'}`}
            >
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="3" d="M5 15l7-7 7 7" />
                </svg>
            </button>

            {/* Modal */}
            {selectedFounder && (
                <div className="fixed inset-0 z-[100] flex items-center justify-center p-4">
                    <div
                        className="absolute inset-0 bg-slate-900/50 backdrop-blur-xl"
                        onClick={() => setSelectedFounder(null)}
                    />
                    <div className="relative bg-white border border-slate-100 rounded-[2rem] shadow-2xl max-w-4xl w-full max-h-[90vh] overflow-y-auto flex flex-col md:flex-row">
                        {/* Close */}
                        <button
                            onClick={() => setSelectedFounder(null)}
                            className="absolute top-5 right-5 z-10 p-2 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-500 hover:text-slate-800 transition-colors"
                        >
                            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                            </svg>
                        </button>

                        {/* Image */}
                        <div className="relative h-[260px] md:h-auto w-full md:w-[40%] bg-slate-100 overflow-hidden rounded-t-[2rem] md:rounded-l-[2rem] md:rounded-tr-none flex-shrink-0">
                            {selectedFounder.image.startsWith('/') && selectedFounder.image !== '/placeholder-avatar.png' ? (
                                <Image
                                    src={selectedFounder.image}
                                    alt={selectedFounder.name}
                                    fill
                                    className="object-cover"
                                />
                            ) : (
                                <div className="w-full h-full flex items-center justify-center bg-gradient-to-br from-[#E6FCFA] to-slate-100">
                                    <div className="w-24 h-24 rounded-full bg-white border-2 border-[#0AE5D1]/30 flex items-center justify-center shadow-md">
                                        <span className="text-3xl font-bold text-[#0AE5D1]">
                                            {selectedFounder.name.split(' ').map(n => n[0]).join('')}
                                        </span>
                                    </div>
                                </div>
                            )}
                            <div className="absolute inset-0 bg-gradient-to-t from-white/30 via-transparent to-transparent pointer-events-none" />
                            <div className="absolute bottom-4 left-4">
                                <span className="text-[10px] font-bold uppercase tracking-widest text-slate-600 bg-white/80 backdrop-blur-sm border border-slate-200 px-3 py-1.5 rounded-full shadow-sm">
                                    {selectedFounder.tag}
                                </span>
                            </div>
                        </div>

                        {/* Content */}
                        <div className="w-full md:w-[60%] flex flex-col justify-center p-8 md:p-10">
                            <div className="mb-4">
                                <RoleBadge role={selectedFounder.role} />
                            </div>
                            <h3 className="text-3xl font-extrabold text-slate-900 mb-3 tracking-tight">{selectedFounder.name}</h3>
                            <p className="text-slate-600 text-sm leading-relaxed mb-6">{selectedFounder.desc}</p>

                            <div className="flex items-center gap-3 mb-5">
                                <div className="w-6 h-[1.5px] bg-[#0AE5D1]/50 rounded-full" />
                                <span className="text-xs text-slate-400 uppercase tracking-wider font-semibold">Full Bio</span>
                                <div className="flex-1 h-[1px] bg-slate-100" />
                            </div>

                            <p className="text-slate-500 text-sm leading-relaxed">{selectedFounder.bio}</p>
                            <p className="mt-4 text-slate-400 text-sm leading-relaxed">
                                As the {selectedFounder.role}, {selectedFounder.name.split(' ')[0]} plays a critical role in the strategic direction and daily operations of MedBro, ensuring that our mission to provide secure and accessible medical records is met with the highest standards.
                            </p>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}
