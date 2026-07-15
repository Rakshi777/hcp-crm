import { createSlice, createAsyncThunk } from "@reduxjs/toolkit";

const API_BASE = "http://localhost:8000";

export const sendChatMessage = createAsyncThunk(
  "interaction/sendChatMessage",
async (message, { getState }) => {
    const history = getState().interaction.chatMessages.map((m) => ({
      role: m.role === "assistant" ? "assistant" : "user",
      content: m.content,
    }));
  
    const res = await fetch(`${API_BASE}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, history }),
    });
    return res.json();
  }
);

export const submitForm = createAsyncThunk(
  "interaction/submitForm",
  async (form) => {
    const res = await fetch(`${API_BASE}/interactions/from-form`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(form),
    });
    return res.json();
  }
);

const initialState = {
  form: {
    hcpName: "",
    interactionType: "Meeting",
    date: "",
    time: "",
    attendees: "",
    topicsDiscussed: "",
    sentiment: "neutral",
    outcomes: "",
    followUpActions: "",
  },
  materialsShared: [],
  samplesDistributed: [],
  chatMessages: [
    {
      role: "assistant",
      content:
        'Log interaction details here (e.g., "Met Dr. Smith, discussed Product X efficacy, positive sentiment, shared brochure") or ask for help.',
    },
  ],
  aiSuggestedFollowUps: [
    "Schedule follow-up meeting in 2 weeks",
    "Send OncoBoost Phase III PDF",
    "Add Dr. Sharma to advisory board invite list",
  ],
  status: "idle",
};

const interactionSlice = createSlice({
  name: "interaction",
  initialState,
  reducers: {
    updateField(state, action) {
      const { field, value } = action.payload;
      state.form[field] = value;
    },
    addMaterial(state, action) {
      state.materialsShared.push(action.payload);
    },
    addSample(state, action) {
      state.samplesDistributed.push(action.payload);
    },
    resetForm(state) {
      state.form = initialState.form;
      state.materialsShared = [];
      state.samplesDistributed = [];
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(sendChatMessage.pending, (state, action) => {
        state.chatMessages.push({ role: "user", content: action.meta.arg });
        state.status = "loading";
      })
      .addCase(sendChatMessage.fulfilled, (state, action) => {
        state.chatMessages.push({
          role: "assistant",
          content: action.payload.reply,
        });

        // Auto-fill the structured form from whatever the agent extracted,
        // so a rep who logged the visit by chat sees it reflected on the
        // left-hand form without retyping anything.
        const extracted = action.payload.extracted_fields;
        if (extracted) {
          if (extracted.hcp_name) state.form.hcpName = extracted.hcp_name;
          if (extracted.topics_discussed)
            state.form.topicsDiscussed = extracted.topics_discussed;
          if (extracted.sentiment) state.form.sentiment = extracted.sentiment;
          if (extracted.outcomes) state.form.outcomes = extracted.outcomes;
          if (Array.isArray(extracted.follow_up_actions)) {
            state.form.followUpActions = extracted.follow_up_actions.join("\n");
            state.aiSuggestedFollowUps = extracted.follow_up_actions;
          }
          if (Array.isArray(extracted.materials_shared)) {
            state.materialsShared = extracted.materials_shared;
          }
          if (Array.isArray(extracted.samples_distributed)) {
            state.samplesDistributed = extracted.samples_distributed;
          }
        }
        state.status = "idle";
      })
      .addCase(submitForm.fulfilled, (state) => {
        state.status = "idle";
      });
  },
});

export const { updateField, addMaterial, addSample, resetForm } =
  interactionSlice.actions;
export default interactionSlice.reducer;
