
import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Leaf, Search, ShoppingBag, Sparkles, Send, Plus, Minus,
  Trash2, Clock, Star, MapPin, Utensils, Bot, User,
  SlidersHorizontal, X, ArrowRight, ChefHat, ShieldCheck
} from "lucide-react";

const API_URL = 
        import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const suggestions = [
  "Spicy vegetarian food under ₹300 in Chennai",
  "Show me biryani",
  "Find Jain-friendly food",
  "Healthy food without peanuts"
];

const fallbackFoods = [
  { dish_id: "sample1", dish_name: "Masala Dosa", cuisine: "South Indian", price: 120, prep_minutes: 15, dish_rating: 4.7, spice_level: 3, allergens: [], restaurant_name: "South Kitchen", city: "Chennai" },
  { dish_id: "sample2", dish_name: "Veg Dum Biryani", cuisine: "Biryani", price: 220, prep_minutes: 25, dish_rating: 4.8, spice_level: 3, allergens: [], restaurant_name: "Biryani House", city: "Chennai" },
  { dish_id: "sample3", dish_name: "Paneer Tikka", cuisine: "North Indian", price: 250, prep_minutes: 20, dish_rating: 4.6, spice_level: 2, allergens: ["dairy"], restaurant_name: "Spice Garden", city: "Chennai" }
];

const foodEmoji = (name = "") => {
  const value = name.toLowerCase();
  if (value.includes("dosa")) return "🥞";
  if (value.includes("biryani")) return "🍛";
  if (value.includes("paneer")) return "🧀";
  if (value.includes("rice")) return "🍚";
  if (value.includes("noodle")) return "🍜";
  if (value.includes("chaat")) return "🥗";
  if (value.includes("pizza")) return "🍕";
  if (value.includes("burger")) return "🍔";
  return "🍽️";
};

function App() {
  const [message, setMessage] = useState("");
  const [conversationId, setConversationId] = useState(null);
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hey there! 👋 I'm Twiggy Genie, your AI food assistant. Tell me what you're craving, your city, or your budget. I'll find something delicious!"
    }
  ]);
  const [foods, setFoods] = useState([]);
  const [cart, setCart] = useState([]);
  const [loading, setLoading] = useState(false);
  const [cartOpen, setCartOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [activeFilter, setActiveFilter] = useState("All");
  const [apiError, setApiError] = useState("");

  const sendMessage = async (text = message) => {
    const cleanText = text.trim();
    if (!cleanText || loading) return;

    setMessages(prev => [...prev, { role: "user", text: cleanText }]);
    setMessage("");
    setLoading(true);
    setApiError("");

    try {
      const response = await fetch(`${API_URL}/agent/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: cleanText,
          ...(conversationId ? { conversation_id: conversationId } : {})
        })
      });

      if (!response.ok) {
        throw new Error(`Backend returned HTTP ${response.status}`);
      }

      const data = await response.json();

      if (data.conversation_id) {
        setConversationId(data.conversation_id);
      }

      const result = data.recommendation_result;
      const recommendations = result?.recommendations || [];

      if (recommendations.length > 0) {
        setFoods(recommendations);
      }

      let reply = data.message;

      if (data.status === "success") {
        reply = recommendations.length
          ? `I found ${result.total_matches ?? recommendations.length} matching dishes in ${result.city || data.extracted_preferences?.city || "your selected city"}. Here are my top recommendations! 🍽️`
          : "I couldn't find matching dishes for those preferences. Try changing your budget or filters.";
      }

      setMessages(prev => [
        ...prev,
        {
          role: "assistant",
          text: reply || "Let me help you find something delicious!",
          source: data.nlu_source
        }
      ]);
    } catch (error) {
      console.error("Twiggy Genie API error:", error);
      setApiError(error.message);
      setMessages(prev => [
        ...prev,
        {
          role: "assistant",
          text: "I couldn't connect to the food assistant right now. Please check that your FastAPI backend is running on port 8000 and try again."
        }
      ]);
    } finally {
      setLoading(false);
    }
  };

  const addToCart = (food) => {
    setCart(prev => {
      const existing = prev.find(item => item.dish_id === food.dish_id);
      if (existing) {
        return prev.map(item =>
          item.dish_id === food.dish_id
            ? { ...item, quantity: item.quantity + 1 }
            : item
        );
      }
      return [...prev, { ...food, quantity: 1 }];
    });
  };

  const changeQuantity = (id, amount) => {
    setCart(prev => prev
      .map(item => item.dish_id === id
        ? { ...item, quantity: item.quantity + amount }
        : item
      )
      .filter(item => item.quantity > 0)
    );
  };

  const cartCount = cart.reduce((sum, item) => sum + item.quantity, 0);
  const cartTotal = cart.reduce((sum, item) => sum + item.price * item.quantity, 0);

  const visibleFoods = foods.filter(food => {
    const matchesSearch =
      `${food.dish_name} ${food.restaurant_name} ${food.cuisine}`
        .toLowerCase()
        .includes(search.toLowerCase());

    const matchesFilter =
      activeFilter === "All" ||
      (activeFilter === "Veg" && food.diet === "veg") ||
      (activeFilter === "Jain" && food.jain_friendly) ||
      (activeFilter === "Spicy" && food.spice_level >= 3);

    return matchesSearch && matchesFilter;
  });

  const displayFoods = foods.length ? visibleFoods : fallbackFoods.filter(food =>
    `${food.dish_name} ${food.restaurant_name}`.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#home">
          <span className="brand-icon"><Leaf size={23} /></span>
          <span>Twiggy<span className="brand-highlight">Genie</span></span>
        </a>

        <div className="location-pill">
          <MapPin size={16} />
          <span>Discover food anywhere</span>
        </div>

        <div className="top-actions">
          <span className="open-status"><span /> AI Assistant Online</span>
          <button className="cart-button" onClick={() => setCartOpen(true)}>
            <ShoppingBag size={19} />
            <span>Cart</span>
            {cartCount > 0 && <b>{cartCount}</b>}
          </button>
        </div>
      </header>

      <main id="home" className="main-content">
        <section className="hero">
          <div className="hero-copy">
            <div className="eyebrow"><Sparkles size={15} /> YOUR PERSONAL AI FOOD COMPANION</div>
            <h1>Good food.<br /><span>Great choices.</span></h1>
            <p>Tell us what you love. Let AI find the food you'll love even more.</p>
            <button className="hero-button" onClick={() => document.getElementById("chat-input")?.focus()}>
              Find my food <ArrowRight size={17} />
            </button>
          </div>
          <div className="hero-art" aria-label="Food illustration">
            <div className="hero-orbit orbit-one" />
            <div className="hero-orbit orbit-two" />
            <div className="hero-food">🍲</div>
            <span className="floating-food food-one">🥑</span>
            <span className="floating-food food-two">🍅</span>
            <span className="floating-food food-three">🌶️</span>
            <span className="floating-food food-four">🥬</span>
            <div className="hero-tag"><Sparkles size={14} /> AI-picked for you</div>
          </div>
        </section>

        <section className="feature-strip">
          <div><span className="feature-icon">🤖</span><div><b>AI powered</b><small>Smart food discovery</small></div></div>
          <div><span className="feature-icon">🥗</span><div><b>Your preferences</b><small>Diet-aware choices</small></div></div>
          <div><span className="feature-icon">🛡️</span><div><b>Ingredient filters</b><small>Check listed allergens</small></div></div>
          <div><span className="feature-icon">⚡</span><div><b>Quick discovery</b><small>Find your next meal</small></div></div>
        </section>

        <section className="content-grid">
          <div className="food-section">
            <div className="section-heading">
              <div>
                <div className="eyebrow">FRESHLY DISCOVERED</div>
                <h2>Explore delicious food</h2>
                <p>Recommendations from your AI food assistant.</p>
              </div>
              <div className="food-count">{foods.length ? `${foods.length} dishes found` : "Ready to explore"}</div>
            </div>

            <div className="food-toolbar">
              <div className="search-box">
                <Search size={18} />
                <input
                  value={search}
                  onChange={e => setSearch(e.target.value)}
                  placeholder="Search dishes or restaurants..."
                />
                {search && <button onClick={() => setSearch("")}><X size={15} /></button>}
              </div>
              <div className="filter-pills">
                <SlidersHorizontal size={16} />
                {["All", "Veg", "Jain", "Spicy"].map(filter => (
                  <button
                    key={filter}
                    className={activeFilter === filter ? "filter-active" : ""}
                    onClick={() => setActiveFilter(filter)}
                  >{filter}</button>
                ))}
              </div>
            </div>

            {displayFoods.length > 0 ? (
              <div className="food-grid">
                {displayFoods.map((food, index) => (
                  <motion.article
                    className="food-card"
                    key={food.dish_id}
                    initial={{ opacity: 0, y: 15 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: index * 0.04 }}
                    layout
                  >
                    <div className="food-image">
                      <span>{foodEmoji(food.dish_name)}</span>
                      <div className="food-rating"><Star size={13} fill="currentColor" /> {food.dish_rating || "4.5"}</div>
                      {food.jain_friendly && <span className="jain-tag">Jain friendly</span>}
                    </div>
                    <div className="food-info">
                      <div className="food-category">{food.cuisine || "Chef's special"}</div>
                      <h3>{food.dish_name}</h3>
                      <p className="restaurant-name"><MapPin size={13} /> {food.restaurant_name}</p>
                      <div className="food-meta">
                        <span><Clock size={13} /> {food.prep_minutes} min</span>
                        <span>🌶️ {food.spice_level ?? "—"}/5</span>
                      </div>
                      <div className="food-bottom">
                        <strong>₹{food.price}</strong>
                        <button className="add-button" onClick={() => addToCart(food)}>
                          <Plus size={16} /> Add
                        </button>
                      </div>
                      {food.allergens?.length > 0 && (
                        <div className="allergen-note">Listed ingredients: {food.allergens.join(", ")}</div>
                      )}
                    </div>
                  </motion.article>
                ))}
              </div>
            ) : (
              <div className="empty-food">
                <span>🍽️</span>
                <h3>No dishes to show yet</h3>
                <p>Ask Twiggy Genie for food recommendations to see matching dishes here.</p>
                <button onClick={() => document.getElementById("chat-input")?.focus()}>Ask the AI assistant</button>
              </div>
            )}
          </div>

          <aside className="assistant-panel">
            <div className="assistant-header">
              <div className="assistant-avatar"><Bot size={22} /></div>
              <div><h3>Twiggy AI</h3><span><i /> Ready to help you</span></div>
              <Sparkles className="assistant-sparkle" size={19} />
            </div>

            <div className="assistant-intro">
              <span className="intro-emoji">👋</span>
              <div><b>Your food genie is here!</b><p>Tell me your cravings, budget, city or dietary needs.</p></div>
            </div>

            <div className="chat-messages">
              <AnimatePresence initial={false}>
                {messages.map((item, index) => (
                  <motion.div
                    key={index}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    className={`chat-message ${item.role === "user" ? "user-message" : "bot-message"}`}
                  >
                    <span className="message-avatar">
                      {item.role === "user" ? <User size={15} /> : <Bot size={15} />}
                    </span>
                    <div className="message-bubble">
                      {item.text}
                      {item.source && <small className="source-label">{item.source === "gemini" ? "✨ Gemini AI" : "Rule-based fallback"}</small>}
                    </div>
                  </motion.div>
                ))}
              </AnimatePresence>
              {loading && (
                <div className="chat-message bot-message">
                  <span className="message-avatar"><Bot size={15} /></span>
                  <div className="message-bubble typing"><span /><span /><span /></div>
                </div>
              )}
            </div>

            <div className="quick-prompts">
              <small>TRY ASKING</small>
              {suggestions.map(suggestion => (
                <button key={suggestion} onClick={() => sendMessage(suggestion)} disabled={loading}>
                  {suggestion} <ArrowRight size={13} />
                </button>
              ))}
            </div>

            {apiError && <div className="api-error">Connection issue: {apiError}</div>}

            <form className="chat-form" onSubmit={e => { e.preventDefault(); sendMessage(); }}>
              <input
                id="chat-input"
                value={message}
                onChange={e => setMessage(e.target.value)}
                placeholder="Tell me what you're craving..."
                disabled={loading}
              />
              <button type="submit" disabled={!message.trim() || loading} aria-label="Send message">
                <Send size={18} />
              </button>
            </form>
            <p className="chat-disclaimer"><ShieldCheck size={12} /> Food ingredient data may be incomplete. Confirm allergies with the restaurant.</p>
          </aside>
        </section>

        <footer className="footer">
          <div className="brand"><span className="brand-icon"><Leaf size={18} /></span> Twiggy<span className="brand-highlight">Genie</span></div>
          <span>Made with intelligence, served with love. 💚</span>
        </footer>
      </main>

      <AnimatePresence>
        {cartOpen && (
          <motion.div className="drawer-backdrop" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={() => setCartOpen(false)}>
            <motion.aside
              className="cart-drawer"
              initial={{ x: 400 }} animate={{ x: 0 }} exit={{ x: 400 }}
              transition={{ type: "spring", damping: 25 }}
              onClick={e => e.stopPropagation()}
            >
              <div className="drawer-heading">
                <div><span className="eyebrow">YOUR SELECTION</span><h2>Your cart ({cartCount})</h2></div>
                <button className="close-button" onClick={() => setCartOpen(false)}><X /></button>
              </div>

              {cart.length === 0 ? (
                <div className="empty-cart"><span>🛍️</span><h3>Your cart is empty</h3><p>Add something delicious to get started.</p></div>
              ) : (
                <>
                  <div className="cart-items">
                    {cart.map(item => (
                      <div className="cart-item" key={item.dish_id}>
                        <span className="cart-food-emoji">{foodEmoji(item.dish_name)}</span>
                        <div className="cart-item-info"><b>{item.dish_name}</b><small>{item.restaurant_name}</small><strong>₹{item.price * item.quantity}</strong></div>
                        <div className="quantity-controls">
                          <button onClick={() => changeQuantity(item.dish_id, -1)}><Minus size={13} /></button>
                          <span>{item.quantity}</span>
                          <button onClick={() => changeQuantity(item.dish_id, 1)}><Plus size={13} /></button>
                        </div>
                      </div>
                    ))}
                  </div>
                  <div className="cart-summary">
                    <div><span>Subtotal</span><b>₹{cartTotal}</b></div>
                    <div><span>Delivery fee</span><span>Calculated at checkout</span></div>
                    <div className="cart-total"><span>Total</span><strong>₹{cartTotal}</strong></div>
                    <p>Cart preview only — checkout will be connected to the backend next.</p>
                  </div>
                </>
              )}
            </motion.aside>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export default App;
