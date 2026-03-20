import { api } from "../api/client";

interface Item {
  itemId: string;
  title: string;
  rawText: string;
  type: string;
  status: string;
  priority: string;
  tags: string[];
  createdAt: string;
  dueDate?: string;
}

interface ItemCardProps {
  item: Item;
  onUpdate: () => void;
}

const PRIORITY_BORDERS: Record<string, string> = {
  high: "border-l-red-400",
  medium: "border-l-orange-400",
  low: "border-l-green-400",
};

const TYPE_COLORS: Record<string, string> = {
  task: "text-pink-400 bg-pink-400/10",
  learning: "text-green-400 bg-green-400/10",
  idea: "text-orange-400 bg-orange-400/10",
  habit: "text-purple-400 bg-purple-400/10",
  project: "text-sky-400 bg-sky-400/10",
  reminder: "text-red-400 bg-red-400/10",
};

function timeAgo(dateStr: string): string {
  const diff = Date.now() - new Date(dateStr).getTime();
  const hours = Math.floor(diff / 3600000);
  if (hours < 1) return "just now";
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}

export default function ItemCard({ item, onUpdate }: ItemCardProps) {
  const handleMarkDone = async () => {
    try {
      await api.updateItem(item.itemId, { status: "completed" });
      onUpdate();
    } catch (err) {
      console.error("Failed to update:", err);
    }
  };

  return (
    <div
      className={`bg-gray-900 rounded-lg p-3 border-l-4 ${
        PRIORITY_BORDERS[item.priority] || "border-l-gray-600"
      }`}
    >
      <div className="flex justify-between items-start">
        <div className="flex-1">
          <div className="flex items-center gap-2 mb-1">
            <span
              className={`text-xs px-2 py-0.5 rounded ${
                TYPE_COLORS[item.type] || "text-gray-400 bg-gray-800"
              }`}
            >
              {item.type}
            </span>
            {item.status === "completed" && (
              <span className="text-xs text-green-400">done</span>
            )}
          </div>
          <p className="text-sm text-gray-200">{item.title}</p>
          <p className="text-xs text-gray-500 mt-1">{timeAgo(item.createdAt)}</p>
        </div>
      </div>
      {item.status !== "completed" && (
        <div className="flex gap-2 mt-2">
          <button
            onClick={handleMarkDone}
            className="text-xs px-2 py-1 rounded bg-green-400/10 text-green-400 hover:bg-green-400/20"
          >
            Mark done
          </button>
        </div>
      )}
    </div>
  );
}
