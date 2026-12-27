import {
  Compass,
  Leaf,
  MapPin,
  Package,
  ShoppingBag,
  Store,
  UserCircle2,
} from "lucide-react";

const NAV_ITEMS = [
  { id: "discover", label: "Discover", icon: Compass },
  { id: "restaurants", label: "Restaurants", icon: Store },
  { id: "orders", label: "Orders", icon: Package },
  { id: "profile", label: "Profile", icon: UserCircle2 },
];

export default function TopBar({
  activeTab,
  setActiveTab,
  profile,
  cartCount,
  orderCount,
  onOpenCart,
  backendOnline,
}) {
  return (
    <header className="topbar">
      <div className="brand" onClick={() => setActiveTab("discover")} role="button" tabIndex={0}>
        <span className="brand-icon"><Leaf size={21} /></span>
        <span>Twiggy<span className="brand-highlight">Genie</span></span>
      </div>

      <nav className="nav-tabs" aria-label="Primary navigation">
        {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            className={`nav-tab ${activeTab === id ? "nav-tab-active" : ""}`}
            onClick={() => setActiveTab(id)}
          >
            <Icon size={15} />
            <span>{label}</span>
            {id === "orders" && orderCount > 0 && <b>{orderCount}</b>}
          </button>
        ))}
      </nav>

      <div className="top-actions">
        {profile && (
          <button className="profile-pill" onClick={() => setActiveTab("profile")}>
            <MapPin size={14} />
            <span>{profile.city}</span>
            <em className={`diet-dot diet-${profile.diet}`}>{profile.diet}</em>
          </button>
        )}
        <span className={`open-status ${backendOnline ? "" : "offline-status"}`}>
          <span /> {backendOnline ? "MCP Online" : "Offline"}
        </span>
        <button className="cart-button" onClick={onOpenCart}>
          <ShoppingBag size={18} />
          <span>Cart</span>
          {cartCount > 0 && <b>{cartCount}</b>}
        </button>
      </div>
    </header>
  );
}
