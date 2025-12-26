import React, { useState } from "react";
import { createRoot } from "react-dom/client";

function App() {
  const [prompt, setPrompt] = useState("");
  const [answer, setAnswer] = useState("");
  const [context, setContext] = useState([]);
  const [uploading, setUploading] = useState(false);

  const chat = async () => {
    setAnswer("...");
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({ prompt })
    });
    const data = await res.json();
    setAnswer(data.answer);
    setContext(data.context || []);
  };

  const ingest = async (files) => {
    setUploading(true);
    const form = new FormData();
    for (const f of files) form.append("files", f);
    await fetch("/api/ingest", { method: "POST", body: form });
    setUploading(false);
    alert("Ingest complete");
  };

  return (
    <div style={{maxWidth: 800, margin: "2rem auto", fontFamily: "sans-serif"}}>
      <h2>GenAI Chat with RAG</h2>

      <div style={{marginBottom: "1rem"}}>
        <input type="file" multiple onChange={(e) => ingest(e.target.files)} />
        {uploading && <span> Uploading...</span>}
      </div>

      <textarea
        rows={5}
        style={{width: "100%"}}
        value={prompt}
        onChange={(e) => setPrompt(e.target.value)}
        placeholder="Ask a question..."
      />
      <button onClick={chat} style={{marginTop: "0.5rem"}}>Send</button>

      <h3>Answer</h3>
      <pre style={{background: "#f7f7f7", padding: "1rem"}}>{answer}</pre>

      <h4>Context (top-k)</h4>
      <ul>
        {context.map((c, i) => <li key={i}><pre>{c}</pre></li>)}
      </ul>
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
