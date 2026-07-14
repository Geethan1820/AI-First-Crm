import React from 'react';
import { useSelector, useDispatch } from 'react-redux';
import { saveInteractionToDb, resetForm } from '../store/interactionSlice';
import { Lock, Save, CheckCircle, Sparkles, AlertCircle } from 'lucide-react';

/**
 * InteractionForm Component (Left Panel)
 * Displays structured representation of AI-generated CRM data.
 * All fields are READ-ONLY per key business rules.
 */
const InteractionForm = () => {
  const dispatch = useDispatch();
  const { formData, isSaving, saveSuccess, lastToolUsed } = useSelector((state) => state.interaction);

  const handleSave = () => {
    if (!formData.hcp_name || formData.hcp_name.trim() === '') {
      alert('Cannot save: HCP Name is empty. Please provide the doctor name in the AI chat first!');
      return;
    }
    dispatch(saveInteractionToDb(formData));
  };

  const handleNewLog = () => {
    dispatch(resetForm());
  };

  return (
    <div className="interaction-form-container">
      {/* Form Header */}
      <div className="form-header-bar">
        <div>
          <h2 className="form-title">Interaction Details</h2>
          <span className="readonly-badge">
            <Lock size={12} /> Read-Only (AI Auto-Populated)
          </span>
        </div>
        
        {lastToolUsed && (
          <div className="active-tool-indicator">
            <Sparkles size={13} />
            <span>Active Tool: <strong>{lastToolUsed}</strong></span>
          </div>
        )}
      </div>

      {saveSuccess && (
        <div className="save-success-alert">
          <CheckCircle size={18} />
          <span>Interaction successfully saved to database!</span>
          <button className="btn-link" onClick={handleNewLog}>Start New Interaction Log</button>
        </div>
      )}

      {/* Structured Read-Only Inputs Grid */}
      <div className="form-grid">
        {/* HCP Name & Interaction Type */}
        <div className="form-row two-col">
          <div className="form-group">
            <label>HCP Name</label>
            <input
              type="text"
              readOnly
              className="readonly-input"
              placeholder="Auto-populated HCP Name..."
              value={formData.hcp_name || ''}
            />
          </div>

          <div className="form-group">
            <label>Interaction Type</label>
            <input
              type="text"
              readOnly
              className="readonly-input"
              placeholder="e.g. Meeting, Phone Call..."
              value={formData.interaction_type || ''}
            />
          </div>
        </div>

        {/* Date & Time */}
        <div className="form-row two-col">
          <div className="form-group">
            <label>Date</label>
            <input
              type="text"
              readOnly
              className="readonly-input"
              placeholder="YYYY-MM-DD"
              value={formData.date || ''}
            />
          </div>

          <div className="form-group">
            <label>Time</label>
            <input
              type="text"
              readOnly
              className="readonly-input"
              placeholder="e.g. 10:30 AM"
              value={formData.time || ''}
            />
          </div>
        </div>

        {/* Attendees */}
        <div className="form-group full-width">
          <label>Attendees</label>
          <input
            type="text"
            readOnly
            className="readonly-input"
            placeholder="Enter names or list of attendees via AI chat..."
            value={formData.attendees || ''}
          />
        </div>

        {/* Topics Discussed */}
        <div className="form-group full-width">
          <label>Topics Discussed</label>
          <textarea
            readOnly
            rows={3}
            className="readonly-input"
            placeholder="Key discussion points auto-extracted by AI..."
            value={formData.topics_discussed || ''}
          />
        </div>

        {/* Materials Shared & Sentiment */}
        <div className="form-row two-col">
          <div className="form-group">
            <label>Materials Shared / Samples</label>
            <input
              type="text"
              readOnly
              className="readonly-input"
              placeholder="No materials added..."
              value={formData.materials_shared || ''}
            />
          </div>

          <div className="form-group">
            <label>Observed/Inferred HCP Sentiment</label>
            <input
              type="text"
              readOnly
              className={`readonly-input sentiment-field ${formData.sentiment ? formData.sentiment.toLowerCase() : ''}`}
              placeholder="Positive / Neutral / Negative"
              value={formData.sentiment || ''}
            />
          </div>
        </div>

        {/* Outcomes */}
        <div className="form-group full-width">
          <label>Outcomes / Decisions</label>
          <textarea
            readOnly
            rows={2}
            className="readonly-input"
            placeholder="Summary of agreements or outcomes..."
            value={formData.outcomes || ''}
          />
        </div>

        {/* Follow-up Actions */}
        <div className="form-group full-width">
          <label>Follow-up Actions (Recommended / Next Steps)</label>
          <textarea
            readOnly
            rows={2}
            className="readonly-input highlight-field"
            placeholder="Next steps or AI recommended follow-ups..."
            value={formData.follow_up_actions || ''}
          />
        </div>
      </div>

      {/* Form Action Footer */}
      <div className="form-footer">
        <div className="ai-notice">
          <AlertCircle size={14} />
          <span>Review AI extracted details above. Click button to commit record.</span>
        </div>

        <button 
          className="btn-save-interaction" 
          onClick={handleSave}
          disabled={isSaving || !formData.hcp_name}
        >
          <Save size={18} />
          {isSaving ? 'Saving to Database...' : 'Save Interaction'}
        </button>
      </div>
    </div>
  );
};

export default InteractionForm;
