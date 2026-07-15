import { createSlice, createAsyncThunk } from '@reduxjs/toolkit';
import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

// Default initial state for form fields
const initialFormData = {
  hcp_name: '',
  interaction_type: '',
  date: '',
  time: '',
  attendees: '',
  topics_discussed: '',
  materials_shared: '',
  sentiment: '',
  outcomes: '',
  follow_up_actions: '',
  summary: ''
};

// Async Thunk: Send user message to LangGraph backend agent
export const sendMessageToAgent = createAsyncThunk(
  'interaction/sendMessageToAgent',
  async ({ message, currentFormData }, { rejectWithValue }) => {
    try {
      const response = await axios.post(`${API_BASE_URL}/chat`, {
        message: message,
        current_form_data: currentFormData
      });
      return response.data; // { reply, extracted_data, tool_used }
    } catch (error) {
      return rejectWithValue(
        error.response?.data?.detail || 'Failed to connect to AI server. Check backend terminal.'
      );
    }
  }
);

// Async Thunk: Save verified interaction to database
export const saveInteractionToDb = createAsyncThunk(
  'interaction/saveInteractionToDb',
  async (formData, { rejectWithValue }) => {
    try {
      const response = await axios.post(`${API_BASE_URL}/save-interaction`, formData);
      return response.data;
    } catch (error) {
      return rejectWithValue(
        error.response?.data?.detail || 'Failed to save interaction to database.'
      );
    }
  }
);

// Async Thunk: Fetch saved interaction logs from database
export const fetchSavedInteractions = createAsyncThunk(
  'interaction/fetchSavedInteractions',
  async (_, { rejectWithValue }) => {
    try {
      const response = await axios.get(`${API_BASE_URL}/interactions`);
      return response.data;
    } catch (error) {
      return rejectWithValue(error.response?.data?.detail || 'Failed to fetch interaction history.');
    }
  }
);

const interactionSlice = createSlice({
  name: 'interaction',
  initialState: {
    formData: initialFormData,
    messages: [
      {
        id: 1,
        sender: 'ai',
        text: 'Hello! I am your AI Assistant. Describe your meeting details here (e.g., "Met Dr. Smith today at Apollo, discussed CardioVasc Pro, positive sentiment, shared brochure") or ask for history/help.',
        tool_used: null,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      }
    ],
    lastToolUsed: '',
    isLoading: false,
    isSaving: false,
    saveSuccess: false,
    savedHistory: [],
    error: null
  },
  reducers: {
    resetForm: (state) => {
      state.formData = initialFormData;
      state.saveSuccess = false;
    },
    clearError: (state) => {
      state.error = null;
    }
  },
  extraReducers: (builder) => {
    builder
      // Chat message state logic
      .addCase(sendMessageToAgent.pending, (state, action) => {
        state.isLoading = true;
        state.error = null;
        // Append user prompt immediately to UI
        state.messages.push({
          id: Date.now(),
          sender: 'user',
          text: action.meta.arg.message,
          tool_used: null,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        });
      })
      .addCase(sendMessageToAgent.fulfilled, (state, action) => {
        state.isLoading = false;
        const { reply, extracted_data, tool_used } = action.payload;

        // Merge: only overwrite existing fields if AI returned a non-empty value
        // This prevents empty AI defaults from wiping out previously set form data
        const mergedData = { ...state.formData };
        Object.keys(extracted_data).forEach((key) => {
          if (extracted_data[key] !== '' && extracted_data[key] !== null && extracted_data[key] !== undefined) {
            mergedData[key] = extracted_data[key];
          }
        });
        state.formData = mergedData;
        state.lastToolUsed = tool_used;

        // Append AI reply with tool execution metadata badge
        state.messages.push({
          id: Date.now() + 1,
          sender: 'ai',
          text: reply,
          tool_used: tool_used,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        });
      })
      .addCase(sendMessageToAgent.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload;
      })

      // Save interaction state logic
      .addCase(saveInteractionToDb.pending, (state) => {
        state.isSaving = true;
        state.saveSuccess = false;
      })
      .addCase(saveInteractionToDb.fulfilled, (state) => {
        state.isSaving = false;
        state.saveSuccess = true;
      })
      .addCase(saveInteractionToDb.rejected, (state, action) => {
        state.isSaving = false;
        state.error = action.payload;
      })

      // Fetch history logic
      .addCase(fetchSavedInteractions.fulfilled, (state, action) => {
        state.savedHistory = action.payload;
      });
  }
});

export const { resetForm, clearError } = interactionSlice.actions;
export default interactionSlice.reducer;
