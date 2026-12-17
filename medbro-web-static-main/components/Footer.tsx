'use client';

import React from 'react';
import { Instagram, Linkedin, Facebook, Twitter } from 'lucide-react';

export default function Footer() {
    return (
        <footer className="bg-slate-50 border-t border-slate-200 pt-16 pb-8 px-6 sm:px-12 xl:px-24">
            <div className="max-w-6xl mx-auto grid grid-cols-2 md:grid-cols-4 gap-8 mb-12">
                <div className="col-span-2 md:col-span-1 pr-6">
                    <div className="flex items-center gap-3 mb-4">
                        <img src="/medbro-logo-v2.png" alt="MedBro" className="w-10 h-10 object-cover rounded-xl shadow-sm border border-[#0AE5D1]/20 bg-white" />
                        <span className="font-extrabold text-2xl tracking-tight text-slate-900">MedBro</span>
                    </div>
                    <p className="text-sm text-slate-500 leading-relaxed font-medium">
                        Your medical records, encrypted and accessible anywhere.
                    </p>
                </div>
                <div>
                    <h4 className="font-bold text-slate-900 text-base mb-4 tracking-tight">Product</h4>
                    <ul className="space-y-3 text-slate-500 text-sm font-medium">
                        <li><a href="https://web.medbro.life" className="hover:text-[#0AE5D1] transition-colors">Patient Vault</a></li>
                        <li><a href={process.env.NEXT_PUBLIC_HOSPITAL_URL || '#'} className="hover:text-[#0AE5D1] transition-colors">Hospital Portal</a></li>
                        <li><a href="/founders" className="hover:text-[#0AE5D1] transition-colors">See Our Founders</a></li>
                    </ul>
                </div>
                <div>
                    <h4 className="font-bold text-slate-900 text-base mb-4 tracking-tight">Legal</h4>
                    <ul className="space-y-3 text-slate-500 text-sm font-medium">
                        <li><a href="/privacy" className="hover:text-[#0AE5D1] transition-colors">Privacy Policy</a></li>
                        <li><a href="/tos" className="hover:text-[#0AE5D1] transition-colors">Terms of Service</a></li>
                    </ul>
                </div>
                <div>
                    <h4 className="font-bold text-slate-900 text-base mb-4 tracking-tight">Contact</h4>
                    <ul className="space-y-3 text-slate-500 text-sm font-medium">
                        <li><a href="/support" className="hover:text-[#0AE5D1] transition-colors">Support Page</a></li>
                        <li><a href="/faq" className="hover:text-[#0AE5D1] transition-colors">FAQ</a></li>
                        <li><a href="/contact" className="hover:text-[#0AE5D1] transition-colors">Contact Us</a></li>
                    </ul>
                </div>
            </div>
            <div className="max-w-6xl mx-auto border-t border-slate-200 pt-8 flex flex-col md:flex-row justify-between items-center gap-4 text-slate-400 text-sm font-semibold">
                <div className="text-center md:text-left">
                    &copy; 2026 MedBro Inc. All rights reserved.
                </div>
                <div className="flex items-center gap-5">
                    <a href="https://www.instagram.com/medbro.life/" target="_blank" rel="noopener noreferrer" className="hover:text-[#0AE5D1] transition-colors" aria-label="Instagram">
                        <Instagram className="w-5 h-5" />
                    </a>
                    <a href="https://www.linkedin.com/company/medbro-life" target="_blank" rel="noopener noreferrer" className="hover:text-[#0AE5D1] transition-colors" aria-label="LinkedIn">
                        <Linkedin className="w-5 h-5" />
                    </a>
                    <a href="#" target="_blank" rel="noopener noreferrer" className="hover:text-[#0AE5D1] transition-colors" aria-label="Facebook">
                        <Facebook className="w-5 h-5" />
                    </a>
                    <a href="#" target="_blank" rel="noopener noreferrer" className="hover:text-[#0AE5D1] transition-colors" aria-label="X (Twitter)">
                        <Twitter className="w-5 h-5" />
                    </a>
                </div>
            </div>
        </footer>
    );
}
