'use client'
import Image from "next/image";
import Link from "next/link";
import { useState, useEffect, useRef } from "react";
import { 
    User, 
    Mail, 
    FileText, 
    UploadCloud, 
    ShieldCheck, 
    Clock, 
    ArrowRight, 
    CheckCircle2, 
    X,
    Hash,
    HelpCircle
} from "lucide-react";
import SubHeader from "@/components/SubHeader";
// Frontend Cloudinary upload has been migrated to the server-side proxy to protect credentials.
// Images are now converted to base64 on the client and uploaded to Cloudinary by the backend.


export default function SupportClient() {
    const [showBackToTop, setShowBackToTop] = useState(false);
    const [name, setName] = useState("");
    const [subject, setSubject] = useState("");
    const [medBroId, setMedBroId] = useState("");
    const [email, setEmail] = useState("");
    const [issue, setIssue] = useState("");
    const [images, setImages] = useState<File[]>([]);
    const [imagePreviews, setImagePreviews] = useState<string[]>([]);
    const [isDragging, setIsDragging] = useState(false);
    const [uploadError, setUploadError] = useState<string | null>(null);
    const [isSubmitting, setIsSubmitting] = useState(false);
    const [isSuccess, setIsSuccess] = useState(false);
    const fileInputRef = useRef<HTMLInputElement>(null);

    useEffect(() => {
        const handleScroll = () => {
            setShowBackToTop(window.scrollY > 400);
        };
        window.addEventListener("scroll", handleScroll);
        return () => window.removeEventListener("scroll", handleScroll);
    }, []);

    // Clean up created URLs on unmount to prevent leaks
    useEffect(() => {
        return () => {
            imagePreviews.forEach(url => URL.revokeObjectURL(url));
        };
    }, [imagePreviews]);

    const scrollToTop = () => {
        window.scrollTo({ top: 0, behavior: "smooth" });
    };

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        setUploadError(null);
        if (e.target.files) {
            const filesArray = Array.from(e.target.files);
            const remainingSlots = 10 - images.length;
            
            if (remainingSlots <= 0) {
                setUploadError("Maximum limit reached: You can upload up to 10 images.");
                e.target.value = "";
                return;
            }

            const filesToSelect = filesArray.slice(0, remainingSlots);
            const oversizedCount = filesToSelect.filter(f => f.size > 3 * 1024 * 1024).length;
            const validFiles = filesToSelect.filter(f => f.size <= 3 * 1024 * 1024);

            if (oversizedCount > 0) {
                setUploadError(`Skipped ${oversizedCount} image(s) exceeding the 3MB size limit.`);
            } else if (filesArray.length > remainingSlots) {
                setUploadError(`Limit exceeded: Only the first ${remainingSlots} images were added.`);
            }

            if (validFiles.length > 0) {
                setImages(prev => [...prev, ...validFiles]);
                const newPreviews = validFiles.map(file => URL.createObjectURL(file));
                setImagePreviews(prev => [...prev, ...newPreviews]);
            }
            
            // Reset input value so the same file can be selected again
            e.target.value = "";
        }
    };

    const handleDragOver = (e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(true);
    };

    const handleDragLeave = () => {
        setIsDragging(false);
    };

    const handleDrop = (e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(false);
        setUploadError(null);
        if (e.dataTransfer.files) {
            const filesArray = Array.from(e.dataTransfer.files).filter(file => file.type.startsWith("image/"));
            const remainingSlots = 10 - images.length;
            
            if (remainingSlots <= 0) {
                setUploadError("Maximum limit reached: You can upload up to 10 images.");
                return;
            }

            const filesToSelect = filesArray.slice(0, remainingSlots);
            const oversizedCount = filesToSelect.filter(f => f.size > 3 * 1024 * 1024).length;
            const validFiles = filesToSelect.filter(f => f.size <= 3 * 1024 * 1024);

            if (oversizedCount > 0) {
                setUploadError(`Skipped ${oversizedCount} image(s) exceeding the 3MB size limit.`);
            } else if (filesArray.length > remainingSlots) {
                setUploadError(`Limit exceeded: Only the first ${remainingSlots} images were added.`);
            }

            if (validFiles.length > 0) {
                setImages(prev => [...prev, ...validFiles]);
                const newPreviews = validFiles.map(file => URL.createObjectURL(file));
                setImagePreviews(prev => [...prev, ...newPreviews]);
            }
        }
    };

    const removeImage = (index: number) => {
        setUploadError(null);
        URL.revokeObjectURL(imagePreviews[index]);
        setImages(prev => prev.filter((_, idx) => idx !== index));
        setImagePreviews(prev => prev.filter((_, idx) => idx !== index));
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setIsSubmitting(true);
        setUploadError(null);

        // Frontend validation
        if (name.length > 20) {
            setUploadError("Name cannot exceed 20 characters.");
            setIsSubmitting(false);
            return;
        }
        if (subject && subject.length > 200) {
            setUploadError("Subject cannot exceed 200 characters.");
            setIsSubmitting(false);
            return;
        }
        if (medBroId && medBroId.length > 40) {
            setUploadError("MedBro ID cannot exceed 40 characters.");
            setIsSubmitting(false);
            return;
        }
        const emailRegex = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/;
        if (!emailRegex.test(email)) {
            setUploadError("Please enter a valid email address.");
            setIsSubmitting(false);
            return;
        }
        if (images.length > 10) {
            setUploadError("Maximum limit reached: You can upload up to 10 images.");
            setIsSubmitting(false);
            return;
        }

        try {
            let base64Images: string[] | null = null;

            if (images.length > 0) {
                console.log("[Support Client] Converting images to base64 for secure server-side upload...");
                base64Images = await Promise.all(
                    images.map(file => {
                        return new Promise<string>((resolve, reject) => {
                            const reader = new FileReader();
                            reader.readAsDataURL(file);
                            reader.onload = () => resolve(reader.result as string);
                            reader.onerror = error => reject(error);
                        });
                    })
                );
            }

            // Submit through the Vercel proxy (vercel.json rewrites /api/proxy/* → https://panda2.medbro.life/*)
            // Never call the backend directly from the browser — it will always be blocked by CORS in production.
            const response = await fetch("/api/proxy/support/ticket/submit", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({
                    name,
                    medbroid: medBroId || null,
                    email,
                    subject: subject || "Support Inquiry",
                    message: issue,
                    images: base64Images || null
                })
            });

            if (!response.ok) {
                if (response.status === 429) {
                    throw new Error("Rate limited. Please wait a moment before submitting again.");
                }
                const errData = await response.json().catch(() => ({}));
                throw new Error(errData.detail || `Submission failed (status ${response.status}). Please try again.`);
            }

            await response.json(); // consume the response body

            setIsSuccess(true);
            // Revoke all URLs on successful submission
            imagePreviews.forEach(url => URL.revokeObjectURL(url));
            // Reset form
            setName("");
            setSubject("");
            setMedBroId("");
            setEmail("");
            setIssue("");
            setImages([]);
            setImagePreviews([]);
        } catch (error: any) {
            console.error("Submission error:", error);
            setUploadError(error.message || "Failed to submit support ticket. Please try again.");
        } finally {
            setIsSubmitting(false);
        }
    };

    return (
        <div className="min-h-screen bg-[#FAFAFA] text-slate-800 font-sans selection:bg-teal-600 selection:text-white pb-24 md:pb-0">
            <SubHeader />
            <main className="relative pt-12 pb-24 overflow-hidden">
                <div className="w-[90vw] max-w-[1200px] mx-auto">
                    <div className="bg-white rounded-[2.5rem] shadow-[0_20px_50px_rgba(10,229,209,0.12)] border border-slate-100 overflow-hidden flex flex-col lg:flex-row">
                        {/* LEFT COLUMN: FAQ info & support times */}
                        <div className="lg:w-[40%] bg-gradient-to-br from-slate-900 to-slate-800 p-8 sm:p-12 lg:p-16 text-white flex flex-col justify-between relative overflow-hidden">
                            {/* Decorative Blur */}
                            <div className="absolute -top-12 -left-12 w-64 h-64 bg-[#0AE5D1]/10 rounded-full blur-3xl pointer-events-none" />
                            <div className="absolute -bottom-12 -right-12 w-64 h-64 bg-teal-500/10 rounded-full blur-3xl pointer-events-none" />

                            <div className="relative z-10 space-y-8">
                                <div>
                                    <span className="text-[#0AE5D1] font-bold tracking-widest uppercase text-xs mb-3 block">Care Support Team</span>
                                    <h1 className="text-4xl lg:text-5xl font-black mb-6 tracking-tight leading-tight">
                                        We are here <br />
                                        to <span className="text-[#0AE5D1]">support</span> you
                                    </h1>
                                    <p className="text-slate-400 text-sm font-semibold leading-relaxed">
                                        Have issues with your medical records, identity verification, or account settings? Submit a request and our specialized support team will get back to you shortly.
                                    </p>
                                </div>

                                <div className="space-y-4">
                                    <div className="flex items-start gap-4 p-4 rounded-2xl bg-white/5 border border-white/10">
                                        <Clock className="w-5 h-5 text-[#0AE5D1] flex-shrink-0 mt-0.5" />
                                        <div>
                                            <h4 className="font-extrabold text-sm text-slate-100">Guaranteed Response</h4>
                                            <p className="text-xs font-semibold text-slate-400 mt-1">We typically reply within 24-48 hours via your registered email address.</p>
                                        </div>
                                    </div>

                                    <div className="flex items-start gap-4 p-4 rounded-2xl bg-white/5 border border-white/10">
                                        <ShieldCheck className="w-5 h-5 text-[#0AE5D1] flex-shrink-0 mt-0.5" />
                                        <div>
                                            <h4 className="font-extrabold text-sm text-slate-100">Encrypted Information</h4>
                                            <p className="text-xs font-semibold text-slate-400 mt-1">All data transmitted through this ticket is securely encrypted at rest and in transit.</p>
                                        </div>
                                    </div>
                                </div>
                            </div>

                            <div className="relative z-10 pt-8 border-t border-white/10 mt-8 flex flex-col gap-4 text-xs font-semibold text-slate-400">
                                <Link href="/faq" className="inline-flex items-center gap-1 text-[#0AE5D1] hover:underline font-bold mt-2">
                                    <HelpCircle className="w-4 h-4" />
                                    <span>Read our FAQs first</span>
                                    <ArrowRight className="w-4 h-4" />
                                </Link>
                            </div>
                        </div>

                        {/* RIGHT COLUMN: Interactive Form */}
                        <div className="flex-1 p-8 sm:p-12 lg:p-16 relative">
                            {isSuccess ? (
                                <div className="h-full flex flex-col items-center justify-center text-center max-w-md mx-auto py-12">
                                    <div className="w-20 h-20 bg-teal-50 rounded-full flex items-center justify-center mb-6 text-teal-500 border border-teal-100 shadow-md">
                                        <CheckCircle2 className="w-12 h-12" />
                                    </div>
                                    <h2 className="text-3xl font-extrabold text-slate-900 mb-3 tracking-tight">Ticket Submitted!</h2>
                                    <p className="text-slate-500 font-medium text-sm leading-relaxed mb-0">
                                        Thank you for reaching out. We have successfully registered your support request. Our customer care team is reviewing it, and we will be contacting you within 24-48 hours at the email address provided.
                                    </p>
                                </div>
                            ) : (
                                <form onSubmit={handleSubmit} className="space-y-6">
                                    <div>
                                        <h2 className="text-3xl font-black text-slate-950 tracking-tight">Submit a Request</h2>
                                        <p className="text-xs font-semibold text-slate-400 mt-1">Please provide the details below so we can assist you.</p>
                                    </div>

                                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                        {/* Name input */}
                                        <div className="space-y-2">
                                            <label htmlFor="name" className="text-xs font-bold text-slate-700 tracking-wide block">Name</label>
                                            <div className="relative">
                                                <User className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                                                <input 
                                                    id="name"
                                                    type="text" 
                                                    required
                                                    maxLength={20}
                                                    value={name}
                                                    onChange={e => setName(e.target.value)}
                                                    placeholder="John Doe" 
                                                    className="w-full pl-12 pr-4 py-3.5 rounded-2xl bg-slate-50 border border-slate-200 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0AE5D1] transition-all text-sm font-semibold text-slate-800 shadow-sm"
                                                />
                                            </div>
                                        </div>

                                        {/* MedBro ID input */}
                                        <div className="space-y-2">
                                            <label htmlFor="medbroid" className="text-xs font-bold text-slate-700 tracking-wide block flex justify-between items-center">
                                                <span>MedBro ID</span>
                                                <span className="text-[10px] text-slate-400 font-semibold">(Optional)</span>
                                            </label>
                                            <div className="relative">
                                                <Hash className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                                                <input 
                                                    id="medbroid"
                                                    type="text" 
                                                    maxLength={40}
                                                    value={medBroId}
                                                    onChange={e => setMedBroId(e.target.value)}
                                                    placeholder="MB-123456" 
                                                    className="w-full pl-12 pr-4 py-3.5 rounded-2xl bg-slate-50 border border-slate-200 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0AE5D1] transition-all text-sm font-semibold text-slate-800 shadow-sm"
                                                />
                                            </div>
                                        </div>
                                    </div>

                                    {/* Email input */}
                                    <div className="space-y-2">
                                        <label htmlFor="email" className="text-xs font-bold text-slate-700 tracking-wide block">Email Address</label>
                                        <div className="relative">
                                            <Mail className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                                            <input 
                                                id="email"
                                                type="email" 
                                                required
                                                pattern="^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
                                                value={email}
                                                onChange={e => setEmail(e.target.value)}
                                                placeholder="john@example.com" 
                                                className="w-full pl-12 pr-4 py-3.5 rounded-2xl bg-slate-50 border border-slate-200 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0AE5D1] transition-all text-sm font-semibold text-slate-800 shadow-sm"
                                            />
                                        </div>
                                    </div>

                                    {/* Subject input */}
                                    <div className="space-y-2">
                                        <label htmlFor="subject" className="text-xs font-bold text-slate-700 tracking-wide block">Subject</label>
                                        <div className="relative">
                                            <HelpCircle className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                                            <input 
                                                id="subject"
                                                type="text" 
                                                required
                                                maxLength={200}
                                                value={subject}
                                                onChange={e => setSubject(e.target.value)}
                                                placeholder="Short description of your issue" 
                                                className="w-full pl-12 pr-4 py-3.5 rounded-2xl bg-slate-50 border border-slate-200 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0AE5D1] transition-all text-sm font-semibold text-slate-800 shadow-sm"
                                            />
                                        </div>
                                    </div>

                                    {/* Issue textarea */}
                                    <div className="space-y-2">
                                        <label htmlFor="issue" className="text-xs font-bold text-slate-700 tracking-wide block">Tell us about your issue</label>
                                        <div className="relative">
                                            <FileText className="absolute left-4 top-4 w-4 h-4 text-slate-400" />
                                            <textarea 
                                                id="issue"
                                                required
                                                value={issue}
                                                onChange={e => setIssue(e.target.value)}
                                                rows={4}
                                                placeholder="Please describe the issue you are facing in detail..." 
                                                className="w-full pl-12 pr-4 py-4 rounded-2xl bg-slate-50 border border-slate-200 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0AE5D1] transition-all text-sm font-semibold text-slate-800 shadow-sm resize-none"
                                            />
                                        </div>
                                    </div>

                                    {/* Optional Images field */}
                                    <div className="space-y-2">
                                        <label className="text-xs font-bold text-slate-700 tracking-wide block flex justify-between items-center">
                                            <span>Attach Images</span>
                                            <span className="text-[10px] text-slate-400 font-semibold">(Optional, Max 10)</span>
                                        </label>
                                        
                                        <div 
                                            onClick={() => fileInputRef.current?.click()}
                                            onDragOver={handleDragOver}
                                            onDragLeave={handleDragLeave}
                                            onDrop={handleDrop}
                                            className={`border-2 border-dashed rounded-2xl p-6 flex flex-col items-center justify-center cursor-pointer transition-all group ${isDragging ? 'border-[#0AE5D1] bg-teal-50/20' : 'border-slate-200 bg-slate-50 hover:border-[#0AE5D1]/60 hover:bg-teal-50/10'}`}
                                        >
                                            <input 
                                                type="file"
                                                ref={fileInputRef}
                                                multiple
                                                accept="image/*"
                                                onChange={handleFileChange}
                                                className="hidden" 
                                            />
                                            <UploadCloud className={`w-8 h-8 transition-colors mb-2 ${isDragging ? 'text-[#0AE5D1]' : 'text-slate-400 group-hover:text-[#0AE5D1]'}`} />
                                            <p className="text-xs font-extrabold text-slate-700">Drag & drop multiple files or <span className="text-[#0AE5D1]">browse</span></p>
                                            <p className="text-[10px] text-slate-400 font-semibold mt-1">Supports PNG, JPG, or JPEG formats (Max 10)</p>
                                        </div>
                                        {uploadError && (
                                            <p className="text-xs text-rose-500 font-bold mt-2 animate-pulse">{uploadError}</p>
                                        )}

                                        {/* Selected Files Preview Grid */}
                                        {images.length > 0 && (
                                            <div className="grid grid-cols-3 sm:grid-cols-4 gap-3 pt-2">
                                                {images.map((file, idx) => (
                                                    <div key={idx} className="relative aspect-square rounded-2xl overflow-hidden border border-slate-200 group bg-slate-50 shadow-sm">
                                                        {imagePreviews[idx] ? (
                                                            <img 
                                                                src={imagePreviews[idx]} 
                                                                alt={file.name} 
                                                                className="w-full h-full object-cover transition-transform duration-300 group-hover:scale-105" 
                                                            />
                                                        ) : (
                                                            <div className="w-full h-full flex items-center justify-center text-slate-400">
                                                                <FileText className="w-6 h-6" />
                                                            </div>
                                                        )}
                                                        {/* Close Button overlay */}
                                                        <button 
                                                            type="button" 
                                                            onClick={(e) => { e.stopPropagation(); removeImage(idx); }}
                                                            className="absolute top-1.5 right-1.5 p-1 bg-black/50 hover:bg-rose-600 text-white rounded-full transition-colors backdrop-blur-sm"
                                                        >
                                                            <X className="w-3.5 h-3.5" />
                                                        </button>
                                                        {/* File name tooltip on hover */}
                                                        <div className="absolute inset-x-0 bottom-0 bg-black/60 text-white text-[9px] font-semibold py-1 px-1.5 truncate opacity-0 group-hover:opacity-100 transition-opacity">
                                                            {file.name}
                                                        </div>
                                                    </div>
                                                ))}
                                            </div>
                                        )}
                                    </div>

                                    {/* Submit Button & Notice */}
                                    <div className="pt-4 space-y-4">
                                        <button 
                                            type="submit" 
                                            disabled={isSubmitting}
                                            className="w-full py-4 bg-[#0AE5D1] hover:bg-[#08c7b6] disabled:bg-slate-300 text-white font-extrabold rounded-2xl shadow-xl shadow-teal-500/10 hover:shadow-teal-500/20 hover:-translate-y-0.5 active:scale-[0.98] disabled:transform-none disabled:active:scale-100 transition-all duration-300 text-sm tracking-wide"
                                        >
                                            {isSubmitting ? "Submitting Request..." : "Submit Support Request"}
                                        </button>
                                        
                                        {/* Response Notice */}
                                        <div className="flex items-center justify-center gap-2 text-[11px] font-bold text-slate-400 text-center">
                                            <Clock className="w-3.5 h-3.5 text-[#0AE5D1] animate-pulse" />
                                            <span>We will be contacting you within 24-48 hours at the email address provided.</span>
                                        </div>
                                    </div>
                                </form>
                            )}
                        </div>
                    </div>
                </div>
            </main>

            {/* GO TO TOP BUTTON - Matches FAQ */}
            <button 
                onClick={scrollToTop}
                className={`fixed right-6 bottom-24 md:bottom-10 z-[70] p-4 bg-white border-2 border-[#0AE5D1] text-[#0AE5D1] rounded-full shadow-2xl transition-all duration-500 hover:bg-[#0AE5D1] hover:text-white active:scale-90 ${showBackToTop ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-10 pointer-events-none'}`}
            >
                <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="3" d="M5 15l7-7 7 7" /></svg>
            </button>
        </div>
    );
}
