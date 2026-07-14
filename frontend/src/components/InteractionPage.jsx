import React, { useState, useEffect } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import InteractionForm from './InteractionForm';
import ChatPanel from './ChatPanel';
import { fetchSavedInteractions, clearError } from '../store/interactionSlice';
import { Database, Sparkles, RefreshCw, X, CheckCircle } from 'lucide-react';

/**
 * InteractionPage Component
 * Provides the main Split-Screen Layout replicating the assessment design requirement.
 */
const InteractionPage = () => {
  const dispatch = useDispatch();
  const { savedHistory, error, saveSuccess } = useSelector((state) => state.interaction);
  const [showHistoryModal, setShowHistoryModal] = useState(false);

  useEffect(() => {
    dispatch(fetchSavedInteractions());
  }, [dispatch, saveSuccess]);

  return (
    <div className="page-wrapper">
      {/* Top Navigation Header */}
      <header className="top-header">
        <div className="header-brand">
          <div className="brand-icon">
            <Sparkles className="icon-pulse" size={20} />
          </div>
          <div>
            <h1 className="header-title">Log HCP Interaction</h1>
            <p className="header-subtitle">AI-First Pharma CRM System • Powered by LangGraph & Groq</p>
          </div>
        </div>

        <div className="header-actions">
          <button 
            className="btn-history" 
            onClick={() => setShowHistoryModal(true)}
          >
            <Database size={16} />
            View Saved Logs ({savedHistory.length})
          </button>
        </div>
      </header>

      {/* Global Error Banner */}
      {error && (
        <div className="error-banner">
          <span>⚠️ {error}</span>
          <button onClick={() => dispatch(clearError())}><X size={14} /></button>
        </div>
      )}

      {/* Main Split-Screen Workspace */}
      <main className="split-layout">
        {/* LEFT PANEL: Read-only Structured Form */}
        <section className="left-panel">
          <InteractionForm />
        </section>

        {/* RIGHT PANEL: AI Assistant Chat */}
        <section className="right-panel">
          <ChatPanel />
        </section>
      </main>

      {/* Database History Modal Drawer */}
      {showHistoryModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3><Database size={18} /> Database Interaction History</h3>
              <button className="btn-close" onClick={() => setShowHistoryModal(false)}>
                <X size={20} />
              </button>
            </div>
            <div className="modal-body">
              {savedHistory.length === 0 ? (
                <p className="empty-text">No saved interactions in database yet.</p>
              ) : (
                <div className="history-list">
                  {savedHistory.map((item) => (
                    <div key={item.id} className="history-card">
                      <div className="history-card-header">
                        <span className="hcp-badge">{item.hcp_name}</span>
                        <span className="type-badge">{item.interaction_type || 'N/A'}</span>
                        <span className="date-tag">{item.date} {item.time}</span>
                      </div>
                      <div className="history-details">
                        <p><strong>Topics:</strong> {item.topics_discussed || 'N/A'}</p>
                        <p><strong>Sentiment:</strong> <span className={`sentiment-${(item.sentiment || 'neutral').toLowerCase()}`}>{item.sentiment || 'N/A'}</span></p>
                        <p><strong>Materials:</strong> {item.materials_shared || 'None'}</p>
                        <p><strong>Follow-up:</strong> {item.follow_up_actions || 'None'}</p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default InteractionPage;
