import Link from 'next/link';

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[#0a0a0a] flex flex-col items-center justify-center relative overflow-hidden">
      
      {/* Dynamic Background Elements */}
      <div className="absolute top-1/4 left-1/4 w-[500px] h-[500px] bg-purple-600/20 rounded-full blur-[120px] mix-blend-screen pointer-events-none animate-pulse"></div>
      <div className="absolute bottom-1/4 right-1/4 w-[600px] h-[600px] bg-blue-600/10 rounded-full blur-[150px] mix-blend-screen pointer-events-none"></div>

      <div className="z-10 text-center max-w-4xl px-6">
        <div className="mb-6 inline-flex items-center space-x-2 bg-white/5 border border-white/10 px-4 py-1.5 rounded-full backdrop-blur-md">
          <span className="w-2 h-2 rounded-full bg-green-400 animate-pulse"></span>
          <span className="text-sm font-medium text-gray-300">Project Agent Platform is Live</span>
        </div>

        <h1 className="text-6xl md:text-8xl font-extrabold tracking-tight mb-8 text-transparent bg-clip-text bg-gradient-to-br from-white via-gray-200 to-gray-500">
          Controlled <br className="hidden md:block"/> Autonomy
        </h1>
        
        <p className="text-lg md:text-xl text-gray-400 mb-12 max-w-2xl mx-auto leading-relaxed">
          The ultimate human-in-the-loop agent operating system. Understands objectives, proposes orchestration plans, and executes with precision.
        </p>

        <div className="flex flex-col sm:flex-row items-center justify-center space-y-4 sm:space-y-0 sm:space-x-6">
          <Link href="/auth/login" className="group relative px-8 py-4 bg-white text-black font-semibold rounded-xl overflow-hidden transition-all hover:scale-105 active:scale-95 shadow-[0_0_40px_rgba(255,255,255,0.3)]">
            <span className="relative z-10 flex items-center">
              Access Dashboard
              <svg className="w-5 h-5 ml-2 group-hover:translate-x-1 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 7l5 5m0 0l-5 5m5-5H6"></path></svg>
            </span>
          </Link>
          
          <Link href="/auth/register" className="px-8 py-4 bg-white/5 text-white font-semibold rounded-xl border border-white/10 backdrop-blur-lg hover:bg-white/10 transition-colors">
            Create Organization
          </Link>
        </div>
      </div>

      {/* Glassmorphic Features Grid */}
      <div className="z-10 mt-24 grid grid-cols-1 md:grid-cols-3 gap-6 max-w-6xl px-6 w-full">
        <div className="bg-white/[0.03] border border-white/[0.05] p-6 rounded-2xl backdrop-blur-xl hover:bg-white/[0.05] transition-colors">
          <div className="w-12 h-12 bg-purple-500/20 text-purple-400 rounded-xl flex items-center justify-center text-xl mb-4">🧠</div>
          <h3 className="text-white font-semibold text-lg mb-2">Hermes Core</h3>
          <p className="text-gray-400 text-sm">Powered by the open-source native agent runtime for unmatched execution.</p>
        </div>
        <div className="bg-white/[0.03] border border-white/[0.05] p-6 rounded-2xl backdrop-blur-xl hover:bg-white/[0.05] transition-colors">
          <div className="w-12 h-12 bg-blue-500/20 text-blue-400 rounded-xl flex items-center justify-center text-xl mb-4">🛡️</div>
          <h3 className="text-white font-semibold text-lg mb-2">Human Approval</h3>
          <p className="text-gray-400 text-sm">Strict human-in-the-loop gates ensure no consequential execution happens blindly.</p>
        </div>
        <div className="bg-white/[0.03] border border-white/[0.05] p-6 rounded-2xl backdrop-blur-xl hover:bg-white/[0.05] transition-colors">
          <div className="w-12 h-12 bg-green-500/20 text-green-400 rounded-xl flex items-center justify-center text-xl mb-4">🔌</div>
          <h3 className="text-white font-semibold text-lg mb-2">Local Tooling</h3>
          <p className="text-gray-400 text-sm">Native MCP support means zero reliance on third-party SaaS tools.</p>
        </div>
      </div>
    </div>
  );
}
