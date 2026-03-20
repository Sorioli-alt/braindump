import { useState } from "react";
import { api } from "../api/client";

interface CaptureInputProps {
  onCapture?: () => void;
}

export default function CaptureInput({ onCapture }: CaptureInputProps) {
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [confirmation, setConfirmation] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!text.trim() || loading) return;

    setLoading(true);
    setConfirmation("");

    try {
      const result = await api.capture(text.trim());
      setConfirmation(result.message);
      setText("");
      onCapture?.();
      setTimeout(() => setConfirmation(""), 4000);
    } catch (err: any) {
      setConfirmation(`Error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-gray-900 rounded-xl p-6 text-center">
      <p className="text-gray-400 mb-3">What's on your mind?</p>
      <form onSubmit={handleSubmit}>
        <input
          type="text"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Type anything..."
          className="w-full px-4 py-3 bg-gray-800 rounded-full text-gray-100 placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-sky-400"
          disabled={loading}
        />
        <div className="flex gap-2 mt-3 justify-center">
          <button
            type="submit"
            disabled={loading || !text.trim()}
            className="px-4 py-1.5 text-sm bg-sky-400/15 text-sky-400 rounded-full hover:bg-sky-400/25 disabled:opacity-50"
          >
            {loading ? "Thinking..." : "Dump it"}
          </button>
        </div>
      </form>
      {confirmation && (
        <p className="mt-3 text-sm text-green-400 animate-pulse">
          {confirmation}
        </p>
      )}
    </div>
  );
}
