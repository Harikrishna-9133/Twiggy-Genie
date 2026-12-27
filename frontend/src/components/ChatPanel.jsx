import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Send,
  ShieldCheck,
  Sparkles,
  User,
  Wrench,
  XCircle,
} from "lucide-react";

const QUICK_PROMPTS = [
  "Find spicy vegetarian food under ₹300",
  "Show me biryani restaurants",
  "View my cart",
  "Find Jain-friendly food",
  "Track my latest order",
];

function ToolTraceCard({ event }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <div className={`tool-trace ${event.success ? "tool-ok" : "tool-err"}`}>
      <button type="button" className="tool-trace-head" onClick={() => setExpanded((v) => !v)}>
        <Wrench size={12} />
        <span className="tool-name">{event.tool}</span>
        {event.success ? (
          <CheckCircle2 size={13} className="tool-status-icon" />
        ) : (
          <XCircle size={13} className="tool-status-icon" />
        )}
        {expanded ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
      </button>
      {expanded && (
        <div className="tool-trace-body">
          {event.arguments && (
            <div>
              <small>Arguments</small>
              <pre>{JSON.stringify(event.arguments, null, 2)}</pre>
            </div>
          )}
          {event.result && (
            <div>
              <small>Result</small>
              <pre>{JSON.stringify(event.result, null, 2)}</pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function ChatPanel({
  messages,
  onSendMessage,
  loading,
  statusText,
  apiError,
  onClearChat,
}) {
  const [input, setInput] = useState("");
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim() || loading) return;
    onSendMessage(input.trim());
    setInput("");
  };

  return (
    <aside className="assistant-panel">
      <div className="assistant-header">
        <div className="assistant-avatar"><Bot size={21} /></div>
        <div>
          <h3>Genie AI Assistant</h3>
          <span><i /> {loading ? statusText || "Thinking..." : "Streaming + MCP ready"}</span>
        </div>
        <button className="clear-chat-btn" onClick={onClearChat} title="New conversation">
          New
        </button>
      </div>

      <div className="chat-messages">
        <AnimatePresence initial={false}>
          {messages.map((item, index) => (
            <motion.div
              key={item.id || index}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              className={`chat-message ${item.role === "user" ? "user-message" : "bot-message"}`}
            >
              <span className="message-avatar">
                {item.role === "user" ? <User size={14} /> : <Bot size={14} />}
              </span>
              <div className="message-content-wrap">
                {item.tools?.length > 0 && (
                  <div className="tool-trace-list">
                    {item.tools.map((evt, idx) => (
                      <ToolTraceCard key={`${evt.tool}-${idx}`} event={evt} />
                    ))}
                  </div>
                )}
                <div className="message-bubble">
                  {item.text || (item.streaming ? "..." : "")}
                  {item.streaming && <span className="stream-cursor">▌</span>}
                  {item.source && (
                    <small className="source-label">
                      <Sparkles size={10} />{" "}
                      {item.source === "gemini"
                        ? "Gemini AI"
                        : item.source === "security_guardrail"
                        ? "Security Guardrail"
                        : "Rule-based NLU"}
                    </small>
                  )}
                </div>
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
        {loading && !messages.some((m) => m.streaming) && (
          <div className="chat-message bot-message">
            <span className="message-avatar"><Bot size={14} /></span>
            <div className="message-bubble typing"><span /><span /><span /></div>
          </div>
        )}
        <div ref={endRef} />
      </div>

      <div className="quick-prompts">
        <small>TRY ASKING</small>
        <div className="quick-prompt-grid">
          {QUICK_PROMPTS.map((prompt) => (
            <button
              key={prompt}
              onClick={() => onSendMessage(prompt)}
              disabled={loading}
            >
              <span>{prompt}</span>
              <ArrowRight size={12} />
            </button>
          ))}
        </div>
      </div>

      {apiError && <div className="api-error">Connection issue: {apiError}</div>}

      <form className="chat-form" onSubmit={handleSubmit}>
        <input
          id="chat-input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask Genie to find, cart, preview, or track..."
          disabled={loading}
        />
        <button type="submit" disabled={!input.trim() || loading} aria-label="Send message">
          <Send size={17} />
        </button>
      </form>
      <p className="chat-disclaimer">
        <ShieldCheck size={12} /> Safe MCP execution • Confirmation required before every order
      </p>
    </aside>
  );
}
