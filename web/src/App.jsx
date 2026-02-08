
import React, { useState, useRef, useEffect } from 'react';
import { ChatMessage } from './components/ChatMessage';
import { ChatInput } from './components/ChatInput';
import { UploadModal } from './components/UploadModal';
import { Bot, Plus } from 'lucide-react';

function App() {
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [isUploadOpen, setIsUploadOpen] = useState(false);
  const [ingesting, setIngesting] = useState(false);
  const [pendingIngest, setPendingIngest] = useState(false);
  const [debugMode, setDebugMode] = useState(false);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    const checkStatus = async () => {
      try {
        const res = await fetch('/api/status');
        if (res.ok) {
          const data = await res.json();
          setIngesting(data.ingesting);
          setPendingIngest(data.pending);
        }
      } catch (e) {
        console.error("Status check failed", e);
      }
    };

    // Check immediately and then every 2s
    checkStatus();
    const interval = setInterval(checkStatus, 2000);
    return () => clearInterval(interval);
  }, []);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(scrollToBottom, [messages]);

  const handleSend = async (question) => {
    const userMsg = { role: 'user', content: question };
    setMessages(prev => [...prev, userMsg]);
    setLoading(true);

    try {
      const response = await fetch('/api/answer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, debug: debugMode }),
      });

      if (!response.ok) throw new Error(response.statusText);

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let botMsg = { role: 'assistant', content: '', citations: [], debug: null };
      let buffer = '';

      setMessages(prev => [...prev, botMsg]);

      const updateState = (data) => {
        if (data.type === 'meta') {
          botMsg.citations = data.citations;
          if (data.debug) botMsg.debug = data.debug;
        } else if (data.type === 'token') {
          botMsg.content += data.content;
        } else if (data.type === 'error') {
          console.error('Stream error:', data.content);
        }

        setMessages(prev => {
          const newMessages = [...prev];
          newMessages[newMessages.length - 1] = { ...botMsg };
          return newMessages;
        });
      };

      const processLine = (line) => {
        const cleanLine = line.trim();
        if (!cleanLine.startsWith('data:')) return;

        // Remove "data:" prefix (case insensitive just in case) and trim
        const jsonStr = cleanLine.substring(5).trim();
        if (!jsonStr) return;

        try {
          const data = JSON.parse(jsonStr);
          updateState(data);
        } catch (e) {
          console.error('Error parsing SSE line:', e);
          console.log('Raw line:', line);
          console.log('Extracted JSON:', jsonStr);
        }
      };

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');

        // Keep the last part in the buffer (it might be incomplete)
        buffer = lines.pop();

        for (const line of lines) {
          processLine(line);
        }
      }

      // Process any remaining buffer
      if (buffer.trim()) {
        processLine(buffer);
      }

    } catch (error) {
      console.error('Error:', error);
      setMessages(prev => [...prev, { role: 'assistant', content: 'Error: ' + error.message }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-screen bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100 font-sans">
      <UploadModal isOpen={isUploadOpen} onClose={() => setIsUploadOpen(false)} />

      {/* Sidebar */}
      <div className="w-64 border-r border-gray-200 dark:border-gray-800 hidden md:flex flex-col p-4 bg-gray-50 dark:bg-gray-950">
        <div className="flex items-center gap-2 mb-6 px-2">
          <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center text-white">
            <Bot size={20} />
          </div>
          <h1 className="font-bold text-xl">Case RAG</h1>
        </div>

        <button
          onClick={() => setIsUploadOpen(true)}
          disabled={ingesting}
          className={`mb-6 flex items-center gap-2 w-full px-4 py-2 border rounded-lg text-sm font-medium transition-colors shadow-sm ${ingesting
              ? 'bg-gray-100 text-gray-400 border-gray-200 cursor-not-allowed'
              : 'bg-white dark:bg-gray-900 border-gray-200 dark:border-gray-800 hover:border-blue-500 dark:hover:border-blue-500'
            }`}
        >
          <Plus size={16} className={ingesting ? "text-gray-400" : "text-blue-500"} />
          <span>{ingesting ? 'Ingesting...' : 'Upload Case PDF'}</span>
        </button>

        <div className="flex-1 overflow-y-auto">
          <div className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2 px-2">History</div>
          <div className="text-sm text-gray-500 px-2 italic">No history yet</div>
        </div>
      </div>

      <div className="flex-1 flex flex-col h-full relative">
        <div className="flex-1 overflow-y-auto scroll-smooth">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center p-8 text-gray-500">
              <div className="w-16 h-16 bg-gray-100 dark:bg-gray-800 rounded-2xl flex items-center justify-center mb-4">
                <Bot size={32} className="text-blue-600" />
              </div>
              <h2 className="text-2xl font-semibold mb-2 text-gray-800 dark:text-gray-200">Welcome to Case RAG</h2>
              <p className="max-w-md">Ask questions about your MBA cases. I can analyze issues, recall facts, and provide citations.</p>
            </div>
          ) : (
            <div className="flex flex-col pb-4 min-h-0">
              {messages.map((msg, idx) => (
                <ChatMessage key={idx} {...msg} />
              ))}
              {loading && (
                <div className="p-6 flex gap-4 animate-in fade-in duration-300">
                  <div className="w-8 h-8 rounded-full bg-blue-600 flex items-center justify-center shrink-0 animate-pulse">
                    <div className="w-2 h-2 bg-white rounded-full"></div>
                  </div>
                  <div className="flex items-center text-gray-500">Thinking...</div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {ingesting && (
          <div className="absolute bottom-20 left-0 right-0 flex justify-center pointer-events-none">
            <div className="bg-blue-600 text-white px-4 py-2 rounded-full shadow-lg text-sm font-medium animate-pulse flex items-center gap-2">
              <div className="w-2 h-2 bg-white rounded-full animate-bounce"></div>
              Ingesting new documents... please wait
            </div>
          </div>
        )}
        {pendingIngest && !ingesting && (
          <div className="absolute bottom-20 left-0 right-0 flex justify-center pointer-events-none">
            <div className="bg-amber-500 text-white px-4 py-2 rounded-full shadow-lg text-sm font-medium flex items-center gap-2">
              <div className="w-2 h-2 bg-white rounded-full"></div>
              Ingestion queued. It will start shortly.
            </div>
          </div>
        )}

        <ChatInput
          onSend={handleSend}
          disabled={loading || ingesting}
          debugMode={debugMode}
          onToggleDebug={() => setDebugMode(v => !v)}
        />

      </div>
    </div>
  );
}

export default App;
