import { useNavigate } from "react-router-dom";

interface CategoryTilesProps {
  counts: Record<string, number>;
}

const CATEGORIES = [
  { key: "task", label: "Tasks", color: "text-pink-400" },
  { key: "learning", label: "Learning", color: "text-green-400" },
  { key: "idea", label: "Ideas", color: "text-orange-400" },
  { key: "habit", label: "Habits", color: "text-purple-400" },
  { key: "project", label: "Projects", color: "text-sky-400" },
  { key: "reminder", label: "Reminders", color: "text-red-400" },
];

export default function CategoryTiles({ counts }: CategoryTilesProps) {
  const navigate = useNavigate();

  return (
    <div className="grid grid-cols-3 gap-2 sm:grid-cols-6">
      {CATEGORIES.map(({ key, label, color }) => (
        <button
          key={key}
          onClick={() => navigate(`/category/${key}`)}
          className="bg-gray-900 rounded-lg p-3 text-center hover:bg-gray-800 transition-colors"
        >
          <div className={`text-2xl font-bold ${color}`}>
            {counts[key] || 0}
          </div>
          <div className="text-xs text-gray-500 mt-1">{label}</div>
        </button>
      ))}
    </div>
  );
}
