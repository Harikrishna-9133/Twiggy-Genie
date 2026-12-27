import { motion } from "framer-motion";
import {
  AlertTriangle,
  Clock,
  MapPin,
  Plus,
  Search,
  SlidersHorizontal,
  Star,
  X,
} from "lucide-react";

export const foodEmoji = (name = "") => {
  const value = name.toLowerCase();
  if (value.includes("dosa")) return "🥞";
  if (value.includes("biryani")) return "🍛";
  if (value.includes("paneer")) return "🧀";
  if (value.includes("prawn") || value.includes("fish")) return "🦐";
  if (value.includes("chicken") || value.includes("mutton")) return "🍗";
  if (value.includes("egg")) return "🍳";
  if (value.includes("rice")) return "🍚";
  if (value.includes("noodle")) return "🍜";
  if (value.includes("chaat") || value.includes("salad")) return "🥗";
  if (value.includes("pizza")) return "🍕";
  if (value.includes("burger")) return "🍔";
  if (value.includes("gulab") || value.includes("cake") || value.includes("brownie") || value.includes("sweet")) return "🍨";
  return "🍽️";
};

export default function DishGrid({
  foods,
  loading,
  search,
  setSearch,
  activeFilter,
  setActiveFilter,
  onAddToCart,
  addingDishId,
  profile,
  title = "Explore delicious food",
  subtitle = "Live dishes fetched directly from PostgreSQL.",
}) {
  const visibleFoods = foods.filter((food) => {
    const name = food.dish_name || food.name || "";
    const rest = food.restaurant_name || "";
    const cuisine = food.cuisine || "";
    const diet = food.diet || food.veg_type || "";
    const matchesSearch = `${name} ${rest} ${cuisine}`
      .toLowerCase()
      .includes(search.toLowerCase());

    const matchesFilter =
      activeFilter === "All" ||
      (activeFilter === "Veg" && diet === "veg") ||
      (activeFilter === "Jain" && food.jain_friendly) ||
      (activeFilter === "Egg" && diet === "egg") ||
      (activeFilter === "Spicy" && (food.spice_level || 0) >= 3);

    return matchesSearch && matchesFilter;
  });

  const userAllergens = new Set((profile?.allergens || []).map((a) => a.toLowerCase()));

  return (
    <div className="food-section">
      <div className="section-heading">
        <div>
          <div className="eyebrow">LIVE CATALOG</div>
          <h2>{title}</h2>
          <p>{subtitle}</p>
        </div>
        <div className="food-count">
          {loading ? "Loading..." : `${visibleFoods.length} dishes`}
        </div>
      </div>

      <div className="food-toolbar">
        <div className="search-box">
          <Search size={17} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter dishes or restaurants..."
          />
          {search && (
            <button onClick={() => setSearch("")} aria-label="Clear search">
              <X size={15} />
            </button>
          )}
        </div>
        <div className="filter-pills">
          <SlidersHorizontal size={15} />
          {["All", "Veg", "Jain", "Egg", "Spicy"].map((filter) => (
            <button
              key={filter}
              className={activeFilter === filter ? "filter-active" : ""}
              onClick={() => setActiveFilter(filter)}
            >
              {filter}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div className="food-grid">
          {[1, 2, 3, 4].map((i) => (
            <div className="food-card skeleton-card" key={i}>
              <div className="skeleton-img" />
              <div className="skeleton-lines">
                <div className="sk-line short" />
                <div className="sk-line" />
                <div className="sk-line mid" />
              </div>
            </div>
          ))}
        </div>
      ) : visibleFoods.length > 0 ? (
        <div className="food-grid">
          {visibleFoods.map((food, index) => {
            const dishId = food.dish_id || food.id;
            const dishName = food.dish_name || food.name;
            const diet = food.diet || food.veg_type || "veg";
            const rating = food.dish_rating ?? food.rating ?? "—";
            const allergens = food.allergens || [];
            const conflicts = allergens.filter((a) => userAllergens.has(String(a).toLowerCase()));

            return (
              <motion.article
                className="food-card"
                key={dishId}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: Math.min(index * 0.03, 0.25) }}
                layout
              >
                <div className="food-image">
                  <span>{foodEmoji(dishName)}</span>
                  <div className="food-rating">
                    <Star size={12} fill="currentColor" /> {rating}
                  </div>
                  <div className="food-badges">
                    <span className={`diet-badge badge-${diet}`}>{diet.toUpperCase()}</span>
                    {food.jain_friendly && <span className="jain-tag">Jain</span>}
                  </div>
                </div>
                <div className="food-info">
                  <div className="food-category">{food.cuisine || dishId}</div>
                  <h3>{dishName}</h3>
                  <p className="restaurant-name">
                    <MapPin size={12} /> {food.restaurant_name || food.restaurant_id}
                  </p>
                  <div className="food-meta">
                    <span><Clock size={12} /> {food.prep_minutes} min</span>
                    <span>Spice {food.spice_level ?? "—"}/5</span>
                  </div>
                  <div className="food-bottom">
                    <strong>₹{food.price}</strong>
                    <button
                      className="add-button"
                      onClick={() => onAddToCart(food)}
                      disabled={addingDishId === dishId}
                    >
                      <Plus size={15} /> {addingDishId === dishId ? "Adding..." : "Add"}
                    </button>
                  </div>
                  {conflicts.length > 0 ? (
                    <div className="allergen-warning">
                      <AlertTriangle size={12} /> Contains your allergen: {conflicts.join(", ")}
                    </div>
                  ) : allergens.length > 0 ? (
                    <div className="allergen-note">
                      Allergens: {allergens.join(", ")}
                    </div>
                  ) : (
                    <div className="allergen-note">No listed allergens</div>
                  )}
                </div>
              </motion.article>
            );
          })}
        </div>
      ) : (
        <div className="empty-food">
          <span>🍽️</span>
          <h3>No matching dishes</h3>
          <p>Try clearing filters or ask Twiggy Genie for recommendations in your city.</p>
          <button onClick={() => { setSearch(""); setActiveFilter("All"); }}>
            Reset Filters
          </button>
        </div>
      )}
    </div>
  );
}
