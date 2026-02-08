import React from 'react';
import ReactMarkdown from 'react-markdown';
import { Bot, User, FileText } from 'lucide-react';
import clsx from 'clsx';

export function ChatMessage({ role, content, citations, debug }) {
    const isUser = role === 'user';

    return (
        <div className={clsx("group flex gap-4 px-4 py-8 md:px-8 transition-colors", isUser ? "bg-white dark:bg-gray-900" : "bg-slate-50 dark:bg-gray-800/50")}>
            <div className={clsx("w-8 h-8 rounded-lg flex items-center justify-center shrink-0 shadow-sm", isUser ? "bg-white border border-gray-200 dark:bg-gray-800 dark:border-gray-700" : "bg-blue-600 text-white")}>
                {isUser ? <User size={16} className="text-gray-500" /> : <Bot size={18} />}
            </div>
            <div className="flex-1 max-w-7xl">
                <div className="prose prose-slate dark:prose-invert max-w-none text-[15px] leading-8 space-y-6">
                    <ReactMarkdown>{content}</ReactMarkdown>
                </div>
                {citations && citations.length > 0 && (
                    <div className="mt-6 pt-4 border-t border-gray-100 dark:border-gray-700/50">
                        <div className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-3">Sources</div>
                        <div className="flex flex-wrap gap-2">
                            {citations.map((cite, i) => (
                                <div key={i} className="flex items-center gap-1.5 text-xs bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-md px-2.5 py-1.5 text-gray-600 dark:text-gray-300 shadow-sm hover:shadow-md transition-shadow cursor-default">
                                    <FileText size={12} className="text-blue-500" />
                                    <span className="font-medium">{cite}</span>
                                </div>
                            ))}
                        </div>
                    </div>
                )}
                {debug && (
                    <div className="mt-4 pt-3 border-t border-gray-100 dark:border-gray-700/50">
                        <div className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">Debug</div>
                        <pre className="text-xs bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-md p-3 overflow-auto">
                            {JSON.stringify(debug, null, 2)}
                        </pre>
                    </div>
                )}
            </div>
        </div>
    );
}
