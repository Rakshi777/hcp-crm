import InteractionForm from "./components/InteractionForm";
import ChatPanel from "./components/ChatPanel";

export default function App() {
  return (
    <div className="app-shell">
      <div className="app-header">
        <span className="eyebrow">AI-First CRM · HCP Module</span>
      </div>
      <h1>Log HCP Interaction</h1>
      <div className="vitals-trace" />
      <div className="layout">
        <InteractionForm />
        <ChatPanel />
      </div>
    </div>
  );
}
