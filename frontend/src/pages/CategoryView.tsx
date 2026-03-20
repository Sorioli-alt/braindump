import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import ItemCard from "../components/ItemCard";
import FilterChips from "../components/FilterChips";

const TYPE_LABELS: Record<string, string> = {
  task: "Tasks",
  learning: "Learning",
  idea: "Ideas",
  habit: "Habits",
  project: "Projects",
  reminder: "Reminders",
};

const TYPE_COLORS: Record<string, string> = {
  task: "text-pink-400",
  learning: "text-green-400",
  idea: "text-orange-400",
  habit: "text-purple-400",
  project: "text-sky-400",
  reminder: "text-red-400",
};

export default function CategoryView() {
  const { type } = useParams<{ type: string }>();
  const navigate = useNavigate();
  const [items, setItems] = useState<any[]>([]);
  const [filter, setFilter] = useState("all");
  const [loading, setLoading] = useState(true);

  const loadItems = async () => {
    if (!type) return;
    try {
      const status = filter === "completed" ? "completed" : filter === "all" ? undefined : "open";
      const data = await api.getItemsByType(type, status);
      let filtered = data.items;

      if (filter === "high") {
        filtered = filtered.filter((i: any) => i.priority === "high");
      }

      setItems(filtered);
    } catch (err) {
      console.error("Failed to load items:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setLoading(true);
    loadItems();
  }, [type, filter]);

  return (
    <div className="min-h-screen max-w-lg mx-auto px-4 py-6">
      <div className="flex items-center gap-3 mb-4">
        <button
          onClick={() => navigate("/")}
          className="text-sky-400 hover:text-sky-300"
        >
          &larr;
        </button>
        <h1 className={`text-lg font-bold ${TYPE_COLORS[type || ""] || "text-gray-100"}`}>
          {TYPE_LABELS[type || ""] || type}
        </h1>
        <span className="text-sm text-gray-500 ml-auto">
          {items.length} item{items.length !== 1 ? "s" : ""}
        </span>
      </div>

      <div className="mb-4">
        <FilterChips active={filter} onSelect={setFilter} />
      </div>

      {loading ? (
        <p className="text-center text-gray-500">Loading...</p>
      ) : items.length === 0 ? (
        <p className="text-center text-gray-500 mt-8">No items yet</p>
      ) : (
        <div className="space-y-2">
          {items.map((item: any) => (
            <ItemCard key={item.itemId} item={item} onUpdate={loadItems} />
          ))}
        </div>
      )}
    </div>
  );
}
