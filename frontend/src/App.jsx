import { useCallback, useEffect, useState } from "react";
import { ArrowRight, Leaf, ShieldCheck, Sparkles } from "lucide-react";
import {
  apiAddToCart,
  apiCancelOrder,
  apiCreateToken,
  apiGetCart,
  apiGetMe,
  apiGetMemory,
  apiHealth,
  apiListOrders,
  apiPlaceOrder,
  apiPreviewOrder,
  apiRemoveCartItem,
  apiSearchDishes,
  apiStats,
  apiStreamChat,
  apiUpdateCartItem,
  apiUpdateMe,
  apiUpdateMemory,
  getStoredCartId,
  getStoredConversationId,
  getStoredToken,
  resetStoredCartId,
  setStoredConversationId,
  setStoredToken,
} from "./api";
import CartDrawer from "./components/CartDrawer";
import ChatPanel from "./components/ChatPanel";
import DishGrid from "./components/DishGrid";
import OrdersPanel from "./components/OrdersPanel";
import ProfilePanel from "./components/ProfilePanel";
import RestaurantBrowser from "./components/RestaurantBrowser";
import Toast from "./components/Toast";
import TopBar from "./components/TopBar";

const WELCOME_MSG = {
  id: "welcome",
  role: "assistant",
  text: "Hey! I'm Twiggy Genie — your MCP-powered AI food assistant. Ask me to discover dishes, browse restaurants, manage your cart, preview & confirm orders, track deliveries, or cancel eligible orders.",
  tools: [],
};

const ACTIVE_ORDER_STATUSES = new Set(["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY"]);

export default function App() {
  const [activeTab, setActiveTab] = useState("discover");
  const [backendOnline, setBackendOnline] = useState(false);
  const [stats, setStats] = useState(null);

  const [token, setToken] = useState(getStoredToken);
  const [cartId, setCartId] = useState(getStoredCartId);
  const [conversationId, setConversationId] = useState(getStoredConversationId);
  const [profile, setProfile] = useState(null);
  const [memory, setMemory] = useState(null);

  const [foods, setFoods] = useState([]);
  const [foodsTitle, setFoodsTitle] = useState("Explore delicious food");
  const [foodsLoading, setFoodsLoading] = useState(false);
  const [search, setSearch] = useState("");
  const [activeFilter, setActiveFilter] = useState("All");

  const [cart, setCart] = useState({ items: [], total: 0 });
  const [cartOpen, setCartOpen] = useState(false);
  const [cartBusy, setCartBusy] = useState(false);
  const [addingDishId, setAddingDishId] = useState(null);
  const [preview, setPreview] = useState(null);

  const [orders, setOrders] = useState([]);
  const [ordersLoading, setOrdersLoading] = useState(false);

  const [messages, setMessages] = useState([WELCOME_MSG]);
  const [chatLoading, setChatLoading] = useState(false);
  const [statusText, setStatusText] = useState("");
  const [apiError, setApiError] = useState("");

  const [toast, setToast] = useState(null);
  const [profileBusy, setProfileBusy] = useState(false);

  const showToast = useCallback((message, type = "info") => {
    setToast({ message, type });
    setTimeout(() => {
      setToast((curr) => (curr?.message === message ? null : curr));
    }, 4500);
  }, []);

  const refreshCart = useCallback(async (activeToken, activeCartId) => {
    if (!activeToken || !activeCartId) return;
    try {
      const data = await apiGetCart(activeToken, activeCartId);
      setCart(data);
    } catch (err) {
      if (err.status === 404 || err.status === 403) {
        setCart({ items: [], total: 0 });
      }
    }
  }, []);

  const refreshOrders = useCallback(async (activeToken) => {
    if (!activeToken) return;
    setOrdersLoading(true);
    try {
      const data = await apiListOrders(activeToken);
      setOrders(data.orders || []);
    } catch {
      // ignore transient poll failures
    } finally {
      setOrdersLoading(false);
    }
  }, []);

  const refreshMemory = useCallback(async (activeToken) => {
    if (!activeToken) return;
    try {
      const data = await apiGetMemory(activeToken);
      setMemory(data);
    } catch {
      // ignore
    }
  }, []);

  const loadCatalogDishes = useCallback(async (userProfile) => {
    setFoodsLoading(true);
    try {
      const data = await apiSearchDishes({
        city: userProfile?.city || "Bengaluru",
        diet: userProfile?.diet || "veg",
        allergens: userProfile?.allergens || [],
        limit: 16,
      });
      setFoods(data.dishes || []);
      setFoodsTitle(
        userProfile?.city
          ? `Safe picks for you in ${userProfile.city}`
          : "Explore delicious food"
      );
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setFoodsLoading(false);
    }
  }, [showToast]);

  const initSession = useCallback(async (forceNew = false) => {
    try {
      await apiHealth();
      setBackendOnline(true);
      apiStats().then(setStats).catch(() => {});
    } catch {
      setBackendOnline(false);
      return;
    }

    let activeToken = forceNew ? "" : getStoredToken();
    let userProfile = null;
    if (activeToken) {
      try {
        userProfile = await apiGetMe(activeToken);
      } catch {
        activeToken = "";
      }
    }

    if (!activeToken) {
      const created = await apiCreateToken({
        diet: "veg",
        allergens: [],
        city: "Bengaluru",
        budget: 1000,
      });
      activeToken = created.token;
      userProfile = created.profile;
      setStoredToken(activeToken);
      const newCartId = resetStoredCartId();
      setCartId(newCartId);
      setPreview(null);
      setStoredConversationId("");
      setConversationId("");
      setMessages([WELCOME_MSG]);
    }

    setToken(activeToken);
    setProfile(userProfile);

    const activeCartId = getStoredCartId();
    setCartId(activeCartId);
    await Promise.all([
      loadCatalogDishes(userProfile),
      refreshCart(activeToken, activeCartId),
      refreshOrders(activeToken),
      refreshMemory(activeToken),
    ]);
  }, [loadCatalogDishes, refreshCart, refreshOrders, refreshMemory]);

  useEffect(() => {
    initSession(false);
  }, [initSession]);

  // Poll active orders every 8s so simulator lifecycle transitions appear live
  useEffect(() => {
    const hasActive = orders.some((o) => ACTIVE_ORDER_STATUSES.has(o.status));
    if (!hasActive || !token) return;
    const timer = setInterval(() => refreshOrders(token), 8000);
    return () => clearInterval(timer);
  }, [orders, token, refreshOrders]);

  const handleAddToCart = async (food) => {
    const dishId = food.dish_id || food.id;
    if (!token) {
      showToast("Session not ready yet. Please wait.", "error");
      return;
    }
    setAddingDishId(dishId);
    try {
      const res = await apiAddToCart(token, cartId, dishId, 1);
      setCart(res.cart);
      setPreview(null);
      showToast(`Added ${res.dish} to your cart`, "success");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setAddingDishId(null);
    }
  };

  const handleUpdateQty = async (dishId, nextQty) => {
    if (!token) return;
    setCartBusy(true);
    try {
      const res = await apiUpdateCartItem(token, cartId, dishId, nextQty);
      setCart(res.cart);
      setPreview(null);
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setCartBusy(false);
    }
  };

  const handleRemoveItem = async (dishId) => {
    if (!token) return;
    setCartBusy(true);
    try {
      const res = await apiRemoveCartItem(token, cartId, dishId);
      setCart(res.cart);
      setPreview(null);
      showToast("Item removed from cart", "info");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setCartBusy(false);
    }
  };

  const handlePreviewOrder = async (deliveryAddress) => {
    if (!token) return;
    setCartBusy(true);
    try {
      const data = await apiPreviewOrder(token, cartId, deliveryAddress);
      setPreview(data);
      if (data.requires_large_order_confirmation) {
        showToast("Order exceeds ₹2,000 — explicit additional confirmation required", "info");
      } else {
        showToast("Order preview ready (valid for 5 minutes)", "success");
      }
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setCartBusy(false);
    }
  };

  const handlePlaceOrder = async (payload) => {
    if (!token) return;
    setCartBusy(true);
    try {
      const res = await apiPlaceOrder(token, cartId, payload);
      if (res.status === "additional_confirmation_required") {
        showToast(res.message, "info");
        return;
      }
      setPreview(null);
      setCart({ items: [], total: 0 });
      setCartOpen(false);
      await Promise.all([refreshOrders(token), refreshMemory(token)]);
      setActiveTab("orders");
      showToast(`Order ${res.order_id} placed successfully!`, "success");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setCartBusy(false);
    }
  };

  const handleCancelOrder = async (orderId) => {
    if (!token) return;
    try {
      await apiCancelOrder(token, orderId, "Cancelled by user via web app");
      await refreshOrders(token);
      showToast(`Order ${orderId} cancelled`, "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleSaveProfile = async (updates) => {
    if (!token) return;
    setProfileBusy(true);
    try {
      const updated = await apiUpdateMe(token, updates);
      setProfile(updated);
      await loadCatalogDishes(updated);
      showToast("Dining profile updated", "success");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setProfileBusy(false);
    }
  };

  const handleSaveMemory = async (updates) => {
    if (!token) return;
    try {
      const updated = await apiUpdateMemory(token, updates);
      setMemory(updated);
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleSendMessage = async (text) => {
    if (!text.trim() || chatLoading) return;
    setApiError("");
    const userMsg = { id: `u-${Date.now()}`, role: "user", text };
    const botId = `b-${Date.now()}`;
    const placeholder = { id: botId, role: "assistant", text: "", tools: [], streaming: true };

    setMessages((prev) => [...prev, userMsg, placeholder]);
    setChatLoading(true);
    setStatusText("Understanding...");

    try {
      await apiStreamChat(
        token,
        {
          message: text,
          ...(conversationId ? { conversation_id: conversationId } : {}),
          cart_id: cartId,
          ...(preview?.confirmation_id ? { confirmation_id: preview.confirmation_id } : {}),
        },
        (event, data) => {
          if (event === "status") {
            setStatusText(data.message || "Working...");
          } else if (event === "tool_start") {
            setStatusText(`Running ${data.tool}...`);
            setMessages((prev) =>
              prev.map((m) =>
                m.id === botId
                  ? {
                      ...m,
                      tools: [
                        ...(m.tools || []),
                        { tool: data.tool, arguments: data.arguments, success: true, pending: true },
                      ],
                    }
                  : m
              )
            );
          } else if (event === "tool_end") {
            setMessages((prev) =>
              prev.map((m) => {
                if (m.id !== botId) return m;
                const tools = [...(m.tools || [])];
                const idx = tools.findLastIndex((t) => t.tool === data.tool && t.pending);
                const updated = {
                  tool: data.tool,
                  arguments: idx >= 0 ? tools[idx].arguments : undefined,
                  result: data.result,
                  success: data.success,
                  pending: false,
                };
                if (idx >= 0) tools[idx] = updated;
                else tools.push(updated);
                return { ...m, tools };
              })
            );
          } else if (event === "token") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === botId ? { ...m, text: (m.text || "") + (data.text || "") } : m
              )
            );
          } else if (event === "cart_update" && data.cart) {
            setCart(data.cart);
            setPreview(null);
          } else if (event === "confirmation_required" && data.confirmation) {
            setPreview(data.confirmation);
            setCartOpen(true);
          } else if (event === "order_update") {
            refreshOrders(token);
            refreshMemory(token);
          } else if (event === "done") {
            if (data.conversation_id) {
              setConversationId(data.conversation_id);
              setStoredConversationId(data.conversation_id);
            }
            const recs = data.recommendation_result?.recommendations;
            if (recs?.length > 0) {
              setFoods(recs);
              setFoodsTitle(
                `Genie recommendations (${data.recommendation_result.city || profile?.city || ""})`
              );
              setActiveTab("discover");
            }
            setMessages((prev) =>
              prev.map((m) =>
                m.id === botId
                  ? {
                      ...m,
                      text: m.text || data.message || "Done!",
                      source: data.nlu_source,
                      streaming: false,
                    }
                  : m
              )
            );
          } else if (event === "error") {
            setApiError(data.message);
            setMessages((prev) =>
              prev.map((m) =>
                m.id === botId ? { ...m, text: data.message, streaming: false } : m
              )
            );
          }
        }
      );
    } catch (err) {
      setApiError(err.message);
      setMessages((prev) =>
        prev.map((m) =>
          m.id === botId
            ? {
                ...m,
                text: "Couldn't reach the backend right now. Make sure FastAPI is running on port 8000.",
                streaming: false,
              }
            : m
        )
      );
    } finally {
      setChatLoading(false);
      setStatusText("");
    }
  };

  const handleClearChat = () => {
    setStoredConversationId("");
    setConversationId("");
    setMessages([WELCOME_MSG]);
  };

  const cartCount = (cart?.items || []).reduce((sum, i) => sum + i.quantity, 0);
  const activeOrderCount = orders.filter((o) => ACTIVE_ORDER_STATUSES.has(o.status)).length;

  return (
    <div className="app-shell">
      <TopBar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        profile={profile}
        cartCount={cartCount}
        orderCount={activeOrderCount}
        onOpenCart={() => setCartOpen(true)}
        backendOnline={backendOnline}
      />

      <main className="main-content">
        {activeTab === "discover" && (
          <section className="hero">
            <div className="hero-copy">
              <div className="eyebrow">
                <Sparkles size={14} /> ORDER FOOD FROM ANY AI ASSISTANT, OVER MCP
              </div>
              <h1>
                Good food.
                <br />
                <span>Verified &amp; safe.</span>
              </h1>
              <p>
                Real-time PostgreSQL catalog • Authenticated Streamable HTTP MCP (8 tools) •
                Dietary, allergen &amp; prompt-injection guardrails • Explicit confirmation flow.
              </p>
              <div className="hero-actions">
                <button
                  className="hero-button"
                  onClick={() => document.getElementById("chat-input")?.focus()}
                >
                  Chat with Genie <ArrowRight size={16} />
                </button>
                <button
                  className="secondary-btn"
                  onClick={() => setActiveTab("restaurants")}
                >
                  Browse {stats?.restaurants || 120} Restaurants
                </button>
              </div>
            </div>
            <div className="hero-stats">
              <div><strong>{stats?.restaurants || "—"}</strong><span>Restaurants</span></div>
              <div><strong>{stats?.dishes || "—"}</strong><span>Dishes</span></div>
              <div><strong>{stats?.cities?.length || 6}</strong><span>Cities</span></div>
              <div><strong>8</strong><span>MCP Tools</span></div>
            </div>
          </section>
        )}

        <section className="content-grid">
          <div className="primary-pane">
            {activeTab === "discover" && (
              <DishGrid
                foods={foods}
                loading={foodsLoading}
                search={search}
                setSearch={setSearch}
                activeFilter={activeFilter}
                setActiveFilter={setActiveFilter}
                onAddToCart={handleAddToCart}
                addingDishId={addingDishId}
                profile={profile}
                title={foodsTitle}
              />
            )}

            {activeTab === "restaurants" && (
              <RestaurantBrowser
                profile={profile}
                onAddToCart={handleAddToCart}
                addingDishId={addingDishId}
                onError={(msg) => showToast(msg, "error")}
              />
            )}

            {activeTab === "orders" && (
              <OrdersPanel
                orders={orders}
                loading={ordersLoading}
                onRefresh={() => refreshOrders(token)}
                onCancel={handleCancelOrder}
              />
            )}

            {activeTab === "profile" && (
              <ProfilePanel
                profile={profile}
                memory={memory}
                onSaveProfile={handleSaveProfile}
                onSaveMemory={handleSaveMemory}
                onCreateNewSession={() => initSession(true)}
                busy={profileBusy}
              />
            )}
          </div>

          <ChatPanel
            messages={messages}
            onSendMessage={handleSendMessage}
            loading={chatLoading}
            statusText={statusText}
            apiError={apiError}
            onClearChat={handleClearChat}
          />
        </section>

        <footer className="footer">
          <div className="brand">
            <span className="brand-icon"><Leaf size={17} /></span>
            <span>Twiggy<span className="brand-highlight">Genie</span></span>
          </div>
          <span><ShieldCheck size={13} /> Authenticated MCP Server at <code>/mcp</code></span>
        </footer>
      </main>

      <CartDrawer
        open={cartOpen}
        onClose={() => setCartOpen(false)}
        cart={cart}
        profile={profile}
        preview={preview}
        onUpdateQty={handleUpdateQty}
        onRemove={handleRemoveItem}
        onPreviewOrder={handlePreviewOrder}
        onPlaceOrder={handlePlaceOrder}
        onClearPreview={() => setPreview(null)}
        busy={cartBusy}
      />

      <Toast toast={toast} onClose={() => setToast(null)} />
    </div>
  );
}
