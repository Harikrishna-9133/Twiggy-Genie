import { useEffect, useState } from "react";
import { RefreshCw, Save, ShieldCheck, UserCircle2 } from "lucide-react";

const CITIES = ["Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai", "Pune"];
const DIETS = [
  { value: "veg", label: "Vegetarian" },
  { value: "jain", label: "Jain" },
  { value: "eggetarian", label: "Eggetarian" },
  { value: "nonveg", label: "Non-Vegetarian" },
];
const ALLERGENS = ["peanut", "tree_nut", "dairy", "gluten", "soy", "shellfish", "egg"];

export default function ProfilePanel({
  profile,
  memory,
  onSaveProfile,
  onSaveMemory,
  onCreateNewSession,
  busy,
}) {
  const [diet, setDiet] = useState(profile?.diet || "veg");
  const [city, setCity] = useState(profile?.city || "Bengaluru");
  const [budget, setBudget] = useState(profile?.budget ?? 500);
  const [allergens, setAllergens] = useState(profile?.allergens || []);
  const [deliveryAddress, setDeliveryAddress] = useState(profile?.delivery_address || "");
  const [cuisines, setCuisines] = useState((memory?.favourite_cuisines || []).join(", "));
  const [spicePref, setSpicePref] = useState(memory?.spice_preference || "");

  useEffect(() => {
    if (!profile) return;
    setDiet(profile.diet || "veg");
    setCity(profile.city || "Bengaluru");
    setBudget(profile.budget ?? 500);
    setAllergens(profile.allergens || []);
    setDeliveryAddress(profile.delivery_address || "");
  }, [profile]);

  useEffect(() => {
    if (!memory) return;
    setCuisines((memory.favourite_cuisines || []).join(", "));
    setSpicePref(memory.spice_preference || "");
  }, [memory]);

  const toggleAllergen = (item) => {
    setAllergens((prev) =>
      prev.includes(item) ? prev.filter((a) => a !== item) : [...prev, item]
    );
  };

  const handleSave = async (e) => {
    e.preventDefault();
    await onSaveProfile({
      diet,
      city,
      budget: Number(budget) || 500,
      allergens,
      delivery_address: deliveryAddress.trim(),
    });
    await onSaveMemory({
      favourite_cuisines: cuisines
        .split(",")
        .map((c) => c.trim())
        .filter(Boolean),
      spice_preference: spicePref || null,
      default_delivery_address: deliveryAddress.trim() || null,
      preferred_budget: Number(budget) || null,
    });
  };

  return (
    <div className="profile-section">
      <div className="section-heading">
        <div>
          <div className="eyebrow">USER ISOLATION & MEMORY</div>
          <h2>Dining Profile & Preferences</h2>
          <p>Safety-critical diet and allergen restrictions are strictly enforced server-side.</p>
        </div>
        <button className="secondary-btn" onClick={onCreateNewSession} disabled={busy}>
          <RefreshCw size={14} /> New Eval Session
        </button>
      </div>

      <form className="profile-card" onSubmit={handleSave}>
        <div className="profile-grid">
          <div className="field-group">
            <label>City</label>
            <select value={city} onChange={(e) => setCity(e.target.value)}>
              {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div className="field-group">
            <label>Dietary Preference</label>
            <select value={diet} onChange={(e) => setDiet(e.target.value)}>
              {DIETS.map((d) => <option key={d.value} value={d.value}>{d.label}</option>)}
            </select>
          </div>
          <div className="field-group">
            <label>Budget (₹)</label>
            <input
              type="number"
              min="50"
              max="200000"
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
            />
          </div>
          <div className="field-group">
            <label>Spice Preference</label>
            <select value={spicePref} onChange={(e) => setSpicePref(e.target.value)}>
              <option value="">No preference</option>
              <option value="mild">Mild</option>
              <option value="medium">Medium</option>
              <option value="spicy">Spicy</option>
            </select>
          </div>
        </div>

        <div className="field-group">
          <label>Default Delivery Address</label>
          <input
            value={deliveryAddress}
            onChange={(e) => setDeliveryAddress(e.target.value)}
            placeholder="e.g., 42 MG Road, Indiranagar, Bengaluru"
          />
        </div>

        <div className="field-group">
          <label>Favourite Cuisines (comma-separated)</label>
          <input
            value={cuisines}
            onChange={(e) => setCuisines(e.target.value)}
            placeholder="e.g., South Indian, Biryani, Healthy"
          />
        </div>

        <div className="field-group">
          <label>Declared Allergens (strictly blocked before cart & checkout)</label>
          <div className="allergen-toggles">
            {ALLERGENS.map((item) => {
              const active = allergens.includes(item);
              return (
                <button
                  type="button"
                  key={item}
                  className={`allergen-pill ${active ? "allergen-active" : ""}`}
                  onClick={() => toggleAllergen(item)}
                >
                  {active ? "Blocked: " : ""}{item.replace("_", " ")}
                </button>
              );
            })}
          </div>
        </div>

        <div className="profile-footer">
          <div className="session-info">
            <ShieldCheck size={15} />
            <span>Authenticated user ID: <code>{profile?.user_id?.slice(0, 12) || "initializing"}...</code></span>
          </div>
          <button type="submit" className="primary-btn" disabled={busy}>
            <Save size={15} /> {busy ? "Saving..." : "Save Preferences"}
          </button>
        </div>
      </form>

      {memory?.recent_orders_summary?.length > 0 && (
        <div className="memory-history-card">
          <h3><UserCircle2 size={16} /> Recent Order Memory</h3>
          <div className="recent-order-list">
            {memory.recent_orders_summary.map((ord, idx) => (
              <div className="recent-order-item" key={`${ord.order_id}-${idx}`}>
                <code>{ord.order_id}</code>
                <span>{ord.restaurant || "Restaurant"}</span>
                <strong>₹{Number(ord.total || 0).toFixed(2)}</strong>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
