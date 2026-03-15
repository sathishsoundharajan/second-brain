"use client";

import { useState, useRef, useEffect } from "react";
import { MessageSquare, X, Send, Bot, User, Loader2, ExternalLink } from "lucide-react";
import { sendChatMessage } from "@/lib/api";
import { Article } from "../types";

export function ChatInterface() {
  const [isOpen, setIsOpen] = useState(false);
  const [message, setMessage] = useState("");
  const [chatHistory, setChatHistory] = useState<{role: 'user' | 'bot', content: string, sources?: Article[]}[]>([]);
  const [loading, setLoading] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [chatHistory]);

  const handleSend = async () => {
    if (!message.trim() || loading) return;

    const userMsg = message.trim();
    setMessage("");
    setChatHistory(prev => [...prev, { role: 'user', content: userMsg }]);
    setLoading(true);

    try {
      const response = await sendChatMessage(userMsg);
      setChatHistory(prev => [...prev, { 
        role: 'bot', 
        content: response.answer, 
        sources: response.sources 
      }]);
    } catch (error) {
      setChatHistory(prev => [...prev, { 
        role: 'bot', 
        content: "Sorry, I encountered an error while searching your brain." 
      }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed bottom-4 right-4 md:bottom-6 md:right-6 z-[100]">
      {/* Chat Bubble */}
      {!isOpen && (
        <button
          onClick={() => setIsOpen(true)}
          className="bg-indigo-600 hover:bg-indigo-700 text-white p-4 md:p-5 rounded-full shadow-2xl transition-all hover:scale-110 group active:scale-95"
        >
          <MessageSquare className="w-6 h-6 md:w-7 md:h-7 group-hover:animate-pulse" />
        </button>
      )}

      {/* Chat Window */}
      {isOpen && (
        <div className="fixed inset-0 md:relative md:inset-auto md:w-[400px] md:h-[600px] bg-white rounded-none md:rounded-2xl shadow-2xl flex flex-col border border-gray-100 overflow-hidden animate-in slide-in-from-bottom-4 duration-300">
          {/* Header */}
          <div className="bg-indigo-600 p-4 flex justify-between items-center text-white">
            <div className="flex items-center gap-2">
              <Bot className="w-6 h-6" />
              <div>
                <h3 className="font-bold text-sm">Ask Your Brain</h3>
                <p className="text-[10px] text-indigo-100">AI-powered knowledge retrieval</p>
              </div>
            </div>
            <button onClick={() => setIsOpen(false)} className="hover:bg-white/10 p-1 rounded">
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Messages */}
          <div ref={scrollRef} className="flex-1 overflow-y-auto p-4 space-y-4 bg-gray-50/50">
            {chatHistory.length === 0 && (
              <div className="text-center py-8">
                <div className="bg-indigo-50 w-12 h-12 rounded-full flex items-center justify-center mx-auto mb-3">
                  <Bot className="w-6 h-6 text-indigo-600" />
                </div>
                <h4 className="text-gray-900 font-semibold mb-1">Welcome!</h4>
                <p className="text-xs text-gray-500 max-w-[200px] mx-auto">
                  Ask me anything about your saved articles or thoughts.
                </p>
              </div>
            )}
            
            {chatHistory.map((chat, i) => (
              <div key={i} className={`flex ${chat.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-[85%] p-3 rounded-2xl text-sm ${
                  chat.role === 'user' 
                    ? 'bg-indigo-600 text-white rounded-tr-none' 
                    : 'bg-white border border-gray-100 shadow-sm text-gray-800 rounded-tl-none'
                }`}>
                  {chat.content}
                  
                  {chat.sources && chat.sources.length > 0 && (
                    <div className="mt-3 pt-3 border-t border-gray-50">
                      <p className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-2">Sources</p>
                      <div className="space-y-1">
                        {chat.sources.map((s, si) => (
                          <a 
                            key={si}
                            href={s.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="flex items-center gap-2 text-[11px] text-indigo-600 hover:text-indigo-700 truncate"
                          >
                            <ExternalLink className="w-3 h-3 flex-shrink-0" />
                            {s.title}
                          </a>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            ))}
            
            {loading && (
              <div className="flex justify-start">
                <div className="bg-white border border-gray-100 shadow-sm p-3 rounded-2xl rounded-tl-none">
                  <Loader2 className="w-4 h-4 text-indigo-600 animate-spin" />
                </div>
              </div>
            )}
          </div>

          {/* Input */}
          <div className="p-4 bg-white border-t border-gray-100">
            <div className="flex gap-2">
              <input
                type="text"
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSend()}
                placeholder="Ask your brain..."
                className="flex-1 bg-gray-50 border-none rounded-xl px-4 py-2 text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
              />
              <button
                onClick={handleSend}
                disabled={!message.trim() || loading}
                className="bg-indigo-600 disabled:bg-gray-300 text-white p-2 rounded-xl transition-colors"
              >
                <Send className="w-5 h-5" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
