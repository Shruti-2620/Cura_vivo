'use client';
import { motion } from 'framer-motion';
import { Heart } from 'lucide-react';

export default function PumpingHeart() {
    return (
        <div className="relative flex items-center justify-center w-full py-8">
            <motion.div
                className="absolute w-32 h-32 bg-red-500/20 rounded-full blur-2xl z-0"
                animate={{ scale: [1, 1.5, 1], opacity: [0.5, 0.2, 0.5] }}
                transition={{ repeat: Infinity, duration: 1.5, ease: "easeInOut" }}
            />
            <motion.div
                className="absolute w-20 h-20 border-2 border-red-500/40 rounded-full z-0"
                animate={{ scale: [1, 2.5], opacity: [1, 0] }}
                transition={{ repeat: Infinity, duration: 1.5, ease: "easeOut" }}
            />
            <motion.div
                className="relative z-10 text-red-500 drop-shadow-[0_0_20px_rgba(239,68,68,0.8)]"
                animate={{ scale: [1, 1.25, 1] }}
                transition={{ repeat: Infinity, duration: 1.5, ease: "easeInOut" }}
            >
                <Heart className="w-16 h-16 fill-red-500" />
            </motion.div>
        </div>
    );
}
