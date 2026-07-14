import React, { useState, useRef, useEffect } from 'react';
import { useSelector, useDispatch } from 'react-redux';
import { sendMessageToAgent } from '../store/interactionSlice';
import { Bot, Send, User, Sparkles, Zap } from 'lucide-react';

/**
 * ChatPanel Component (Right Panel)
 * AI Conversational Interface — drives ALL changes to the left-side form.
 * The user types natural language here; LangGraph routes to the correct tool.
 */

// Quick-start example prompts shown as clickable chips
const EXAMPLE_PROMPTS = [
  {
    label: "📋 Log Meeting",
    text: "Today I met Dr. Smith at Apollo Hospital. We discussed CardioVasc Pro efficacy and safety. The sentiment was positive and I shared the product brochure."
  },
  {
    label: "✏️ Edit Field",
    text: "Sorry, the doctor's name was actually Dr. John and the sentiment was negative."
  },
  {
    label: "🔍 Search History",
    text: "Show previous interactions with Dr. Smith"
  },
  {
    label: "⚠️ Validate Info",
    text: "I met a doctor today but I'm not sure about some details — can you check what's missing?"
  },
  {
    label: "🎯 Next Actions",
    text: "The doctor requested clinical trial evidence. What should I do next?"
  }
];

const ChatPanel = () => {
  const dispatch = useDispatch();
  const { messages, isLoading, formData } = useSelector((state) => state.interaction);
  const [inputMessage, setInputMessage] = useState('');
  const chatBottomRef = useRef(null);

  // Auto-scroll to bottom whenever a new message arrives
  useEffect(() => {
    chatBottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  const handleSend = (textToSend = null) => {
    const text = textToSend || inputMessage;
    if (!text.trim() || isLoading) return;

    dispatch(sendMessageToAgent({
      message: text,
      currentFormData: formData
    }));

    // Clear the input box only if the user typed (not clicked a chip)
    if (!textToSend) setInputMessage('');
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="chat-panel-container">

      {/* ── Panel Header ── */}
      <div className="chat-header">
        <div className="chat-header-info">
          <div className="ai-avatar-badge">
            <Bot size={22} />
          </div>
          <div>
            <h3 className="chat-title">AI Assistant</h3>
            <p className="chat-subtitle">
              Type your meeting notes here — the form on the left updates automatically
            </p>
          </div>
        </div>
      </div>

      {/* ── Quick-Start Example Chips ── */}
      <div className="example-chips-bar">
        <span className="chips-label">
          <Zap size={12} /> Try an example:
        </span>
        <div className="chips-row">
          {EXAMPLE_PROMPTS.map((chip) => (
            <button
              key={chip.label}
              className="chip-btn"
              onClick={() => handleSend(chip.text)}
              disabled={isLoading}
              title={chip.text}
            >
              {chip.label}
            </button>
          ))}
        </div>
      </div>

      {/* ── Message Feed ── */}
      <div className="chat-messages-feed">
        {messages.map((msg) => (
          <div key={msg.id} className={`message-row ${msg.sender}`}>
            <div className="message-avatar">
              {msg.sender === 'ai' ? <Bot size={16} /> : <User size={16} />}
            </div>

            <div className="message-bubble-wrapper">
              {/* Tool badge — shows which LangGraph tool was executed */}
              {msg.tool_used && (
                <div className="tool-execution-tag">
                  <Sparkles size={11} /> Executed: {msg.tool_used}
                </div>
              )}

              <div className="message-bubble">
                <p className="message-text">{msg.text}</p>
                <span className="message-time">{msg.timestamp}</span>
              </div>
            </div>
          </div>
        ))}

        {/* Typing indicator while LangGraph + Groq is processing */}
        {isLoading && (
          <div className="message-row ai">
            <div className="message-avatar"><Bot size={16} /></div>
            <div className="message-bubble loading-bubble">
              <span className="dot"></span>
              <span className="dot"></span>
              <span className="dot"></span>
              <span className="loading-text">LangGraph routing · Groq processing...</span>
            </div>
          </div>
        )}

        <div ref={chatBottomRef} />
      </div>

      {/* ── Input Area ── */}
      <div className="chat-input-area">
        <textarea
          className="chat-textarea"
          rows={2}
          placeholder='Describe your meeting (e.g. "Today I met Dr. Smith at Apollo, discussed CardioVasc Pro, positive sentiment...")'
          value={inputMessage}
          onChange={(e) => setInputMessage(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={isLoading}
        />
        <button
          className="btn-send-message"
          onClick={() => handleSend()}
          disabled={isLoading || !inputMessage.trim()}
          title="Send message to AI"
        >
          <Send size={18} />
        </button>
      </div>

    </div>
  );
};

export default ChatPanel;
