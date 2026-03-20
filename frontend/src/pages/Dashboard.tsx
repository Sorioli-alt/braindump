import { useState, useEffect } from "react";
import { useAuth } from "../auth/AuthProvider";
import { api } from "../api/client";
import CaptureInput from "../components/CaptureInput";
import CategoryTiles from "../components/CategoryTiles";

export default function Dashboard() {
  const { signOut } = useAuth();
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(true);

  const loadDashboard = async () => {
    try {
      const data = await api.getDashboard();
      setCounts(data.counts);
    } catch (err) {
      console.error("Failed to load dashboard:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  return (
    <div className="min-h-screen max-w-lg mx-auto px-4 py-6">
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-xl font-bold text-sky-400">BrainDump</h1>
        <button
          onClick={signOut}
          className="text-sm text-gray-500 hover:text-gray-300"
        >
          Sign out
        </button>
      </div>

      <div className="space-y-4">
        <CaptureInput onCapture={loadDashboard} />

        {loading ? (
          <p className="text-center text-gray-500">Loading...</p>
        ) : (
          <CategoryTiles counts={counts} />
        )}
      </div>
    </div>
  );
}
