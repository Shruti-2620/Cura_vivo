'use client'
import Image from "next/image";
import Link from "next/link";
import { useState, useEffect } from "react";
import { Shield, Lock, Activity, FileText, MessageSquare, Mail, ArrowRight } from "lucide-react";
import SubHeader from "@/components/SubHeader";

export default function FaqClient() {
    const [openSubIndex, setOpenSubIndex] = useState<string | null>(null);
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

    const faqs = [
        {
            question: "How MedBro works?",
            subQuestions: [
                { q: "Is facial recognition data stored?", a: "Facial recognition is used only for identity verification in emergencies. Any biometric processing follows strict security and privacy standards and is not misused or shared." },
                { q: "Can I add emergency contacts?", a: "Your profile is end-to-end encrypted. You can add trusted contacts who can view your details in case of emergency." },
                { q: "Who can access my medical records?", a: "Only you can access your records under normal circumstances. In emergency situations, authorized hospitals can request access using secure facial recognition verification to help provide immediate care when you are unable to respond." },
                { q: "Can MedBro employees see my medical records?", a: "No. Your data is encrypted, and we do not have access to your personal medical documents. Your privacy is our top priority." }
            ]
        },
        {
            question: "How does emergency access work?",
            subQuestions: [
                { q: "How does emergency access work if I am unconscious?", a: "If you are unable to respond, partnered hospitals can use facial recognition to identify you and request access to your critical medical data (such as allergies, conditions, and medications). This access is limited, logged, and strictly for emergency use only." },
                { q: "What kind of information is shared in an emergency?", a: "Only essential, life-saving information is shared, such as: Allergies, Current medications, Medical conditions, Emergency contacts, Full documents are not automatically exposed unless required and authorized." },
                { q: "Will anyone be able to open my vault using my face?", a: "No. Facial recognition access is restricted to verified medical institutions integrated with MedBro’s emergency system. Random individuals or unauthorized users cannot access your data." },
                 { q: "Will my family be notified during an emergency?", a: "Yes. If emergency access is triggered, your selected emergency contacts will automatically receive alerts along with your last known GPS location (if enabled), so they can act quickly." }
            ]
        },
        {
            question: "How to use MedBro?",
            subQuestions: [
                { q: "What file formats are supported?", a: "Simply upload your medical documents to your secure Vault. We support most standard image and document formats." },
                { q: "Do I need internet access to use MedBro?", a: "You can view limited cached data offline, but full access and document uploads require an internet connection. Emergency systems rely on connectivity for real-time access." },
                { q: "Does MedBro track my location all the time?", a: "No. Your location is only accessed during emergency situations and only if you have enabled this feature. We do not continuously track your location." },
                { q: "Can I delete my data permanently?", a: "Yes. You can delete your documents or your entire account at any time. Once deleted, your data is permanently removed from our systems within a defined period." }


            ]
        },
        {
            question: "Is my data secure?",
            subQuestions: [
                { q: "Is my medical data safe in MedBro?", a: "Yes. All your medical documents are protected using advanced encryption, meaning your data is stored securely and cannot be accessed without proper authorization. We follow strict security protocols to ensure your information remains private and protected." },
                { q: "What if I lose my phone? Can someone access my data?", a: "No. Your data is securely stored in the cloud and protected by encryption and authentication layers. Losing your device does not give anyone access to your medical records." },
                { q: "Is my data shared with third parties or advertisers?", a: "No. We do not sell or share your personal or medical data with advertisers or third parties for marketing purposes." },
                { q: "How do I trust MedBro with such sensitive data?", a: "We use industry-grade encryption, strict access controls, and transparent privacy policies. Every emergency access is logged and monitored to prevent misuse." }
            ]
            
        }
    ];



    return (
        <div className="min-h-screen bg-[#FAFAFA] text-slate-800 font-sans selection:bg-teal-600 selection:text-white pb-24 md:pb-0">
            <style jsx global>{`
                @keyframes scanLineToFro {
                    0% { transform: translateY(0px); }
                    100% { transform: translateY(440px); } 
                }
                .animate-scan-to-fro {
                    animation: scanLineToFro 2.5s ease-in-out infinite alternate;
                }
            `}</style>

            <SubHeader />

            <main className="relative pt-12 pb-24 overflow-hidden">
                <div className="w-[90vw] max-w-[1200px] mx-auto">
                    <div className="bg-white rounded-[2.5rem] shadow-[0_20px_50px_rgba(10,229,209,0.12)] border border-slate-100 overflow-hidden p-8 sm:p-12 lg:p-16">
                        <span className="text-[#0AE5D1] font-bold tracking-widest uppercase text-sm mb-4 block">Help Center</span>
                        <h1 className="text-4xl md:text-5xl font-extrabold text-slate-900 mb-12 tracking-tight leading-tight">
                            Frequently Asked <br />
                            <span className="text-[#0AE5D1]">F</span>
                            <span className="text-slate-900">A</span>
                            <span className="text-[#0AE5D1]">Q</span>
                            <span className="text-slate-900">s</span>
                        </h1>

                        <div className="space-y-4">
                            {faqs.map((faq, index) => (
                                <div key={index} className="rounded-3xl border transition-all duration-500 ease-in-out bg-slate-50 border-teal-100 shadow-sm">
                                    <div className="w-full text-left p-6 flex items-center justify-between gap-4">
                                        <h3 className="text-lg font-bold transition-colors duration-300 text-teal-600">{faq.question}</h3>
                                    </div>
                                    <div className="grid transition-all duration-500 ease-in-out grid-rows-[1fr] opacity-100">
                                        <div className="overflow-hidden px-6 pb-6">
                                            <div className="space-y-3 border-t border-slate-200/60 pt-4">
                                                {faq.subQuestions.map((sub, i) => (
                                                    <div key={i} className="flex flex-col gap-1 border-b border-slate-100 pb-2 last:border-0">
                                                        <div onClick={() => setOpenSubIndex(openSubIndex === `${index}-${i}` ? null : `${index}-${i}`)} className="flex items-center justify-between w-full text-sm text-slate-700 font-bold hover:text-teal-500 cursor-pointer transition-colors group">
                                                            <div className="flex items-center gap-2">
                                                                <span className="w-1.5 h-1.5 bg-teal-400 rounded-full flex-shrink-0"></span>
                                                                <span>{sub.q}</span>
                                                            </div>
                                                            <svg className={`w-4 h-4 flex-shrink-0 transition-transform duration-300 ${openSubIndex === `${index}-${i}` ? 'rotate-180 text-teal-500' : 'text-slate-400'}`} fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 9l-7 7-7-7" /></svg>
                                                        </div>
                                                        {openSubIndex === `${index}-${i}` && <p className="text-sm text-slate-500 pl-4 py-2">{sub.a}</p>}
                                                    </div>
                                                ))}
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            ))}
                        </div>

                        {/* Centered Support CTA Banner at the Bottom */}
                        <div className="border-t border-slate-100 pt-12 mt-12 flex flex-col items-center text-center max-w-2xl mx-auto">
                            <div className="w-16 h-16 bg-teal-50 rounded-full flex items-center justify-center mb-6 text-[#0AE5D1] shadow-sm">
                                <MessageSquare className="w-8 h-8" />
                            </div>
                            <h3 className="text-3xl font-extrabold text-slate-900 mb-3 tracking-tight">Still have questions?</h3>
                            <p className="text-slate-500 font-medium mb-8 leading-relaxed max-w-md">
                                Can't find the answer you're looking for? Reach out to our friendly 24/7 care team.
                            </p>
                            <Link 
                                href="/support" 
                                className="inline-flex items-center justify-center gap-2 px-8 py-4 rounded-2xl bg-[#0AE5D1] text-white font-bold text-base shadow-xl shadow-teal-500/10 hover:bg-[#08c7b6] transition-all duration-300 hover:-translate-y-0.5 active:scale-95 group"
                            >
                                <Mail className="w-5 h-5" />
                                <span>Contact Support</span>
                                <ArrowRight className="w-5 h-5 transition-transform group-hover:translate-x-1" />
                            </Link>
                        </div>
                    </div>
                </div>
            </main>

            <button 
                onClick={scrollToTop}
                className={`fixed right-6 bottom-24 md:bottom-10 z-[70] p-4 bg-white border-2 border-[#0AE5D1] text-[#0AE5D1] rounded-full shadow-2xl transition-all duration-500 hover:bg-[#0AE5D1] hover:text-white active:scale-90 ${showBackToTop ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-10 pointer-events-none'}`}
            >
                <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="3" d="M5 15l7-7 7 7" /></svg>
            </button>


        </div>
    );
}
