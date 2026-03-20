interface FilterChipsProps {
  active: string;
  onSelect: (filter: string) => void;
}

const FILTERS = ["all", "high", "overdue", "completed"];

const LABELS: Record<string, string> = {
  all: "All",
  high: "High Priority",
  overdue: "Overdue",
  completed: "Completed",
};

export default function FilterChips({ active, onSelect }: FilterChipsProps) {
  return (
    <div className="flex gap-2 flex-wrap">
      {FILTERS.map((filter) => (
        <button
          key={filter}
          onClick={() => onSelect(filter)}
          className={`px-3 py-1 text-xs rounded-full transition-colors ${
            active === filter
              ? "bg-sky-400/20 text-sky-400"
              : "bg-gray-800 text-gray-500 hover:text-gray-300"
          }`}
        >
          {LABELS[filter]}
        </button>
      ))}
    </div>
  );
}
