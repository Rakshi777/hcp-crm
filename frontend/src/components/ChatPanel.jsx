import { useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { sendChatMessage } from "../redux/interactionSlice";

export default function ChatPanel() {
  const dispatch = useDispatch();
  const { chatMessages, status } = useSelector((s) => s.interaction);
  const [draft, setDraft] = useState("");

  const send = () => {
    if (!draft.trim()) return;
    dispatch(sendChatMessage(draft));
    setDraft("");
  };

  return (
    <div className="panel chat-panel">
      <h2>🤖 AI Assistant — Log interaction via chat</h2>
      <div className="chat-messages">
        {chatMessages.map((m, i) => (
          <div key={i} className={`chat-bubble ${m.role}`}>
            {m.content}
          </div>
        ))}
        {status === "loading" && (
          <div className="chat-bubble assistant">Thinking…</div>
        )}
      </div>
      <div className="chat-input">
        <textarea
          placeholder="Describe interaction..."
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send();
            }
          }}
        />
        <button className="btn primary" onClick={send}>
          ⚠ Log
        </button>
      </div>
    </div>
  );
}
