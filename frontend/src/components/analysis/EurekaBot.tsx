import { Bot, Loader2, Send, Sparkles, X } from "lucide-react";
import { useState } from "react";
import { apiClient } from "@/lib/api-client";
import { cn } from "@/lib/utils";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
}

const SUGGESTED_QUESTIONS = [
  "What is the main topic discussed?",
  "What deadlines or action items were mentioned?",
  "Describe the acoustic environment and speaker tone.",
];

export function EurekaBot({ jobId }: { jobId: string }) {
  const [isOpen, setIsOpen] = useState(false);
  const [input, setInput] = useState("");
  const [isAsking, setIsAsking] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      text: "Hi! I'm Eureka. Ask me anything about the uploaded audio — I understand both the spoken words and acoustic context.",
    },
  ]);

  const sendQuestion = async (questionText: string) => {
    const trimmed = questionText.trim();
    if (!trimmed || isAsking) return;

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      text: trimmed,
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setIsAsking(true);

    try {
      const res = await apiClient.askEureka(jobId, trimmed);
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          text: res.answer,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: "assistant",
          text:
            err instanceof Error
              ? `Could not get an answer: ${err.message}`
              : "Eureka-Audio-Instruct could not answer right now.",
        },
      ]);
    } finally {
      setIsAsking(false);
    }
  };

  return (
    <div className="fixed right-6 bottom-6 z-40 flex flex-col items-end gap-3">
      {isOpen && (
        <div className="flex h-[460px] w-[360px] max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-xl border border-[#2A4230] bg-white shadow-2xl dark:border-[#76E05E]/35 dark:bg-[#090D0A]">
          {/* Header */}
          <div className="flex items-center justify-between border-b border-emerald-100 bg-emerald-50/80 px-4 py-3 dark:border-[#1B2A1E] dark:bg-[#0D150F]">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-[#76E05E] text-[#050806]">
                <Bot className="h-4 w-4" />
              </div>
              <div>
                <p className="text-sm font-semibold text-slate-900 dark:text-white">Eureka</p>
                <p className="text-[11px] text-emerald-700 dark:text-[#76E05E]">
                  Audio Intelligence Q&A
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setIsOpen(false)}
              aria-label="Close Eureka Bot"
              className="rounded-md p-1 text-slate-500 hover:bg-slate-200/60 hover:text-slate-900 dark:text-zinc-400 dark:hover:bg-[#17231A] dark:hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {/* Messages */}
          <div className="flex-1 space-y-3 overflow-y-auto p-4">
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={cn(
                  "max-w-[88%] rounded-lg px-3 py-2 text-xs leading-relaxed",
                  msg.role === "user"
                    ? "ml-auto bg-[#76E05E] font-medium text-[#050806]"
                    : "border border-slate-200 bg-slate-50 text-slate-800 dark:border-[#1D2A20] dark:bg-[#0F1611] dark:text-zinc-200"
                )}
              >
                {msg.text}
              </div>
            ))}

            {isAsking && (
              <div className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600 dark:border-[#1D2A20] dark:bg-[#0F1611] dark:text-zinc-400">
                <Loader2 className="h-3.5 w-3.5 animate-spin text-[#76E05E]" />
                Eureka is analyzing the audio…
              </div>
            )}

            {messages.length === 1 && !isAsking && (
              <div className="space-y-1.5 pt-1">
                <p className="text-[10px] font-medium tracking-wider text-slate-400 uppercase dark:text-zinc-500">
                  Suggested questions
                </p>
                {SUGGESTED_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => sendQuestion(q)}
                    className="flex w-full items-center gap-1.5 rounded-md border border-emerald-200/80 bg-emerald-50/40 px-2.5 py-1.5 text-left text-[11px] text-slate-700 transition-colors hover:border-[#76E05E] hover:bg-emerald-50 dark:border-[#1E2E22] dark:bg-[#0B120D] dark:text-zinc-300 dark:hover:border-[#76E05E]/60"
                  >
                    <Sparkles className="h-3 w-3 shrink-0 text-[#45A834] dark:text-[#76E05E]" />
                    {q}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Input */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendQuestion(input);
            }}
            className="flex items-center gap-2 border-t border-slate-200 bg-white p-3 dark:border-[#1B2A1E] dark:bg-[#0B100C]"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask Eureka about this audio…"
              disabled={isAsking}
              className="flex-1 rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-[#76E05E] focus:outline-none dark:border-[#223226] dark:bg-[#060807] dark:text-white dark:placeholder:text-zinc-500"
            />
            <button
              type="submit"
              disabled={isAsking || !input.trim()}
              aria-label="Send question"
              className="inline-flex h-8 w-8 items-center justify-center rounded-md bg-[#76E05E] text-[#050806] transition-colors hover:bg-[#89EC72] disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5" />
            </button>
          </form>
        </div>
      )}

      {/* Floating Green Bot Trigger */}
      <button
        type="button"
        onClick={() => setIsOpen((prev) => !prev)}
        className="group flex items-center gap-2.5 rounded-full bg-[#76E05E] px-4 py-3 text-sm font-semibold text-[#050806] shadow-[0_8px_30px_rgba(118,224,94,0.4)] transition-all hover:scale-105 hover:bg-[#89EC72]"
      >
        <Bot className="h-5 w-5" />
        <span>Eureka</span>
      </button>
    </div>
  );
}
