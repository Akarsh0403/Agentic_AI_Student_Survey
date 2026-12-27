// SWE 645 Extra Credit - Agentic Student Survey | Author: Akarsh Reddy Sattu
// Conversational AI Survey Assistant UI with usage guidance, sample CRUD prompts, confirmation controls, and MCP tool logs.
import { useEffect, useRef, useState } from "react";
import { resetAgentSession, sendAgentQuery } from "../api.js";

const SAMPLE_PROMPTS = [
  {
    label: "Create Survey",
    text: "Create a survey for Jane Smith. She liked atmosphere and sports. She heard about the university from friends.",
  },
  {
    label: "Search (Dorms)",
    text: "Show all surveys where students liked dorm rooms.",
  },
  {
    label: "Count Unlikely",
    text: "How many students are unlikely to recommend the school?",
  },
  {
    label: "Update Survey",
    text: "Change John Doe's recommendation to Likely.",
  },
  {
    label: "Delete Survey",
    text: "Delete John Doe's survey.",
  },
];

const INITIAL_MESSAGES = [
  {
    role: "assistant",
    content:
      "Hi! I am the **AI Survey Assistant** powered by **LangGraph + FastMCP**.\n\nAsk me in plain English to **create**, **search**, **update**, or **delete** student surveys — or click any example prompt on the left to get started.",
  },
];

function makeSessionId() {
  return `session-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

// Lightweight inline formatter for **bold** and `code` inside chat bubbles
function renderInline(line) {
  const tokens = line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return tokens.map((tok, i) => {
    if (tok.startsWith("**") && tok.endsWith("**")) {
      return <strong key={i}>{tok.slice(2, -2)}</strong>;
    }
    if (tok.startsWith("`") && tok.endsWith("`")) {
      return <code key={i}>{tok.slice(1, -1)}</code>;
    }
    return tok;
  });
}

function FormattedText({ text }) {
  return (
    <div className="ai-msg-text">
      {String(text || "")
        .split("\n")
        .map((line, idx) => (
          <div key={idx} className={line.trim() === "" ? "ai-spacer" : ""}>
            {renderInline(line)}
          </div>
        ))}
    </div>
  );
}

export default function AiAssistant({ onDataMutated }) {
  const [sessionId, setSessionId] = useState(() => makeSessionId());
  const [messages, setMessages] = useState(INITIAL_MESSAGES);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [pendingAction, setPendingAction] = useState(null);
  const [actionLogs, setActionLogs] = useState([]);
  const [error, setError] = useState(null);
  const chatEndRef = useRef(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const sendMessage = async (textToSend) => {
    const trimmed = textToSend.trim();
    if (!trimmed || loading) return;

    setError(null);
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setLoading(true);

    try {
      const data = await sendAgentQuery(trimmed, sessionId);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.response,
          intent: data.intent,
          toolCalls: data.tool_calls || [],
        },
      ]);
      setPendingAction(data.pending_action || null);

      if (Array.isArray(data.tool_calls) && data.tool_calls.length > 0) {
        const timestamp = new Date().toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
        });
        const newEntries = data.tool_calls.map((tc) => ({
          ...tc,
          time: timestamp,
        }));
        setActionLogs((prev) => [...newEntries, ...prev].slice(0, 12));

        const mutated = data.tool_calls.some((tc) =>
          ["create_survey", "update_survey", "delete_survey"].includes(tc.tool)
        );
        if (mutated && onDataMutated) {
          onDataMutated();
        }
      }
    } catch (e) {
      setError(e.message);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `Sorry, I ran into an error contacting the AI Agent: ${e.message}`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    sendMessage(input);
  };

  const handleReset = async () => {
    try {
      await resetAgentSession(sessionId);
    } catch {
      /* ignore reset error if session didn't exist yet */
    }
    setSessionId(makeSessionId());
    setMessages(INITIAL_MESSAGES);
    setPendingAction(null);
    setActionLogs([]);
    setError(null);
  };

  return (
    <div className="ai-layout">
      {/* Left Panel: Instructions, Required Fields & Sample Prompts */}
      <aside className="ai-sidebar">
        <div className="ai-card">
          <h3>AI Survey Assistant</h3>
          <p className="ai-muted">Manage student surveys using natural language.</p>
          <h4>What you can do</h4>
          <ul>
            <li>Create a new survey (multi-turn intake)</li>
            <li>Search, filter &amp; count surveys</li>
            <li>Update existing survey records</li>
            <li>Delete survey records (with safety confirmation)</li>
          </ul>
        </div>

        <div className="ai-card">
          <h4>To create a survey, include:</h4>
          <p className="ai-muted">
            Provide as much as you know — I will ask follow-up questions for anything missing:
          </p>
          <ul className="ai-checklist">
            <li>Full name (first &amp; last)</li>
            <li>Street address, city, state, ZIP</li>
            <li>Phone number &amp; email</li>
            <li>Survey date (YYYY-MM-DD)</li>
            <li>Liked most (students, location, campus, atmosphere, dorm rooms, sports)</li>
            <li>Interest source (friends, television, internet, other)</li>
            <li>Recommendation (Very Likely, Likely, Unlikely)</li>
          </ul>
        </div>

        <div className="ai-card">
          <h4>Example Prompts</h4>
          <p className="ai-muted">Click a prompt to fill the chat box:</p>
          <div className="ai-samples">
            {SAMPLE_PROMPTS.map((p) => (
              <button
                key={p.label}
                type="button"
                className="ai-sample-btn"
                onClick={() => setInput(p.text)}
              >
                <span className="ai-sample-tag">{p.label}</span>
                <span>{p.text}</span>
              </button>
            ))}
          </div>
        </div>
      </aside>

      {/* Main Panel: Chat Conversation, Confirmation Controls, Logs & Input */}
      <section className="ai-main">
        <div className="ai-chat-header">
          <div>
            <strong>Chat Conversation</strong>
            <span className="ai-badge">LangGraph + FastMCP</span>
          </div>
          <button type="button" className="ai-reset-btn" onClick={handleReset} disabled={loading}>
            New Chat
          </button>
        </div>

        {error && <div className="alert error">{error}</div>}

        <div className="ai-messages">
          {messages.map((m, i) => (
            <div key={i} className={`ai-bubble ${m.role}`}>
              <div className="ai-bubble-meta">
                <span>{m.role === "user" ? "You" : "AI Assistant"}</span>
                {m.intent && <span className="ai-intent-pill">intent: {m.intent}</span>}
              </div>
              <FormattedText text={m.content} />
              {m.toolCalls && m.toolCalls.length > 0 && (
                <div className="ai-tool-pills">
                  {m.toolCalls.map((tc, j) => (
                    <span key={j} className="ai-tool-pill">
                      MCP Tool: {tc.tool} ({tc.status})
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}

          {loading && (
            <div className="ai-bubble assistant ai-thinking">
              Thinking and orchestrating MCP tools...
            </div>
          )}
          <div ref={chatEndRef} />
        </div>

        {pendingAction && !loading && (
          <div className="ai-confirm-bar">
            <span>
              Confirmation required for <strong>{pendingAction.toUpperCase()}</strong> action:
            </span>
            <div className="ai-confirm-actions">
              <button
                type="button"
                className="ai-btn-confirm"
                onClick={() => sendMessage("Yes, confirm")}
              >
                Confirm ({pendingAction})
              </button>
              <button
                type="button"
                className="ai-btn-cancel"
                onClick={() => sendMessage("No, cancel")}
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        <form className="ai-input-bar" onSubmit={handleSubmit}>
          <input
            type="text"
            placeholder="Type your request here... (e.g., Show all students who liked dorms)"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={loading}
          />
          <button type="submit" disabled={loading || !input.trim()}>
            {loading ? "Sending..." : "Send"}
          </button>
        </form>

        <div className="ai-logs">
          <div className="ai-logs-title">Recent AI Actions / MCP Tool Logs</div>
          {actionLogs.length === 0 ? (
            <p className="ai-muted">No MCP tools executed yet in this session.</p>
          ) : (
            <ul>
              {actionLogs.map((log, idx) => (
                <li key={idx}>
                  <span className="ai-log-time">[{log.time}]</span>{" "}
                  <code>{log.tool}</code>{" "}
                  <span className={`ai-log-status ${log.status}`}>{log.status}</span>
                  {log.args && Object.keys(log.args).length > 0 && (
                    <span className="ai-log-args"> — {JSON.stringify(log.args)}</span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </div>
  );
}