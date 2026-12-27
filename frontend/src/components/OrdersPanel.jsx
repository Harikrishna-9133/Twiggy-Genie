import { CheckCircle2, Clock, MapPin, Package, RefreshCw, XCircle } from "lucide-react";

const LIFECYCLE = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];

const STEP_LABELS = {
  PLACED: "Placed",
  ACCEPTED: "Accepted",
  PREPARING: "Preparing",
  OUT_FOR_DELIVERY: "On the way",
  DELIVERED: "Delivered",
};

export default function OrdersPanel({ orders, loading, onRefresh, onCancel }) {
  return (
    <div className="orders-section">
      <div className="section-heading">
        <div>
          <div className="eyebrow">REAL-TIME ORDER TRACKING</div>
          <h2>Your Orders</h2>
          <p>Active orders advance automatically through the delivery lifecycle.</p>
        </div>
        <button className="secondary-btn" onClick={onRefresh} disabled={loading}>
          <RefreshCw size={14} className={loading ? "spin" : ""} /> Refresh
        </button>
      </div>

      {orders.length === 0 ? (
        <div className="empty-food">
          <Package size={38} />
          <h3>No orders yet</h3>
          <p>Add dishes to your cart, preview your order, and place it securely.</p>
        </div>
      ) : (
        <div className="orders-list">
          {orders.map((order) => {
            const isCancelled = order.status === "CANCELLED";
            const currentIdx = LIFECYCLE.indexOf(order.status);

            return (
              <article className="order-card" key={order.order_id}>
                <div className="order-card-head">
                  <div>
                    <span className="order-id">{order.order_id}</span>
                    <h3>{order.restaurant?.name || "Twiggy Genie Order"}</h3>
                    <small className="order-addr">
                      <MapPin size={12} /> {order.delivery_address}
                    </small>
                  </div>
                  <div className="order-head-right">
                    <span className={`order-status status-${order.status.toLowerCase()}`}>
                      {isCancelled ? <XCircle size={13} /> : <CheckCircle2 size={13} />}
                      {order.status.replaceAll("_", " ")}
                    </span>
                    <strong>₹{Number(order.total).toFixed(2)}</strong>
                  </div>
                </div>

                {!isCancelled ? (
                  <div className="lifecycle-bar">
                    {LIFECYCLE.map((step, idx) => {
                      const done = idx <= currentIdx;
                      const active = idx === currentIdx;
                      return (
                        <div className={`lc-step ${done ? "lc-done" : ""} ${active ? "lc-active" : ""}`} key={step}>
                          <div className="lc-dot" />
                          <span>{STEP_LABELS[step]}</span>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <div className="cancelled-banner">
                    <XCircle size={15} />
                    <span>Cancelled{order.cancellation_reason ? `: ${order.cancellation_reason}` : ""}</span>
                  </div>
                )}

                <div className="order-items-mini">
                  {order.items?.map((item, idx) => (
                    <span key={`${item.dish_id}-${idx}`}>
                      {item.quantity} × {item.dish_name} (₹{Number(item.subtotal).toFixed(0)})
                    </span>
                  ))}
                </div>

                <div className="order-card-footer">
                  <div className="eta-summary">
                    <Clock size={13} />
                    <span>
                      ETA: {order.eta?.estimated_delivery_minutes ?? "—"} min
                      {order.eta?.distance_km != null
                        ? ` • ${order.eta.distance_km} km`
                        : " • Prep + buffer"}
                    </span>
                  </div>
                  {order.cancellable && (
                    <button
                      className="danger-btn"
                      onClick={() => onCancel(order.order_id)}
                    >
                      Cancel Order
                    </button>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
