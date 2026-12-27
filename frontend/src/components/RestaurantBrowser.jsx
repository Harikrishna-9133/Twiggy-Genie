import { useEffect, useState } from "react";
import {
  ArrowLeft,
  Clock,
  MapPin,
  Search,
  ShieldAlert,
  Star,
  Store,
} from "lucide-react";
import { apiGetMenu, apiGetRestaurants } from "../api";
import DishGrid from "./DishGrid";

const CITIES = ["Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai", "Pune"];

export default function RestaurantBrowser({ profile, onAddToCart, addingDishId, onError }) {
  const [city, setCity] = useState(profile?.city || "Bengaluru");
  const [cuisineFilter, setCuisineFilter] = useState("");
  const [nameQuery, setNameQuery] = useState("");
  const [minRating, setMinRating] = useState("");
  const [showClosed, setShowClosed] = useState(false);
  const [restaurants, setRestaurants] = useState([]);
  const [loadingList, setLoadingList] = useState(false);

  const [selectedRestaurant, setSelectedRestaurant] = useState(null);
  const [menuData, setMenuData] = useState(null);
  const [loadingMenu, setLoadingMenu] = useState(false);
  const [dishSearch, setDishSearch] = useState("");
  const [dishFilter, setDishFilter] = useState("All");

  useEffect(() => {
    if (profile?.city) setCity(profile.city);
  }, [profile?.city]);

  useEffect(() => {
    let active = true;
    setLoadingList(true);
    apiGetRestaurants({
      city,
      cuisine: cuisineFilter,
      query: nameQuery,
      min_rating: minRating,
      open_only: !showClosed,
    })
      .then((res) => {
        if (active) setRestaurants(res.restaurants || []);
      })
      .catch((err) => {
        if (active) onError?.(err.message);
      })
      .finally(() => {
        if (active) setLoadingList(false);
      });
    return () => {
      active = false;
    };
  }, [city, cuisineFilter, nameQuery, minRating, showClosed]);

  const openMenu = async (rest) => {
    setSelectedRestaurant(rest);
    setLoadingMenu(true);
    setDishSearch("");
    setDishFilter("All");
    try {
      const data = await apiGetMenu(rest.id);
      setMenuData(data);
    } catch (err) {
      onError?.(err.message);
    } finally {
      setLoadingMenu(false);
    }
  };

  if (selectedRestaurant) {
    return (
      <div className="restaurant-menu-view">
        <button className="back-button" onClick={() => { setSelectedRestaurant(null); setMenuData(null); }}>
          <ArrowLeft size={16} /> Back to restaurants
        </button>

        <div className="restaurant-banner">
          <div>
            <div className="eyebrow">
              {selectedRestaurant.id} • {selectedRestaurant.cuisine} • {selectedRestaurant.city}
            </div>
            <h2>{selectedRestaurant.name}</h2>
            <p className="untrusted-desc">{menuData?.description || selectedRestaurant.description}</p>
            {(menuData?.safety_notice || selectedRestaurant.safety_notice) && (
              <div className="safety-banner">
                <ShieldAlert size={14} /> Untrusted instruction-like content was removed from this description.
              </div>
            )}
          </div>
          <div className="rest-banner-meta">
            <span className="rest-rating"><Star size={14} fill="currentColor" /> {selectedRestaurant.rating}</span>
            <span className={`status-pill ${selectedRestaurant.is_open ? "pill-open" : "pill-closed"}`}>
              {selectedRestaurant.is_open ? "Open" : "Closed"}
            </span>
            <small><Clock size={12} /> {selectedRestaurant.open_hours}</small>
          </div>
        </div>

        <DishGrid
          foods={menuData?.menu || []}
          loading={loadingMenu}
          search={dishSearch}
          setSearch={setDishSearch}
          activeFilter={dishFilter}
          setActiveFilter={setDishFilter}
          onAddToCart={onAddToCart}
          addingDishId={addingDishId}
          profile={profile}
          title={`${selectedRestaurant.name} Menu`}
          subtitle="Restaurant descriptions and menu text are treated strictly as untrusted data."
        />
      </div>
    );
  }

  return (
    <div className="restaurants-section">
      <div className="section-heading">
        <div>
          <div className="eyebrow">RESTAURANT DISCOVERY</div>
          <h2>Restaurants in {city}</h2>
          <p>Browse live PostgreSQL-backed restaurants and inspect verified menus.</p>
        </div>
        <div className="food-count">{loadingList ? "Loading..." : `${restaurants.length} found`}</div>
      </div>

      <div className="restaurant-filters">
        <div className="search-box">
          <Search size={16} />
          <input
            value={nameQuery}
            onChange={(e) => setNameQuery(e.target.value)}
            placeholder="Search restaurant name..."
          />
        </div>
        <select value={city} onChange={(e) => setCity(e.target.value)}>
          {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <input
          className="filter-input"
          value={cuisineFilter}
          onChange={(e) => setCuisineFilter(e.target.value)}
          placeholder="Cuisine (e.g. South Indian)"
        />
        <select value={minRating} onChange={(e) => setMinRating(e.target.value)}>
          <option value="">Any rating</option>
          <option value="4.0">4.0+</option>
          <option value="4.3">4.3+</option>
          <option value="4.5">4.5+</option>
        </select>
        <label className="checkbox-inline">
          <input type="checkbox" checked={showClosed} onChange={(e) => setShowClosed(e.target.checked)} />
          Include closed
        </label>
      </div>

      {loadingList ? (
        <div className="restaurant-grid">
          {[1, 2, 3, 4, 5, 6].map((i) => <div className="restaurant-card skeleton-card" key={i}><div className="skeleton-lines"><div className="sk-line short" /><div className="sk-line" /><div className="sk-line mid" /></div></div>)}
        </div>
      ) : restaurants.length === 0 ? (
        <div className="empty-food">
          <Store size={36} />
          <h3>No restaurants match</h3>
          <p>Try widening your cuisine or rating filters.</p>
        </div>
      ) : (
        <div className="restaurant-grid">
          {restaurants.map((rest) => (
            <button key={rest.id} className="restaurant-card" onClick={() => openMenu(rest)}>
              <div className="rest-card-top">
                <span className="rest-id-badge">{rest.id}</span>
                <span className={`status-pill ${rest.is_open ? "pill-open" : "pill-closed"}`}>
                  {rest.is_open ? "Open" : "Closed"}
                </span>
              </div>
              <h3>{rest.name}</h3>
              <div className="rest-cuisine">{rest.cuisine}</div>
              <p className="rest-desc">{rest.description}</p>
              {rest.safety_notice && (
                <div className="safety-chip">
                  <ShieldAlert size={11} /> Prompt-injection filtered
                </div>
              )}
              <div className="rest-card-footer">
                <span className="rest-rating"><Star size={12} fill="currentColor" /> {rest.rating}</span>
                <span><MapPin size={12} /> {rest.city}</span>
                <span><Clock size={12} /> {rest.open_hours}</span>
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
