'use client'
import Link from 'next/link';
import { motion } from 'framer-motion';
import { ShieldCheck, ArrowLeft, User, Activity } from 'lucide-react';
import Image from 'next/image';

export default function NotFound() {
  return (
    <div className="min-h-screen bg-slate-50 flex flex-col relative overflow-hidden font-sans">
      {/* Background gradients */}
      <div className="absolute top-[-10%] left-[-10%] w-[40%] h-[40%] bg-[#0AE5D1]/20 blur-[120px] rounded-full mix-blend-multiply pointer-events-none" />
      <div className="absolute bottom-[-10%] right-[-10%] w-[50%] h-[50%] bg-[#0870b8]/10 blur-[120px] rounded-full mix-blend-multiply pointer-events-none" />
      
      {/* Navbar minimal */}
      <header className="absolute top-0 left-0 right-0 z-50 p-6 sm:p-12">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <Link href="/" className="flex items-center gap-3 group">
            <div className="w-10 h-10 bg-white rounded-xl shadow-sm border border-slate-200 flex items-center justify-center group-hover:scale-105 transition-transform">
               <Image src="/icon-only.png" alt="MedBro" width={24} height={24} className="object-contain" />
            </div>
            <span className="font-extrabold text-xl tracking-tight text-slate-900">MedBro</span>
          </Link>
          <button onClick={() => window.history.back()} className="flex items-center gap-2 text-sm font-bold text-slate-500 hover:text-[#0AE5D1] transition-colors">
            <ArrowLeft className="w-4 h-4" />
            Back
          </button>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-grow flex flex-col items-center justify-center relative z-10 px-6">
        <motion.div 
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, ease: "easeOut" }}
          className="text-center"
        >
          {/* Big 404 Text */}
          <div className="relative inline-block mb-6">
            <h1 className="text-[8rem] sm:text-[12rem] lg:text-[15rem] font-black leading-none tracking-tighter text-transparent bg-clip-text bg-gradient-to-br from-slate-900 via-slate-700 to-slate-400 select-none">
              404
            </h1>
            <motion.div 
              initial={{ scale: 0, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              transition={{ delay: 0.4, type: "spring", stiffness: 200, damping: 20 }}
              className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-full h-full flex items-center justify-center mix-blend-overlay opacity-30 pointer-events-none"
            >
              <div className="w-[110%] h-[20%] bg-[#0AE5D1] -rotate-6 blur-md" />
            </motion.div>
          </div>

          <h2 className="text-3xl sm:text-4xl font-extrabold text-slate-900 mb-4 tracking-tight">
            Lost in the Vault
          </h2>
          <p className="text-lg sm:text-xl text-slate-500 max-w-lg mx-auto mb-10 font-medium leading-relaxed">
            The vital record or page you're searching for doesn't exist, has been moved, or requires higher clearance.
          </p>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
            <a 
              href="https://web.medbro.life" 
              className="group flex items-center gap-2 bg-slate-900 text-white px-8 py-4 rounded-xl font-bold text-base hover:bg-slate-800 transition-all hover:shadow-xl hover:-translate-y-1 w-full sm:w-auto justify-center"
            >
              <User className="w-5 h-5 group-hover:scale-110 transition-transform" />
              Go to Patient Portal
            </a>
            <a 
              href="https://hospital.medbro.life"
              className="group flex items-center gap-2 bg-white text-slate-700 border border-slate-200 px-8 py-4 rounded-xl font-bold text-base hover:bg-slate-50 hover:border-slate-300 transition-all w-full sm:w-auto justify-center shadow-sm hover:-translate-y-1"
            >
              <Activity className="w-5 h-5 group-hover:scale-110 transition-transform" />
              Go to Hospital Portal
            </a>
          </div>
        </motion.div>
      </main>
    </div>
  );
}