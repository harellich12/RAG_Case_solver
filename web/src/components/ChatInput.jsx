import React, { useState, useRef } from 'react';
import { Send, Paperclip } from 'lucide-react';

export function ChatInput({ onSend, disabled, debugMode, onToggleDebug }) {
    const [input, setInput] = useState('');
    const textareaRef = useRef(null);

    const handleSubmit = (e) => {
        e.preventDefault();
        if (input.trim() && !disabled) {
            onSend(input);
            setInput('');
            if (textareaRef.current) {
                textareaRef.current.style.height = 'auto';
            }
        }
    };

    const handleKeyDown = (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSubmit(e);
        }
    };

    const handleInput = (e) => {
        const target = e.target;
        target.style.height = 'auto';
        target.style.height = `${Math.min(target.scrollHeight, 128)}px`;
        setInput(target.value);
    };

    return (
        <div className="p-4 border-t border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900">
            <form onSubmit={handleSubmit} className="max-w-7xl mx-auto relative flex items-end gap-2 bg-gray-100 dark:bg-gray-800 rounded-xl p-2 border border-transparent focus-within:border-blue-500 transition-colors">
                <button type="button" className="p-2 text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200 transition-colors" title="Upload file (coming soon)">
                    <Paperclip size={20} />
                </button>
                <textarea
                    ref={textareaRef}
                    value={input}
                    onChange={handleInput}
                    onKeyDown={handleKeyDown}
                    placeholder="Ask a question about your cases..."
                    className="flex-1 bg-transparent border-none focus:ring-0 resize-none max-h-32 py-2 text-gray-900 dark:text-white placeholder-gray-500 outline-none"
                    rows={1}
                    style={{ minHeight: '24px' }}
                />
                <button
                    type="submit"
                    disabled={!input.trim() || disabled}
                    className="p-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                    <Send size={18} />
                </button>
            </form>
            <div className="flex items-center justify-center gap-3 text-xs text-gray-400 mt-2">
                <span>AI can make mistakes. Check citations.</span>
                {typeof onToggleDebug === 'function' && (
                    <button
                        type="button"
                        onClick={onToggleDebug}
                        className={`px-2 py-0.5 rounded border transition-colors ${debugMode ? 'border-blue-500 text-blue-600 bg-blue-50' : 'border-gray-300 text-gray-500 hover:text-gray-700 hover:border-gray-400'}`}
                        title="Include retrieval/debug info in responses"
                    >
                        Debug: {debugMode ? 'On' : 'Off'}
                    </button>
                )}
            </div>
        </div>
    );
}
