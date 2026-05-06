'use client';

import { useChat } from '@ai-sdk/react';
import { useEffect, useRef, useState } from 'react';
import { Send, X, ChevronRight } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

export default function Chat() {
  const [input, setInput] = useState('');
  const [zoomedImage, setZoomedImage] = useState<string | null>(null);
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);       // sidebar PDF
  const [pdfLabel, setPdfLabel] = useState<string>('');
  const { messages, sendMessage, isLoading } = useChat() as any;
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleCustomSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;
    const userMessage = input;
    setInput('');
    await sendMessage({ role: 'user', content: userMessage });
  };

  // Open PDF sidebar when user clicks a /api/pdf/... link
  const handleLinkClick = (href: string, label: string) => {
    if (href.startsWith('/api/pdf/')) {
      setPdfUrl(href);
      setPdfLabel(label);
    } else {
      window.open(href, '_blank');
    }
  };

  // Pre-process message: extract image-only lines → horizontal flex rows
  const renderContent = (text: string) => {
    const imageLineRegex = /^(!\[.*?\]\(https?:\/\/[^\)]+\)\s*)+$/gm;
    const segments: { type: 'text' | 'images'; content: string }[] = [];
    let lastIndex = 0;
    let match;

    while ((match = imageLineRegex.exec(text)) !== null) {
      if (match.index > lastIndex) {
        segments.push({ type: 'text', content: text.slice(lastIndex, match.index) });
      }
      segments.push({ type: 'images', content: match[0].trim() });
      lastIndex = match.index + match[0].length;
    }
    if (lastIndex < text.length) {
      segments.push({ type: 'text', content: text.slice(lastIndex) });
    }

    return segments.map((seg, i) => {
      if (seg.type === 'images') {
        const urls = [...seg.content.matchAll(/!\[.*?\]\((https?:\/\/[^\)]+)\)/g)].map(m => m[1]);
        return (
          <div key={i} className="flex flex-row gap-3 my-3 w-full">
            {urls.map((url, j) => (
              <img
                key={j}
                src={url}
                alt={`Question image ${j + 1}`}
                className="flex-1 min-w-0 h-80 object-contain rounded-lg border border-gray-600 bg-white cursor-zoom-in hover:border-blue-400 transition-colors"
                onClick={() => setZoomedImage(url)}
                title="Click to zoom"
              />
            ))}
          </div>
        );
      }
      return (
        <ReactMarkdown
          key={i}
          remarkPlugins={[remarkGfm]}
          components={{
            h3: ({ children }) => <h3 className="text-blue-300 font-semibold text-base mt-4 mb-1">{children}</h3>,
            hr: () => <hr className="border-gray-700 my-4" />,
            p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
            strong: ({ children }) => <span className="font-bold text-blue-200">{children}</span>,
            code: ({ children }) => <code className="text-xs bg-gray-700 px-1 py-0.5 rounded text-gray-300">{children}</code>,
            a: ({ href, children }) => {
              if (href?.startsWith('/api/pdf/')) {
                return (
                  <button
                    onClick={() => { setPdfUrl(href); setPdfLabel(String(children)); }}
                    className="inline-flex items-center gap-1 px-2 py-0.5 bg-blue-900/60 hover:bg-blue-700 text-blue-300 hover:text-white text-xs rounded border border-blue-700 hover:border-blue-400 transition-all cursor-pointer"
                  >
                    {children}
                  </button>
                );
              }
              return <a href={href} target="_blank" rel="noopener noreferrer" className="text-blue-400 underline hover:text-blue-300">{children}</a>;
            },
          }}
        >
          {seg.content}
        </ReactMarkdown>
      );
    });
  };

  const sidebarOpen = !!pdfUrl;

  return (
    <div className="flex flex-col h-screen bg-gray-900 text-white">
      {/* Header */}
      <header className="p-4 border-b border-gray-800 bg-gray-950 flex justify-between items-center shrink-0">
        <h1 className="text-xl font-bold bg-gradient-to-r from-blue-400 to-purple-500 bg-clip-text text-transparent">
          Cambridge Physics AI
        </h1>
        <span className="text-xs text-gray-400">Powered by Gemini 2.5 Flash</span>
      </header>

      {/* Body: chat + optional PDF sidebar */}
      <div className="flex flex-1 overflow-hidden">

        {/* Chat Column */}
        <div className="flex flex-col flex-1 overflow-hidden">
          <div className="flex-1 overflow-y-auto p-6">
            <div className="max-w-3xl mx-auto space-y-6">

              {messages.length === 0 && (
                <div className="flex flex-col items-center justify-center text-gray-500 space-y-4 opacity-50" style={{ minHeight: '60vh' }}>
                  <div className="w-16 h-16 bg-gray-800 rounded-full flex items-center justify-center text-2xl">⚛️</div>
                  <p>Ask a question like &quot;Find questions about Lenses&quot;</p>
                </div>
              )}

              {messages.map((m: any) => (
                <div key={m.id} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div className={`${m.role === 'user'
                    ? 'max-w-[70%] bg-blue-600 text-white rounded-lg p-4'
                    : 'w-full bg-gray-800 text-gray-100 border border-gray-700 rounded-lg p-5'
                    }`}>
                    <div className="prose prose-invert max-w-none text-sm leading-relaxed">
                      {renderContent(m.content || (m.parts?.map((p: any) => p.text).join('')) || '')}
                    </div>
                  </div>
                </div>
              ))}

              {isLoading && (
                <div className="flex justify-start">
                  <div className="bg-gray-800 p-3 rounded-lg flex space-x-2">
                    <div className="w-2 h-2 bg-gray-500 rounded-full animate-bounce"></div>
                    <div className="w-2 h-2 bg-gray-500 rounded-full animate-bounce delay-75"></div>
                    <div className="w-2 h-2 bg-gray-500 rounded-full animate-bounce delay-150"></div>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          </div>

          {/* Input */}
          <form onSubmit={handleCustomSubmit} className="p-4 border-t border-gray-800 bg-gray-950 shrink-0">
            <div className="max-w-3xl mx-auto flex items-center space-x-2 relative">
              <input
                className="flex-1 bg-gray-800 text-white rounded-full px-5 py-3 focus:outline-none focus:ring-2 focus:ring-blue-500 border border-gray-700 placeholder-gray-500"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Search past papers..."
                suppressHydrationWarning
              />
              <button
                type="submit"
                disabled={isLoading || !input.trim()}
                className="absolute right-2 p-2 bg-blue-600 text-white rounded-full hover:bg-blue-500 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                <Send size={18} />
              </button>
            </div>
          </form>
        </div>

        {/* PDF Sidebar */}
        <div
          className={`flex flex-col border-l border-gray-700 bg-gray-950 transition-all duration-300 ease-in-out overflow-hidden shrink-0 ${sidebarOpen ? 'w-[45%]' : 'w-0'
            }`}
        >
          {sidebarOpen && (
            <>
              {/* Sidebar header */}
              <div className="flex items-center justify-between px-4 py-3 border-b border-gray-800 shrink-0">
                <div className="flex items-center gap-2 min-w-0">
                  <ChevronRight size={16} className="text-blue-400 shrink-0" />
                  <span className="text-sm font-medium text-gray-200 truncate">{pdfLabel || 'Paper PDF'}</span>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <a
                    href={pdfUrl!}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs text-blue-400 hover:text-blue-300 underline"
                  >
                    Open in new tab
                  </a>
                  <button
                    onClick={() => setPdfUrl(null)}
                    className="text-gray-400 hover:text-white transition-colors ml-2"
                  >
                    <X size={18} />
                  </button>
                </div>
              </div>

              {/* PDF iframe */}
              <iframe
                src={`${pdfUrl}#toolbar=1`}
                className="flex-1 w-full"
                title="Paper PDF"
              />
            </>
          )}
        </div>
      </div>

      {/* Lightbox Zoom Overlay */}
      {zoomedImage && (
        <div
          className="fixed inset-0 bg-black/90 z-50 flex items-center justify-center p-4"
          onClick={() => setZoomedImage(null)}
        >
          <button
            className="absolute top-4 right-4 text-white bg-gray-800 rounded-full p-2 hover:bg-gray-700"
            onClick={() => setZoomedImage(null)}
          >
            <X size={20} />
          </button>
          <img
            src={zoomedImage}
            alt="Zoomed Question"
            className="max-w-full max-h-full object-contain rounded-lg bg-white"
            onClick={(e) => e.stopPropagation()}
          />
        </div>
      )}
    </div>
  );
}
