import Link from "next/link";
import Image from "next/image";
import SubHeader from "@/components/SubHeader";
import { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Contact Us | MedBro',
  description: 'Get in touch with the MedBro team for customer support, hospital partnerships, or business inquiries.',
  openGraph: {
    title: 'Contact Us | MedBro',
    description: 'Reach out to MedBro for support or partnership opportunities.',
    url: 'https://medbro.life/contact',
    siteName: 'MedBro',
    locale: 'en_US',
    type: 'website',
  },
};

export default function ContactPage() {
    return (
        <div className="min-h-screen bg-[#FAFAFA] text-slate-800 font-sans selection:bg-teal-600 selection:text-white pb-24 md:pb-0 flex flex-col">
            <SubHeader />

            <main className="flex-grow flex items-center justify-center pt-12 pb-24 px-4 sm:px-6">
                <div className="w-full max-w-5xl bg-white rounded-[2.5rem] shadow-[0_20px_50px_rgba(10,229,209,0.12)] border border-slate-100 overflow-hidden flex flex-col lg:flex-row">
                    
                    {/* Left Info Section */}
                    <div className="flex-1 p-8 sm:p-12 lg:p-16">
                        <span className="text-[#0AE5D1] font-bold tracking-widest uppercase text-sm mb-4 block">Get In Touch</span>
                        <h1 className="text-4xl md:text-5xl font-extrabold text-slate-900 mb-8 tracking-tight leading-tight">
                            Contact <span className="text-[#0AE5D1]">Us</span>
                        </h1>
                        <p className="text-slate-500 mb-12 max-w-md leading-relaxed">
                            Have questions or want to work with us? Reach out through one of the channels below and our team will get back to you as soon as possible.
                        </p>

                        <div className="space-y-8">
                            <div className="flex items-start gap-4 group">
                                <div className="w-14 h-14 bg-teal-50 group-hover:bg-[#0AE5D1] group-hover:text-white transition-colors duration-300 rounded-2xl flex items-center justify-center text-teal-600 flex-shrink-0 mt-1 shadow-sm">
                                    <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" /></svg>
                                </div>
                                <div>
                                    <h3 className="text-xl font-bold text-slate-900 mb-2">Customer Support</h3>
                                    <p className="text-slate-500 mb-2 text-sm leading-relaxed">For questions about your account, app usage, or emergency issues.</p>
                                    <a href="mailto:support@medbro.life" className="text-teal-600 font-bold hover:text-teal-700 transition-colors">support@medbro.life</a>
                                </div>
                            </div>
                            
                            <div className="flex items-start gap-4 group">
                                <div className="w-14 h-14 bg-slate-50 group-hover:bg-slate-900 group-hover:text-white transition-colors duration-300 rounded-2xl flex items-center justify-center text-slate-700 flex-shrink-0 mt-1 border border-slate-100 shadow-sm">
                                    <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" /></svg>
                                </div>
                                <div>
                                    <h3 className="text-xl font-bold text-slate-900 mb-2">Partnerships</h3>
                                    <p className="text-slate-500 mb-2 text-sm leading-relaxed">For hospitals, medical professionals, or business inquiries.</p>
                                    <a href="mailto:partners@medbro.life" className="text-slate-700 font-bold hover:text-slate-900 transition-colors">partners@medbro.life</a>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    {/* Visual Section */}
                    <div className="lg:w-[45%] bg-gradient-to-br from-[#E6FCFA]/50 to-white flex items-center justify-center p-12 relative lg:border-l lg:border-slate-100 hidden md:flex">
                        <div className="w-64 h-64 bg-white rounded-[3rem] shadow-[0_20px_50px_rgba(10,229,209,0.15)] flex items-center justify-center border-4 border-teal-50 relative group hover:scale-105 transition-transform duration-500">
                            <div className="absolute top-0 right-0 w-24 h-24 bg-[#0AE5D1] rounded-full blur-2xl opacity-20 group-hover:opacity-40 transition-opacity animate-pulse"></div>
                            <svg className="w-24 h-24 text-[#0AE5D1]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.5" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
                            </svg>
                        </div>
                    </div>
                </div>
            </main>
        </div>
    );
}
