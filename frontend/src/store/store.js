import { configureStore } from '@reduxjs/toolkit';
import interactionReducer from './interactionSlice';

/**
 * Redux Store Configuration
 * Combines all application state slices.
 */
export const store = configureStore({
  reducer: {
    interaction: interactionReducer,
  },
});
