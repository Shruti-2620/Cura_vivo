'use client'
import Image from "next/image";
import Link from "next/link";
import { useState, useEffect } from "react";
import SubHeader from "@/components/SubHeader";

export default function DeleteAccountClient() {
    const [showBackToTop, setShowBackToTop] = useState(false);

    useEffect(() => {
        const handleScroll = () => {
            setShowBackToTop(window.scrollY > 400);
        };
        window.addEventListener("scroll", handleScroll);
        return () => window.removeEventListener("scroll", handleScroll);
    }, []);

    const scrollToTop = () => {
        window.scrollTo({ top: 0, behavior: "smooth" });
    };

    const steps = [
        {
            number: "01",
            title: "Request Deletion",
            desc: "Send an email to support@medbro.life from your registered email address with the subject 'Account Deletion Request'."
        },
        {
            number: "02",
            title: "Admin Verification",
            desc: "The MedBro admin team will verify your identity and process the request to ensure all sensitive health data is wiped securely."
        },
        {
            number: "03",
            title: "Final Confirmation",
            desc: "Once the deletion is complete, you will receive a final confirmation email. Your data will be permanently removed from our servers."
        }
    ];

    return (
        <div className="min-h-screen bg-[#FAFAFA] text-slate-800 font-sans selection:bg-teal-600 selection:text-white pb-24 md:pb-0">
            <style jsx global>{`
                @keyframes shred {
                    0% { transform: translateY(0) opacity: 1; }
                    100% { transform: translateY(20px) opacity: 0; }
                }
                .animate-shred {
                    animation: shred 1.5s infinite;
                }
            `}</style>

            <SubHeader />

            <main className="relative pt-12 pb-24 overflow-hidden">
                <div className="w-[90vw] max-w-[1200px] mx-auto">
                    <div className="bg-white rounded-[2.5rem] shadow-[0_20px_50px_rgba(10,229,209,0.12)] border border-slate-100 overflow-hidden flex flex-col lg:flex-row">
                        
                        {/* Steps Section */}
                        <div className="flex-1 p-8 sm:p-12 lg:p-16">
                            <span className="text-rose-500 font-bold tracking-widest uppercase text-sm mb-4 block">Account Management Info</span>
                            <h1 className="text-4xl md:text-5xl font-extrabold text-slate-900 mb-8 tracking-tight leading-tight">
                                Delete Your <br />
                                <span className="text-[#0AE5D1]">Account</span>
                            </h1>
                            <p className="text-slate-500 mb-12 max-w-md leading-relaxed">
                                We value your privacy. If you choose to leave MedBro, follow these steps to permanently erase your medical vault.
                            </p>

                            <div className="space-y-6">
                                {steps.map((step, index) => (
                                    <div key={index} className="flex gap-6 group">
                                        <div className="text-3xl font-black text-slate-100 group-hover:text-teal-100 transition-colors duration-300">
                                            {step.number}
                                        </div>
                                        <div className="pb-6 border-b border-slate-100 last:border-0">
                                            <h3 className="text-lg font-bold text-slate-800 mb-2">{step.title}</h3>
                                            <p className="text-sm text-slate-500 leading-relaxed">{step.desc}</p>
                                        </div>
                                    </div>
                                ))}
                            </div>

                            <div className="mt-10 p-6 bg-rose-50 rounded-3xl border border-rose-100">
                                <p className="text-xs text-rose-600 font-medium leading-relaxed">
                                    <strong>Warning:</strong> Account deletion is permanent. Once the admin processes your request, all your medical documents and data will be wiped from our encrypted servers.
                                </p>
                            </div>
                        </div>

                        {/* Updated Visual Section - Account Deletion Graphic */}
                        <div className="lg:w-[45%] bg-gradient-to-br from-rose-50/50 to-white flex items-center justify-center p-12 relative lg:border-l lg:border-slate-100">
                            <div className="relative w-full max-w-[320px] flex flex-col items-center">
                                {/* Trash / Shredder Visual */}
                                <div className="relative w-48 h-48 bg-white rounded-[3rem] shadow-2xl flex items-center justify-center mb-8 border border-rose-100">
                                    <div className="absolute -top-4 -right-4 bg-rose-500 text-white text-[10px] font-black px-4 py-2 rounded-full uppercase tracking-widest shadow-lg">
                                        Permanent
                                    </div>
                                    <svg className="w-24 h-24 text-rose-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.5" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                                    </svg>
                                </div>
                                
                                {/* Abstract Data Particles */}
                                <div className="space-y-2 w-full px-8">
                                    <div className="h-1.5 w-full bg-rose-100 rounded-full overflow-hidden">
                                        <div className="h-full w-1/2 bg-rose-400 animate-[shred_2s_infinite]"></div>
                                    </div>
                                    <div className="h-1.5 w-3/4 bg-rose-50 rounded-full overflow-hidden mx-auto">
                                        <div className="h-full w-1/3 bg-rose-300 animate-[shred_1.5s_infinite_0.2s]"></div>
                                    </div>
                                    <div className="h-1.5 w-1/2 bg-rose-100 rounded-full overflow-hidden mx-auto">
                                        <div className="h-full w-1/4 bg-rose-200 animate-[shred_2.5s_infinite_0.4s]"></div>
                                    </div>
                                </div>

                                <div className="mt-8 text-center">
                                    <h4 className="text-slate-900 font-bold text-xl mb-2">Account Deletion</h4>
                                    <p className="text-slate-400 text-sm leading-relaxed">All encrypted health records and personal identifiers are purged from the node.</p>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </main>

            {/* Back to Top Button */}
            <button 
                onClick={scrollToTop}
                className={`fixed right-6 bottom-24 md:bottom-10 z-[70] p-4 bg-white border-2 border-[#0AE5D1] text-[#0AE5D1] rounded-full shadow-2xl transition-all duration-500 hover:bg-[#0AE5D1] hover:text-white active:scale-90 ${showBackToTop ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-10 pointer-events-none'}`}
            >
                <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="3" d="M5 15l7-7 7 7" /></svg>
            </button>
        </div>
    );
}
