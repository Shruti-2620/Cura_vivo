import Image from "next/image";
import Link from "next/link";
import SubHeader from "@/components/SubHeader";

export default function TermsAndConditions() {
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
                        Terms of <span className="text-[#0AE5D1]">Service</span>
                    </h1>
                    <p className="max-w-2xl mx-auto text-lg text-slate-600 leading-relaxed mb-0">
                        Please read these terms of service carefully before using our platform. These rules ensure MedBro remains a secure and reliable space for your health data.
                    </p>
                </div>
            </section>

           
            <main className="w-[75vw] mx-auto pb-24 relative z-10">
                <div className="bg-white rounded-[2rem] shadow-[0_8px_30px_rgba(10,229,209,0.15)] border border-slate-200 p-8 sm:p-12 lg:p-14">

                    <div className="space-y-12">

                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                                    </svg>
                                </div>
                                1. Introduction
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p>
                                    Welcome to MedBro. By accessing or using our application, you agree to comply with and be bound by these Terms.
                                </p>
                            </div>
                        </section>

                        {/* 2. Nature of Service */}
                        <section className="relative">
                             <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
                                    </svg>
                                </div>
                                2. Nature of Service
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p className="mb-4">
                                    MedBro is a secure digital vault designed to store, manage, and provide controlled access to medical records and health-related documents.
                                </p>
                                <p>
                                    MedBro also provides emergency access features, including facial recognition identification and emergency contact alerts.
                                </p>
                            </div>
                        </section>

                        {/* 3. No Medical Advice */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                                    </svg>
                                </div>
                                3. No Medical Advice
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p>
                                    MedBro does not provide medical advice, diagnosis, or treatment. The app is strictly for storage and emergency access purposes.
                                </p>
                            </div>
                        </section>

                        {/* 4. User Responsibilities */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                                    </svg>
                                </div>
                                4. User Responsibilities
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p className="mb-4">You agree to:</p>
                                <ul className="space-y-3 mb-4">
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Provide accurate information</span>
                                    </li>
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Upload only documents you own or are authorized to use</span>
                                    </li>
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Maintain confidentiality of your login credentials</span>
                                    </li>
                                </ul>
                                <p>You are solely responsible for the content you upload.</p>
                            </div>
                        </section>

                        {/* 5. Data Security Disclaimer */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
                                    </svg>
                                </div>
                                5. Data Security Disclaimer
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p>
                                    While MedBro uses advanced encryption and security measures, we cannot guarantee absolute protection against all risks. Users acknowledge inherent risks of digital storage.
                                </p>
                            </div>
                        </section>

                        {/* 6. Emergency Access Feature */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9" />
                                    </svg>
                                </div>
                                6. Emergency Access Feature
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p className="mb-4">In emergency situations:</p>
                                <ul className="space-y-3 mb-4">
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Authorized medical institutions may access limited critical data</span>
                                    </li>
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Access is granted via facial recognition verification</span>
                                    </li>
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">All access is logged and monitored</span>
                                    </li>
                                </ul>
                                <p>MedBro is not liable for misuse by third parties outside its control.</p>
                            </div>
                        </section>

                        {/* 7. Facial Recognition Use */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5.121 17.804A13.937 13.937 0 0112 16c2.5 0 4.847.655 6.879 1.804M15 10a3 3 0 11-6 0 3 3 0 016 0zm6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                                    </svg>
                                </div>
                                7. Facial Recognition Use
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p>
                                    Facial recognition is used strictly for identity verification in emergencies. Unauthorized use is strictly prohibited.
                                </p>
                            </div>
                        </section>

                        {/* 8. Limitation of Liability */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                                    </svg>
                                </div>
                                8. Limitation of Liability
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p className="mb-4">MedBro is not responsible for:</p>
                                <ul className="space-y-3">
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Data loss</span>
                                    </li>
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Unauthorized access due to user negligence</span>
                                    </li>
                                    <li className="flex items-start gap-3">
                                        <div className="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-[#E6FCFA]/50 flex items-center justify-center">
                                            <div className="w-2 h-2 rounded-full bg-[#0AE5D1]" />
                                        </div>
                                        <span className="text-slate-700">Medical decisions made using stored data</span>
                                    </li>
                                </ul>
                            </div>
                        </section>

                        {/* 9. Termination */}
                        <section className="relative">
                             <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                                    </svg>
                    
                                </div>
                                9. Termination
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p>
                                    We reserve the right to suspend or terminate accounts for violations.
                                </p>
                            </div>
                        </section>

                        {/* 10. Governing Law */}
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 6l3 1m0 0l-3 9a5.002 5.002 0 006.001 0M6 7l3 9M6 7l6-2m6 2l3-1m-3 1l-3 9a5.002 5.002 0 006.001 0M18 7l3 9m-3-9l-6-2m0-2v2m0 16V5m0 16H9m3 0h3" />
                                    </svg>
                                </div>
                                10. Governing Law
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p>
                                    These Terms are governed by the laws of India.
                                </p>
                            </div>
                        </section>

                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                                    </svg>
                                </div>
                                9. User Responsibilities
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p>
                                    You agree to provide accurate information,upload only documents you own or are authorized to use,maintain confidentiality of your login credentials and,you are solely responsible for the content you upload.

                                </p>
                            </div>
                        </section>

                          <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                                    </svg>
                                </div>
                                10. Emergency Access Feauture
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p>
                                    In emergency situations:authorized medical institutions may access limited critical data.Access is granted via facial recognition verification and all access is logged and monitored.MedBro is not liable for misuse by third parties outside its control.


                                </p>
                            </div>
                        </section>

                        
                        <section className="relative">
                            <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                                    </svg>
                                </div>
                                11. Termination
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p>
                                    We reserve the right to suspend or terminate accounts for violations.

                                </p>
                            </div>
                        </section>

                        
                        <section className="relative">
                             <h2 className="flex flex-col sm:flex-row sm:items-center gap-4 text-xl font-bold text-slate-900 mb-4">
                                <div className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-xl bg-[#E6FCFA]/50 text-[#0AE5D1]">
                                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                                    </svg>
                                </div>
                                12. Governing Law
                            </h2>
                            <div className="sm:pl-14 text-base text-slate-600 leading-relaxed">
                                <p>
                                    These Terms are governed by the laws of India.

                                </p>
                            </div>
                        </section>
                        

                    </div>
                </div>
            </main>


        </div>
    );
}