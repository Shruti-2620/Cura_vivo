import Image from "next/image";
import Link from "next/link";
import SubHeader from "@/components/SubHeader";

export default function PrivacyPolicy() {
    return (
        <div className="min-h-screen bg-[#FAFAFA] text-slate-800 font-sans selection:bg-teal-600 selection:text-white">
         
            <SubHeader />

            <section className="relative pt-16 pb-8 overflow-hidden">
                <div className="absolute top-0 left-1/2 -translate-x-1/2 w-full h-full max-w-7xl pointer-events-none">
                    <div className="absolute -top-20 -right-20 w-96 h-96 bg-[#E6FCFA] rounded-full blur-3xl opacity-40" />
                    <div className="absolute top-40 -left-20 w-72 h-72 bg-[#0AE5D1] rounded-full blur-[100px] opacity-10" />
                </div>

                <div className="relative w-[75vw] mx-auto text-center">
                    <h1 className="text-4xl md:text-5xl font-extrabold text-slate-900 mb-6 tracking-tight">
                        Privacy <span className="text-[#0AE5D1]">Policy</span>
                    </h1>
                    <p className="max-w-2xl mx-auto text-lg text-slate-600 leading-relaxed mb-0">
                        Your health data is yours alone. We've built MedBro with uncompromising security and privacy from the ground up to ensure it stays that way.
                    </p>
                </div>
            </section>

            <main className="w-[75vw] mx-auto pb-24 relative z-10">
                <div className="bg-white rounded-[2rem] shadow-[0_8px_30px_rgba(10,229,209,0.15)] border border-slate-200 p-8 sm:p-12 lg:p-14">

                    <div className="space-y-12">

                        {/* 1. Overview */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                                    </svg>
                                </div>
                                1. Overview
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p>
                                    MedBro is committed to protecting your personal and sensitive health data.
                                </p>
                            </div>
                        </section>

                        {/* 2. Data We Collect */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
                                    </svg>
                                </div>
                                2. Data We Collect
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                                    <div className="p-4 rounded-xl bg-slate-50/50 border border-slate-100/50 hover:bg-slate-50 transition-colors">
                                        <h3 className="font-semibold text-slate-900 mb-2">Personal Data</h3>
                                        <ul className="text-sm space-y-1">
                                            <li>Name</li>
                                            <li>Contact details</li>
                                        </ul>
                                    </div>
                                    <div className="p-4 rounded-xl bg-slate-50/50 border border-slate-100/50 hover:bg-slate-50 transition-colors">
                                        <h3 className="font-semibold text-slate-900 mb-2">Health Data</h3>
                                        <ul className="text-sm space-y-1">
                                            <li>Medical records</li>
                                            <li>Prescriptions</li>
                                            <li>Reports</li>
                                        </ul>
                                    </div>
                                    <div className="p-4 rounded-xl bg-slate-50/50 border border-slate-100/50 hover:bg-slate-50 transition-colors">
                                        <h3 className="font-semibold text-slate-900 mb-2">Technical Data</h3>
                                        <ul className="text-sm space-y-1">
                                            <li>Device info</li>
                                            <li>IP address</li>
                                        </ul>
                                    </div>
                                </div>
                            </div>
                        </section>

                        {/* 3. How We Use Data */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                                    </svg>
                                </div>
                                3. How We Use Data
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <ul className="space-y-3">
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Store and organize documents</span>
                                    </li>
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Enable emergency access</span>
                                    </li>
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Improve app functionality</span>
                                    </li>
                                </ul>
                            </div>
                        </section>

                        {/* 4. Encryption & Security */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" />
                                    </svg>
                                </div>
                                4. Encryption & Security
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <ul className="space-y-3">
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Data is encrypted in transit and at rest</span>
                                    </li>
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Strict access controls are implemented</span>
                                    </li>
                                </ul>
                            </div>
                        </section>

                        {/* 5. Emergency Access & Facial Recognition */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5.121 17.804A13.937 13.937 0 0112 16c2.5 0 4.847.655 6.879 1.804M15 10a3 3 0 11-6 0 3 3 0 016 0zm6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                                    </svg>
                                </div>
                                5. Emergency Access & Facial Recognition
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <ul className="space-y-3">
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Used only in critical situations</span>
                                    </li>
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Limited data is shared</span>
                                    </li>
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Fully logged and monitored</span>
                                    </li>
                                </ul>
                            </div>
                        </section>

                        {/* 6. Data Sharing */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l3.59 3.59m0 0A9.953 9.953 0 0112 5c4.478 0 8.268 2.943 9.543 7a10.025 10.025 0 01-4.132 5.411m0 0L21 21" />
                                    </svg>
                                </div>
                                6. Data Sharing
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p className="mb-4 font-bold text-slate-900">We do NOT sell your data.</p>
                                <p className="mb-2">We may share data only:</p>
                                <ul className="space-y-3">
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">With authorized hospitals (emergency)</span>
                                    </li>
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">When legally required</span>
                                    </li>
                                </ul>
                            </div>
                        </section>

                        {/* 7. Location Data */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                                    </svg>
                                </div>
                                7. Location Data
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p>
                                    GPS is used only during emergencies and only if enabled.
                                </p>
                            </div>
                        </section>

                        {/* 8. User Rights */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
                                    </svg>
                                </div>
                                8. User Rights
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p className="mb-2">You can:</p>
                                <ul className="space-y-3">
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Access your data</span>
                                    </li>
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Delete your data</span>
                                    </li>
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Control emergency access settings</span>
                                    </li>
                                </ul>
                            </div>
                        </section>

                        {/* 9. Data Retention */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                                    </svg>
                                </div>
                                9. Data Retention
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p>
                                    Data is retained until you delete it or close your account.
                                </p>
                            </div>
                        </section>

                        {/* 10. Third-Party Services */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 15a4 4 0 004 4h9a5 5 0 10-.1-9.999 5.002 5.002 0 10-9.78 2.096A4.001 4.001 0 003 15z" />
                                    </svg>
                                </div>
                                10. Third-Party Services
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p>
                                    We may use secure cloud providers for storage.
                                </p>
                            </div>
                        </section>

                        {/* 11. Contact */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
                                    </svg>
                                </div>
                                11. Contact
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <ul className="space-y-2">
                                    <li><a href="mailto:support@medbro.life" className="font-medium text-[#0AE5D1] hover:text-[#08c7b5] transition-colors">support@medbro.life</a></li>
                                    <li><a href="mailto:partners@medbro.life" className="font-medium text-[#0AE5D1] hover:text-[#08c7b5] transition-colors">partners@medbro.life</a></li>
                                </ul>
                            </div>
                        </section>

                    </div>
                </div>
            </main>


        </div>
    );
}