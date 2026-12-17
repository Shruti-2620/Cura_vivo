import { motion } from 'framer-motion';
import { Fingerprint, HeartPulse, Activity, Lock, Smartphone, ShieldCheck } from 'lucide-react';

export default function MobileVaultScene() {
    return (
        <div className="w-full h-full min-h-[470px] sm:min-h-[600px] flex items-center justify-center relative perspective-[1200px] pointer-events-none py-0 sm:py-10 scale-[0.85] sm:scale-100">
            <div className="relative w-[280px] h-[580px]">
            {/* SECURITY TAGS AROUND THE PHONE */}

            <motion.div
                className="absolute top-8 right-[65%] sm:right-[82%] z-30 bg-white rounded-2xl p-3 shadow-xl border border-slate-100 flex items-center gap-3 w-max pointer-events-none scale-75 sm:scale-100 origin-right"
                initial={{ opacity: 0, x: -20 }}
                animate={{
                    opacity: 1,
                    x: 0
                }}
                transition={{
                    duration: 0.8
                }}
            >
                <div className="w-10 h-10 rounded-xl bg-blue-500 flex items-center justify-center text-white shadow-lg shadow-blue-500/30">
                    <Lock className="w-5 h-5" />
                </div>
                <div className="flex flex-col">
                    <span className="text-[9px] uppercase font-black tracking-widest text-slate-400 leading-none mb-1">Secure</span>
                    <span className="text-slate-900 font-bold text-sm tracking-tight">End-to-End Encrypted</span>
                </div>
            </motion.div>

            {/* 2. Device Bound Key (Bottom Left) */}
            <motion.div
                className="absolute bottom-16 right-[65%] sm:right-[82%] z-30 bg-white rounded-2xl p-3 shadow-xl border border-slate-100 flex items-center gap-3 w-max pointer-events-none scale-75 sm:scale-100 origin-right"
                initial={{ opacity: 0, x: -20 }}
                animate={{
                    opacity: 1,
                    x: 0
                }}
                transition={{
                    duration: 0.8,
                    delay: 0.2
                }}
            >
                <div className="w-10 h-10 rounded-xl bg-rose-500 flex items-center justify-center text-white shadow-lg shadow-rose-500/30">
                    <Smartphone className="w-5 h-5" />
                </div>
                <div className="flex flex-col">
                    <span className="text-[9px] uppercase font-black tracking-widest text-slate-400 leading-none mb-1">Secure</span>
                    <span className="text-slate-900 font-bold text-sm tracking-tight">Device Bound Key</span>
                </div>
            </motion.div>

            {/* 3. App only Access (Middle Right) */}
            <motion.div
                className="absolute top-1/2 -translate-y-1/2 left-[65%] sm:left-[82%] z-30 bg-white rounded-2xl p-3 shadow-xl border border-slate-100 flex items-center gap-3 w-max pointer-events-none scale-75 sm:scale-100 origin-left"
                initial={{ opacity: 0, x: 20 }}
                animate={{
                    opacity: 1,
                    x: 0
                }}
                transition={{
                    duration: 0.8,
                    delay: 0.4
                }}
            >
                <div className="w-10 h-10 rounded-xl bg-[#0AE5D1] flex items-center justify-center text-white shadow-lg shadow-[#0AE5D1]/30">
                    <ShieldCheck className="w-5 h-5" />
                </div>
                <div className="flex flex-col">
                    <span className="text-[9px] uppercase font-black tracking-widest text-slate-400 leading-none mb-1">Secure</span>
                    <span className="text-slate-900 font-bold text-sm tracking-tight">App only Access</span>
                </div>
            </motion.div>

            {/* Phone Container Object */}
            <div
                className="absolute inset-0 rounded-[3rem] bg-slate-900 border-[8px] border-slate-800 shadow-2xl overflow-hidden shadow-[#0AE5D1]/20 flex flex-col pointer-events-auto z-20"
            >
                <div className="absolute inset-0 bg-gradient-to-br from-[#0AE5D1]/5 to-transparent pointer-events-none z-0" />

                {/* Dynamic Notch */}
                <div className="absolute top-0 left-1/2 -translate-x-1/2 w-32 h-7 bg-black rounded-b-[1.2rem] z-20 flex items-center justify-center">
                    <div className="w-2 h-2 rounded-full bg-slate-800 ml-auto mr-4" />
                </div>

                {/* Screen Presentation */}
                <div className="relative flex-1 w-full bg-slate-900 flex flex-col pt-16 px-5 pb-8 overflow-hidden z-10">

                    {/* Live Vitals Dashboard Header */}
                    <motion.div
                        className="flex items-center justify-between w-full bg-white/5 border border-white/10 rounded-2xl p-4 backdrop-blur-md shadow-lg"
                        animate={{ y: [0, -4, 0] }}
                        transition={{ repeat: Infinity, duration: 4, ease: "easeInOut" }}
                    >
                        <div className="flex items-center gap-3">
                            <div className="relative">
                                <motion.div
                                    className="absolute inset-0 bg-red-500 rounded-full blur-md"
                                    animate={{ opacity: [0.3, 0.9, 0.3], scale: [1, 1.3, 1] }}
                                    transition={{ repeat: Infinity, duration: 0.8, ease: "easeInOut" }}
                                />
                                <HeartPulse className="w-6 h-6 text-red-500 relative z-10" />
                            </div>
                            <div className="flex flex-col">
                                <span className="text-white/50 text-[10px] uppercase font-bold tracking-widest leading-none">Vitals</span>
                                <div className="text-white font-black text-xl flex items-baseline gap-1 mt-1 leading-none">
                                    95 <span className="text-xs text-white/50 font-medium">BPM</span>
                                </div>
                            </div>
                        </div>
                        <Activity className="w-8 h-8 text-[#0AE5D1] opacity-70" />
                    </motion.div>

                    {/* Logo/Vault Branding Mid-Section */}
                    <div className="flex-1 flex flex-col items-center justify-center gap-5 my-8">
                        <div className="relative">
                            <motion.div
                                className="absolute inset-0 bg-[#0AE5D1]/20 rounded-full blur-xl"
                                animate={{ scale: [1, 1.2, 1], opacity: [0.2, 0.4, 0.2] }}
                                transition={{ repeat: Infinity, duration: 3 }}
                            />
                            <div className="w-24 h-24 rounded-full bg-slate-800 border-2 border-[#0AE5D1] flex items-center justify-center relative z-10 shadow-[0_0_30px_rgba(10,229,209,0.2)]">
                                <img src="/icon-only.png" alt="Logo" className="w-12 h-12 object-contain rounded-[10px] brightness-125" />
                            </div>
                        </div>
                        <div className="text-center">
                            <h3 className="text-white font-extrabold text-2xl tracking-tight mb-1">Secure Vault</h3>
                            <p className="text-white/50 text-sm font-medium">Awaiting biometric verification</p>
                        </div>
                    </div>

                    {/* Glowing Fingerprint Area */}
                    <div className="mt-auto flex flex-col items-center justify-center relative pt-4">
                        {/* Biometric Rings & Scanner properly grouped */}
                        <div className="relative w-[72px] h-[72px] flex items-center justify-center">
                            <motion.div
                                className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-28 h-28 bg-[#0AE5D1]/10 rounded-full blur-xl z-0"
                                animate={{ scale: [1, 1.4, 1], opacity: [0.4, 0.8, 0.4] }}
                                transition={{ repeat: Infinity, duration: 2, ease: "easeInOut" }}
                            />
                            <motion.div
                                className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-20 h-20 border border-[#0AE5D1]/40 rounded-full z-0"
                                animate={{ scale: [1, 2], opacity: [1, 0] }}
                                transition={{ repeat: Infinity, duration: 2, ease: "easeOut" }}
                            />

                            <motion.button
                                className="relative z-10 w-full h-full rounded-full bg-slate-800 shadow-[0_0_25px_rgba(10,229,209,0.3)] border-2 border-[#0AE5D1]/50 flex items-center justify-center overflow-hidden"
                                whileHover={{ scale: 1.05 }}
                                whileTap={{ scale: 0.95 }}
                            >
                                <Fingerprint className="w-10 h-10 text-[#0AE5D1]/50 relative z-0" />
                                {/* Scanning Light Line */}
                                <motion.div
                                    className="absolute top-0 left-0 w-full h-[2px] bg-[#0AE5D1] shadow-[0_0_15px_#0AE5D1] z-10"
                                    animate={{ y: [0, 72, 0] }}
                                    transition={{ repeat: Infinity, duration: 2, ease: "linear" }}
                                />
                            </motion.button>
                        </div>

                        <span className="text-[#0AE5D1]/80 text-[10px] font-bold uppercase tracking-[0.2em] mt-6">
                            Scan ID to Unlock
                        </span>
                    </div>
                </div>
            </div>
            </div>
        </div>
    );
}
