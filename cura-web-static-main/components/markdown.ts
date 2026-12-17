/**
 * A zero-dependency, lightweight, high-performance Markdown parser
 * tailored for the MedBro blog layout.
 */

export function parseMarkdownToHtml(markdown: string): string {
    if (!markdown) return "";

    const lines = markdown.split(/\r?\n/);
    const html: string[] = [];
    let inCodeBlock = false;
    let codeLanguage = "";
    let codeContent: string[] = [];
    let inList = false;
    let listType: "ul" | "ol" | null = null;
    let inQuote = false;

    const closeList = () => {
        if (inList) {
            html.push(listType === "ul" ? "</ul>" : "</ol>");
            inList = false;
            listType = null;
        }
    };

    const closeQuote = () => {
        if (inQuote) {
            html.push("</div></blockquote>");
            inQuote = false;
        }
    };

    for (let i = 0; i < lines.length; i++) {
        const line = lines[i];

        // 1. Code block handling
        if (line.trim().startsWith("```")) {
            if (inCodeBlock) {
                inCodeBlock = false;
                const joinedCode = codeContent.join("\n");
                if (codeLanguage === "mermaid") {
                    html.push(`<pre class="mermaid">${joinedCode}</pre>`);
                } else {
                    html.push(
                        `<pre class="bg-slate-900 text-emerald-400 p-6 rounded-2xl overflow-x-auto my-6 font-mono text-sm border border-slate-800 shadow-inner"><code>${escapeHtml(joinedCode)}</code></pre>`
                    );
                }
                codeContent = [];
                codeLanguage = "";
            } else {
                inCodeBlock = true;
                codeLanguage = line.trim().slice(3).toLowerCase();
                closeList();
                closeQuote();
            }
            continue;
        }

        if (inCodeBlock) {
            codeContent.push(line);
            continue;
        }

        // Inline formatting replacements helper
        const applyInlineFormatting = (text: string): string => {
            // Underlines: ++text++
            text = text.replace(/\+\+(.*?)\+\+/g, '<span class="underline">$1</span>');
            // Bold: **text** or __text__
            text = text.replace(/\*\*(.*?)\*\*/g, '<strong class="font-extrabold text-slate-900">$1</strong>');
            text = text.replace(/__(.*?)__/g, '<strong class="font-extrabold text-slate-900">$1</strong>');
            // Italic: *text* or _text_
            text = text.replace(/\*(.*?)\*/g, '<em class="italic text-slate-700">$1</em>');
            text = text.replace(/_(.*?)_/g, '<em class="italic text-slate-700">$1</em>');
            // Images: ![alt](url)
            text = text.replace(/!\[(.*?)\]\((.*?)\)/g, '<img src="$2" alt="$1" class="rounded-[2rem] my-8 mx-auto shadow-lg border border-slate-100 max-w-full" />');
            // Links: [text](url)
            text = text.replace(/\[(.*?)\]\((.*?)\)/g, '<a href="$2" class="text-teal-600 hover:text-[#0AE5D1] underline font-bold transition-colors" target="_blank" rel="noopener noreferrer">$1</a>');
            return text;
        };

        // 2. Blockquotes
        if (line.trim().startsWith(">")) {
            closeList();
            const quoteText = line.trim().slice(1).trim();
            if (!inQuote) {
                inQuote = true;
                html.push('<blockquote class="border-l-4 border-teal-500 bg-teal-50/50 rounded-r-2xl p-6 my-6 text-slate-700 italic"><div class="space-y-2">');
            }
            html.push(`<p>${applyInlineFormatting(quoteText)}</p>`);
            continue;
        } else {
            closeQuote();
        }

        // 3. Lists
        const uListMatch = line.match(/^(\s*)[-*]\s+(.*)$/);
        const oListMatch = line.match(/^(\s*)\d+\.\s+(.*)$/);

        if (uListMatch) {
            const content = uListMatch[2];
            if (!inList || listType !== "ul") {
                closeList();
                html.push('<ul class="list-disc pl-8 my-6 space-y-2.5 text-slate-700 font-medium">');
                inList = true;
                listType = "ul";
            }
            html.push(`<li>${applyInlineFormatting(content)}</li>`);
            continue;
        } else if (oListMatch) {
            const content = oListMatch[2];
            if (!inList || listType !== "ol") {
                closeList();
                html.push('<ol class="list-decimal pl-8 my-6 space-y-2.5 text-slate-700 font-medium">');
                inList = true;
                listType = "ol";
            }
            html.push(`<li>${applyInlineFormatting(content)}</li>`);
            continue;
        }

        if (!uListMatch && !oListMatch && line.trim() !== "") {
            closeList();
        }

        // 4. Headings
        const headingMatch = line.match(/^(#{1,6})\s+(.*)$/);
        if (headingMatch) {
            const level = headingMatch[1].length;
            const content = headingMatch[2];
            let headingClass = "";
            if (level === 1) headingClass = "text-3xl sm:text-4xl font-extrabold text-slate-900 tracking-tight mt-10 mb-6";
            if (level === 2) headingClass = "text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight mt-8 mb-4 border-b border-slate-100 pb-2";
            if (level === 3) headingClass = "text-xl sm:text-2xl font-bold text-slate-800 tracking-tight mt-6 mb-3";
            if (level >= 4) headingClass = "text-lg font-bold text-slate-800 mt-4 mb-2";

            html.push(`<h${level} class="${headingClass}">${applyInlineFormatting(content)}</h${level}>`);
            continue;
        }

        // 5. Paragraphs / Linebreaks
        if (line.trim() === "") {
            html.push('<div class="h-4"></div>');
        } else {
            html.push(`<p class="text-slate-600 font-medium leading-relaxed my-4">${applyInlineFormatting(line)}</p>`);
        }
    }

    closeList();
    closeQuote();

    return html.join("\n");
}

function escapeHtml(text: string): string {
    return text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}
