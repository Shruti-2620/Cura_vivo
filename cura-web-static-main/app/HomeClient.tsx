'use client'
import { useEffect, useState } from 'react';
import Link from 'next/link';

import { Shield, Lock, Activity, ArrowRight, CheckCircle2, FileCheck, QrCode, Clock, ScanFace, FileHeart, Users, Smartphone, Download, ShieldCheck } from 'lucide-react';
import { motion, useInView } from 'framer-motion';
import dynamic from 'next/dynamic';

const MobileVaultScene = dynamic(() => import('@/components/MobileVaultScene'), { ssr: false });
const Particles = dynamic(() => import('@/components/Particles'), { ssr: false });

import PumpingHeart from '@/components/PumpingHeart';
import HourglassLoader from '@/components/HourglassLoader';
import ECGBackground from '@/components/ECGBackground';
import HomeHeader from '@/components/HomeHeader';

const fadeInUp: any = {
    hidden: { opacity: 0, y: 20 },
    visible: { opacity: 1, y: 0, transition: { duration: 0.8, ease: "easeOut" } }
};

const staggerContainer = {
    hidden: { opacity: 0 },
    visible: { opacity: 1, transition: { staggerChildren: 0.1 } }
};

export default function HomeClient() {
    return (
        <main className="min-h-screen bg-slate-50 selection:bg-[#0AE5D1] selection:text-white font-sans text-slate-600 overflow-x-hidden relative">

            {/* ── STICKY HEADER ── */}
            <HomeHeader />

            {/* Global Gradient Overlays */}
            <div className="fixed inset-0 pointer-events-none z-0">
                <div className="absolute top-[-20%] left-[-10%] w-[50%] h-[50%] bg-[#E6FCFA] blur-[120px] rounded-full mix-blend-multiply" />
                <div className="absolute bottom-[-10%] right-[-10%] w-[40%] h-[40%] bg-[#0AE5D1]/5 blur-[120px] rounded-full mix-blend-multiply" />
            </div>

            {/* HERO SECTION - LIGHT BENTO */}
            <section className="relative flex flex-col justify-center pt-24 pb-6 sm:pt-32 sm:pb-12 px-6 sm:px-12 lg:px-20 xl:px-32 z-10 overflow-hidden min-h-[100svh] sm:min-h-0">
                <ECGBackground />
                <motion.div className="w-full mx-auto relative z-20 flex flex-col items-center text-center">
                    <motion.div
                        variants={staggerContainer}
                        initial="hidden"
                        animate="visible"
                        className="w-full flex flex-col items-center"
                    >
                        <motion.div
                            variants={fadeInUp}
                            className="bg-transparent backdrop-blur-[3px] border-[1.5px] border-white shadow-[0_20px_50px_rgba(8,112,184,0.15),inset_0_0_20px_10px_rgba(255,255,255,0.6)] rounded-[2.5rem] p-8 sm:p-14 lg:p-20 mb-6 sm:mb-10 mt-2 sm:mt-6 relative z-10 w-full mx-auto flex flex-col items-center"
                        >
                            <h1 className="text-[2.5rem] leading-[1.1] sm:text-6xl lg:text-[4.5rem] font-extrabold text-slate-900 sm:leading-[1.05] tracking-tight mb-4 sm:mb-6">
                                In an Emergency, <br className="hidden sm:block" />
                                <span className="text-[#0AE5D1]">
                                    Every Second Counts
                                </span>
                            </h1>

                            <p className="text-base sm:text-lg text-slate-500 max-w-2xl mx-auto leading-snug sm:leading-relaxed font-medium px-2 sm:px-0">
                                MedBro is your secure <strong>Digital Health Identity</strong> and <strong>medical documents storage</strong> vault. <span className="sr-only">medbro life medbro.life</span> Store your complete medical history, prescriptions, allergies, and contacts in one encrypted cloud. <br className="hidden md:block" />
                                In emergencies, hospitals use <strong>secure facial recognition</strong> to access vital data instantly, even if you are unconscious.
                            </p>
                        </motion.div>

                        <motion.div variants={fadeInUp} className="flex flex-col sm:flex-row gap-3 justify-center w-full sm:w-auto px-4 sm:px-0">
                            <a
                                href="https://web.medbro.life"
                                className="group relative px-6 py-3 sm:px-8 sm:py-4 text-white font-bold text-base sm:text-lg rounded-xl overflow-hidden hover:-translate-y-0.5 transition-all w-full sm:w-auto flex justify-center"
                                style={{
                                    background: 'linear-gradient(to right, #0AE5D1 0%, #0774a4 100%)',
                                    boxShadow: '0 6px 20px rgba(9,90,125,0.5), 0 2px 6px rgba(9,90,125,0.3)'
                                }}
                            >
                                <span className="relative z-10 flex items-center justify-center gap-2">
                                    Create Your Vault
                                    <ArrowRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
                                </span>
                            </a>
                            <button onClick={(e) => { e.preventDefault(); document.getElementById('mobile-app')?.scrollIntoView({ behavior: 'smooth' }); }} className="px-6 py-3 sm:px-8 sm:py-4 bg-white hover:bg-slate-50 border border-slate-200 text-slate-700 font-bold text-base sm:text-lg rounded-xl transition-all flex items-center justify-center shadow-sm w-full sm:w-auto">
                                See How It Works
                            </button>
                        </motion.div>
                    </motion.div>
                </motion.div>
            </section>



            {/* ── NEW GRADIENT DIVIDER ── */}
            <div
                className="w-full h-32 pointer-events-none relative z-0"
                style={{
                    background: 'linear-gradient(to bottom, transparent, rgba(20, 184, 166, 0.06), rgba(34, 211, 238, 0.10), rgba(20, 184, 166, 0.06), transparent)'
                }}
            />

            {/* THE CRITICAL PROBLEM - LIGHT BENTO */}
            <section className="py-12 px-6 sm:px-12 lg:px-20 xl:px-32 relative z-10 w-full mb-10 overflow-hidden">

                <div className="w-full mx-auto">
                    <motion.div
                        initial="hidden"
                        whileInView="visible"
                        viewport={{ once: true, margin: "-100px" }}
                        variants={fadeInUp}
                        className="bg-white border border-[#E6FCFA] rounded-[2.5rem] p-8 sm:p-14 lg:p-20 relative overflow-hidden flex flex-col lg:flex-row items-center justify-start gap-12 lg:gap-24 shadow-2xl shadow-[#0AE5D1]/5 group text-left w-full"
                    >
                        <div className="absolute top-0 right-0 w-[500px] h-[500px] bg-[#E6FCFA] rounded-full blur-[100px] pointer-events-none group-hover:bg-[#0AE5D1]/10 transition-colors duration-1000" />

                        <div className="flex-shrink-0 relative z-10 lg:pr-10">
                            <HourglassLoader />
                        </div>

                        <div className="relative z-10 flex-1 w-full text-left">
                            <h2 className="text-3xl sm:text-4xl lg:text-5xl xl:text-[3.25rem] font-extrabold text-[#0B1525] mb-5 leading-tight tracking-tight">
                                Medical Errors Cause <br className="hidden md:block" />
                                <span className="text-[#0AE5D1]">5.2 Million Deaths</span> Annually
                            </h2>
                            <p className="text-lg md:text-xl lg:text-[1.35rem] text-slate-500 font-medium max-w-[45rem] leading-relaxed">
                                Missing information during emergencies is often fatal. Delayed medical records cost lives.
                            </p>
                        </div>
                    </motion.div>
                </div>
            </section>

            {/* ── NEW GRADIENT DIVIDER ── */}
            <div
                className="w-full h-32 pointer-events-none relative z-0"
                style={{
                    background: 'linear-gradient(to bottom, transparent, rgba(20, 184, 166, 0.06), rgba(34, 211, 238, 0.10), rgba(20, 184, 166, 0.06), transparent)'
                }}
            />

            {/* A LIFE-SAVING STORY - LIGHT BENTO GRID */}
            <section id="story" className="py-12 px-6 sm:px-12 xl:px-24 relative z-10">
                <div className="max-w-6xl mx-auto">
                    <div className="flex flex-col md:flex-row items-center justify-center gap-6 md:gap-12 mb-16 text-center md:text-left">
                        {/* Heart beats on the left */}
                        <div className="flex-shrink-0 scale-[0.85] md:scale-110 -mb-4 md:mb-0">
                            <PumpingHeart />
                        </div>
                        {/* Heading on the right */}
                        <div>
                            <motion.h2
                                initial="hidden"
                                whileInView="visible"
                                viewport={{ once: true }}
                                variants={fadeInUp}
                                className="text-4xl md:text-5xl font-extrabold text-slate-900 mb-4 tracking-tight"
                            >
                                A Life-Saving Story
                            </motion.h2>
                            <motion.p
                                initial="hidden"
                                whileInView="visible"
                                viewport={{ once: true }}
                                variants={fadeInUp}
                                className="text-xl text-slate-500 font-medium max-w-2xl"
                            >
                                The difference between life and death
                            </motion.p>
                        </div>
                    </div>

                    {/* Timeline Bento Structure */}
                    <div className="grid lg:grid-cols-12 gap-5">

                        {/* Main Protocol Column */}
                        <motion.div
                            initial={{ opacity: 0, y: 20 }}
                            whileInView={{ opacity: 1, y: 0 }}
                            viewport={{ once: true }}
                            className="lg:col-span-7 xl:col-span-8 glass-panel p-8 md:p-10 relative overflow-hidden flex flex-col justify-center"
                        >
                            <div className="w-14 h-14 rounded-2xl bg-white flex items-center justify-center mb-6 border border-white shadow-sm">
                                <ShieldCheck className="w-7 h-7 text-[#0AE5D1]" />
                            </div>

                            <h3 className="text-3xl lg:text-4xl font-extrabold text-slate-900 mb-4 tracking-tight">MedBro Emergency Protocol</h3>
                            <p className="text-lg text-slate-600 mb-10 leading-relaxed font-medium">
                                When you can't speak for yourself, MedBro speaks for you. Our secure protocol ensures instant, verified access for emergency responders.
                            </p>

                            <div className="grid xl:grid-cols-3 gap-4">
                                <div className="bg-white border border-slate-100 p-5 rounded-2xl hover:shadow-md transition-shadow group shadow-sm relative">
                                    <ScanFace className="w-7 h-7 text-[#0AE5D1] mb-4 group-hover:scale-110 transition-transform" />
                                    <h4 className="text-lg font-bold text-slate-900 mb-2 tracking-tight">Face ID Access</h4>
                                    <p className="text-slate-500 text-sm font-medium leading-relaxed">Hospitals identify you via secure Face ID (requires approval).</p>
                                </div>
                                <div className="bg-white border border-slate-100 p-5 rounded-2xl hover:shadow-md transition-shadow group shadow-sm relative">
                                    <FileHeart className="w-7 h-7 text-[#0AE5D1] mb-4 group-hover:scale-110 transition-transform" />
                                    <h4 className="text-lg font-bold text-slate-900 mb-2 tracking-tight">Critical Data</h4>
                                    <p className="text-slate-500 text-sm font-medium leading-relaxed">Allergies, Meds, Blood Type — vitals that save lives.</p>
                                </div>
                                <div className="bg-white border border-slate-100 p-5 rounded-2xl hover:shadow-md transition-shadow group shadow-sm relative">
                                    <Users className="w-7 h-7 text-[#0AE5D1] mb-4 group-hover:scale-110 transition-transform" />
                                    <h4 className="text-lg font-bold text-slate-900 mb-2 tracking-tight">Family Alert</h4>
                                    <p className="text-slate-500 text-sm font-medium leading-relaxed">Nominees are instantly alerted with your GPS location.</p>
                                </div>
                            </div>
                        </motion.div>

                        {/* Right Interactive Stack */}
                        <div className="lg:col-span-5 xl:col-span-4 flex flex-col gap-5">
                            <motion.div
                                initial={{ opacity: 0, x: 20 }}
                                whileInView={{ opacity: 1, x: 0 }}
                                viewport={{ once: true }}
                                className="bg-white border border-slate-200 rounded-[1.5rem] p-6 shadow-sm hover:shadow-md transition-shadow"
                            >
                                <div className="flex items-start gap-4">
                                    <div className="w-12 h-12 rounded-xl bg-red-50 flex items-center justify-center flex-shrink-0 text-red-500">
                                        <Clock className="w-6 h-6" />
                                    </div>
                                    <div>
                                        <h4 className="text-xl font-bold text-slate-900 mb-2 tracking-tight">The Golden Hour</h4>
                                        <p className="text-slate-500 text-sm leading-relaxed font-medium">
                                            The Golden Hour refers to the critical first<strong className="text-slate-700">60 minutes</strong> after a severe injury or medical crisis
                                        </p>
                                    </div>
                                </div>
                            </motion.div>

                            <motion.div
                                initial={{ opacity: 0, x: 20 }}
                                whileInView={{ opacity: 1, x: 0 }}
                                viewport={{ once: true }}
                                transition={{ delay: 0.1 }}
                                className="bg-white border border-slate-200 rounded-[1.5rem] p-6 shadow-sm hover:shadow-md transition-shadow"
                            >
                                <div className="flex items-start gap-4">
                                    <div className="w-12 h-12 rounded-xl bg-[#E6FCFA] flex items-center justify-center flex-shrink-0 text-[#0AE5D1]">
                                        <Lock className="w-6 h-6" />
                                    </div>
                                    <div>
                                        <h4 className="text-xl font-bold text-slate-900 mb-2 tracking-tight">Medbro Impact</h4>
                                        <p className="text-slate-500 text-sm leading-relaxed font-medium">
                                            In the golden hour, every second matters. MedBro ensures that a patient's medical history is available when doctors need it most—helping save time, improve decisions, and potentially save lives."
                                        </p>
                                    </div>
                                </div>
                            </motion.div>

                            <a href="https://web.medbro.life" className="rounded-[1.5rem] p-6 sm:p-8 flex items-center justify-between group shadow-[0_10px_30px_rgba(10,229,209,0.3)] hover:-translate-y-1 transition-all flex-1 cursor-pointer" style={{ background: 'linear-gradient(to right, #0AE5D1 0%, #0774a4 100%)' }}>
                                <div>
                                    <h4 className="text-2xl font-bold text-white mb-2 tracking-tight drop-shadow-sm">Create Your Vault</h4>
                                    <p className="text-teal-50 font-medium text-sm">Takes less than 2 minutes</p>
                                </div>
                                <div className="w-12 h-12 rounded-full bg-white/20 flex items-center justify-center flex-shrink-0 text-white group-hover:translate-x-1 transition-transform backdrop-blur-sm">
                                    <ArrowRight className="w-6 h-6" />
                                </div>
                            </a>
                        </div>
                    </div>
                </div>
            </section>



            {/* 3 STEPS GRID */}
            <section className="py-16 px-6 sm:px-12 xl:px-24 relative z-10 overflow-hidden bg-white">
                {/* OGL Particles fills the full section */}
                <div style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', zIndex: 0, pointerEvents: 'none' }}>
                    <Particles
                        particleCount={480}
                        particleSpread={10}
                        speed={0.1}
                        particleColors={["#077ba7", "#09c8c6", "#0895b1"]}
                        moveParticlesOnHover={true}
                        particleHoverFactor={1}
                        alphaParticles={false}
                        particleBaseSize={100}
                        sizeRandomness={1}
                        cameraDistance={20}
                        disableRotation={false}
                        pixelRatio={1}
                    />
                </div>

                <div className="max-w-6xl mx-auto relative z-10">
                    <div className="text-center mb-16">
                        <h2 className="text-4xl md:text-5xl font-extrabold text-slate-900 mb-4 tracking-tight">Get Protected in 3 Steps</h2>
                        <p className="text-xl text-slate-500 font-medium">Setup takes 5 minutes. Could save your life.</p>
                    </div>

                    <div className="grid md:grid-cols-3 gap-6">
                        {[
                            { step: "01", icon: FileCheck, title: "Upload Records", desc: "Add your medical history once. X-rays, prescriptions, lab results—all in one place." },
                            { step: "02", icon: Lock, title: "Encrypt Everything", desc: "Highly secured 256-bit encryption. Only you control access. We can't see your data." },
                            { step: "03", icon: QrCode, title: "Face ID Emergency", desc: "Hospitals verify you via secure facial recognition. Doctors get instant access to vital data." }
                        ].map((item, i) => (
                            <motion.div
                                key={i}
                                initial={{ opacity: 0, y: 20 }}
                                whileInView={{ opacity: 1, y: 0 }}
                                viewport={{ once: true }}
                                transition={{ delay: i * 0.1 }}
                                className="bg-transparent backdrop-blur-[3px] border-[1.5px] border-white shadow-[0_20px_50px_rgba(8,112,184,0.15),inset_0_0_20px_10px_rgba(255,255,255,0.6)] rounded-[2.5rem] p-8 relative group hover:-translate-y-1 transition-all duration-300 hover:shadow-[0_30px_60px_rgba(8,112,184,0.25),inset_0_0_20px_10px_rgba(255,255,255,0.8)]"
                            >
                                <div className="text-6xl font-black text-slate-100 absolute top-6 right-6 font-mono tracking-tighter">
                                    {item.step}
                                </div>
                                <div className="w-16 h-16 rounded-2xl bg-[#E6FCFA] flex items-center justify-center mb-8 border border-[#0AE5D1]/20 group-hover:scale-105 group-hover:rotate-3 transition-all duration-500 text-[#0AE5D1]">
                                    <item.icon className="w-8 h-8" />
                                </div>
                                <h3 className="text-2xl font-bold text-slate-900 mb-3 relative z-10 tracking-tight">{item.title}</h3>
                                <p className="text-slate-500 leading-relaxed text-base font-medium relative z-10">{item.desc}</p>
                            </motion.div>
                        ))}
                    </div>
                </div>
            </section>

            {/* ── ACCESS PORTAL - BENTO GRID ── */}
            <section id="access" className="py-24 px-6 sm:px-12 xl:px-24 relative z-10 bg-slate-50">
                <div className="max-w-6xl mx-auto">
                    <div className="text-center mb-16">
                        <h2 className="text-4xl md:text-5xl font-extrabold text-slate-900 mb-4 tracking-tight">Access Your Portal</h2>
                        <p className="text-xl text-slate-500 font-medium">Choose your pathway to the MedBro ecosystem.</p>
                    </div>

                    <div className="grid md:grid-cols-2 gap-8">
                        {/* Patient Portal Card */}
                        <motion.div
                            initial={{ opacity: 0, x: -20 }}
                            whileInView={{ opacity: 1, x: 0 }}
                            viewport={{ once: true }}
                            className="group relative bg-white border border-slate-200 rounded-[2.5rem] p-10 overflow-hidden shadow-sm hover:shadow-2xl hover:shadow-[#0AE5D1]/10 transition-all duration-500 cursor-pointer"
                            onClick={() => window.location.href = "https://web.medbro.life"}
                        >
                            <div className="absolute top-0 right-0 w-64 h-64 bg-[#0AE5D1]/5 rounded-full blur-[60px] -mr-32 -mt-32 group-hover:bg-[#0AE5D1]/10 transition-colors" />

                            <div className="relative z-10">
                                <div className="w-16 h-16 rounded-2xl bg-[#E6FCFA] flex items-center justify-center mb-8 text-[#0AE5D1] group-hover:scale-110 transition-transform">
                                    <ShieldCheck className="w-8 h-8" />
                                </div>
                                <h3 className="text-3xl font-bold text-slate-900 mb-4 tracking-tight">Patient Portal</h3>
                                <p className="text-lg text-slate-500 mb-8 font-medium leading-relaxed">
                                    Access your secure medical vault, manage records, and update your emergency profile.
                                </p>
                                <div className="flex items-center gap-2 text-[#0AE5D1] font-bold text-lg">
                                    Login to Vault <ArrowRight className="w-5 h-5 group-hover:translate-x-2 transition-transform" />
                                </div>
                            </div>
                        </motion.div>

                        {/* Hospital Portal Card */}
                        <motion.div
                            initial={{ opacity: 0, x: 20 }}
                            whileInView={{ opacity: 1, x: 0 }}
                            viewport={{ once: true }}
                            className="group relative bg-slate-900 border border-slate-800 rounded-[2.5rem] p-10 overflow-hidden shadow-2xl transition-all duration-500 cursor-pointer"
                            onClick={() => window.location.href = "https://hospital.medbro.life"}
                        >
                            <div className="absolute bottom-0 right-0 w-64 h-64 bg-[#0AE5D1]/10 rounded-full blur-[80px] -mr-32 -mb-32 group-hover:bg-[#0AE5D1]/20 transition-colors" />

                            <div className="relative z-10">
                                <div className="w-16 h-16 rounded-2xl bg-white/10 flex items-center justify-center mb-8 text-[#0AE5D1] group-hover:scale-110 transition-transform backdrop-blur-sm">
                                    <Activity className="w-8 h-8" />
                                </div>
                                <h3 className="text-3xl font-bold text-white mb-4 tracking-tight">Hospital Portal</h3>
                                <p className="text-lg text-slate-400 mb-8 font-medium leading-relaxed">
                                    Verified healthcare providers can access emergency patient data and manage institution profiles.
                                </p>
                                <div className="flex items-center gap-2 text-[#0AE5D1] font-bold text-lg">
                                    Provider Login <ArrowRight className="w-5 h-5 group-hover:translate-x-2 transition-transform" />
                                </div>
                            </div>
                        </motion.div>
                    </div>
                </div>
            </section>



            {/* MOBILE KEY - LIGHT OUT */}
            <section id="mobile-app" className="py-1 sm:py-20 px-6 sm:px-12 lg:px-20 xl:px-32 relative z-10 overflow-hidden min-h-screen flex items-center justify-center bg-white">
                {/* OGL Particles extended to this section */}
                <div style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', zIndex: 0, pointerEvents: 'none' }}>
                    <Particles
                        particleCount={480}
                        particleSpread={10}
                        speed={0.1}
                        particleColors={["#077ba7", "#09c8c6", "#0895b1"]}
                        moveParticlesOnHover={true}
                        particleHoverFactor={1}
                        alphaParticles={false}
                        particleBaseSize={100}
                        sizeRandomness={1}
                        cameraDistance={20}
                        disableRotation={false}
                        pixelRatio={1}
                    />
                </div>

                <div className="max-w-7xl w-[95%] relative z-10 bg-transparent backdrop-blur-[3px] border-[1.5px] border-white shadow-[0_20px_50px_rgba(8,112,184,0.15),inset_0_0_20px_10px_rgba(255,255,255,0.6)] rounded-[2.5rem] sm:rounded-[3rem] px-3 py-0 sm:p-12 lg:p-16">
                    <div className="flex flex-col lg:flex-row items-center gap-1 lg:gap-20">

                        {/* Floating glass phone UI */}
                        <div className="relative flex justify-center pb-0 lg:pb-0 w-full lg:w-[45%]">
                            <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-full h-[120%] bg-[#0AE5D1]/10 rounded-full blur-[80px] pointer-events-none" />
                            <div className="relative z-10 scale-[0.85] sm:scale-100 drop-shadow-2xl">
                                <MobileVaultScene />
                            </div>
                        </div>

                        {/* Copy details */}
                        <div className="w-full lg:w-[55%]">
                            <motion.div
                                initial="hidden"
                                whileInView="visible"
                                viewport={{ once: true }}
                                variants={staggerContainer}
                            >
                                <motion.h2 variants={fadeInUp} className="text-[2rem] sm:text-4xl md:text-5xl font-extrabold text-slate-900 mb-4 sm:mb-6 leading-[1.1] sm:leading-tight tracking-tight">
                                    Your Vault Key <br />
                                    <span className="text-[#0AE5D1]">
                                        Lives in Your Pocket.
                                    </span>
                                </motion.h2>

                                <motion.div variants={fadeInUp} className="bg-slate-50/50 border border-slate-200 p-5 sm:p-6 rounded-2xl sm:rounded-3xl mb-6 sm:mb-8">
                                    <div className="flex items-start gap-3 sm:gap-4">
                                        <div className="p-2.5 sm:p-3 bg-white rounded-xl text-[#0AE5D1] shadow-sm border border-slate-100 flex-shrink-0">
                                            <ShieldCheck className="w-6 h-6" />
                                        </div>
                                        <div>
                                            <h4 className="font-bold text-lg sm:text-xl text-slate-900 mb-1.5 sm:mb-2">Create Your Account</h4>
                                            <p className="text-slate-500 text-sm sm:text-base leading-relaxed font-medium">
                                                MedBro is available across all platforms. Create your secure vault instantly on web or mobile.
                                            </p>
                                        </div>
                                    </div>
                                </motion.div>

                                <motion.p variants={fadeInUp} className="text-base sm:text-lg text-slate-600 mb-8 sm:mb-10 max-w-lg leading-relaxed font-medium">
                                    Access your records anywhere, anytime. Securely encrypted, strictly private, and always available when it matters most.
                                </motion.p>

                                <motion.div variants={fadeInUp} className="flex flex-col sm:flex-row gap-3 sm:gap-4">
                                    <button
                                        className="w-full sm:w-auto group relative px-6 py-3.5 sm:px-8 sm:py-4 text-white font-bold text-base sm:text-lg rounded-xl overflow-hidden hover:-translate-y-0.5 transition-all flex items-center justify-center gap-2"
                                        style={{
                                            background: 'linear-gradient(to right, #0AE5D1 0%, #0774a4 100%)',
                                            boxShadow: '0 6px 20px rgba(9,90,125,0.5), 0 2px 6px rgba(9,90,125,0.3)'
                                        }}
                                    >
                                        <Download className="w-5 h-5 group-hover:-translate-y-1 transition-transform" />
                                        Download App
                                    </button>
                                    <a
                                        href="https://web.medbro.life"
                                        className="w-full sm:w-auto px-6 py-3.5 sm:px-8 sm:py-4 bg-white border border-slate-200 text-slate-700 hover:border-[#0AE5D1]/50 text-base sm:text-lg font-bold rounded-xl transition-colors flex items-center justify-center gap-2 shadow-sm"
                                    >
                                        Patient Portal
                                    </a>
                                </motion.div>

                                <motion.div variants={fadeInUp} className="mt-8 sm:mt-12 pt-6 border-t border-slate-200 flex items-center gap-3 text-slate-500 font-semibold text-xs sm:text-sm">
                                    <div className="w-8 h-8 sm:w-10 sm:h-10 rounded-full border-2 border-[#0AE5D1] flex items-center justify-center bg-white shadow-sm flex-shrink-0">
                                        <div className="w-2 h-2 sm:w-3 sm:h-3 bg-[#0AE5D1] rounded-full animate-pulse shadow-[0_0_8px_#0AE5D1]" />
                                    </div>
                                    <p>Built with care. Backed by purpose.</p>
                                </motion.div>

                            </motion.div>
                        </div>
                    </div>
                </div>
            </section>

        </main>
    );

}
