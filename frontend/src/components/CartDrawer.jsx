import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Minus,
  Plus,
  ShieldCheck,
  Trash2,
  X,
} from "lucide-react";
import { foodEmoji } from "./DishGrid";

export default function CartDrawer({
  open,
  onClose,
  cart,
  profile,
  preview,
  onUpdateQty,
  onRemove,
  onPreviewOrder,
  onPlaceOrder,
  onClearPreview,
  busy,
}) {
  const [address, setAddress] = useState(profile?.delivery_address || "");
  const [largeOrderConfirmed, setLargeOrderConfirmed] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(null);

  useEffect(() => {
    if (profile?.delivery_address && !address) {
      setAddress(profile.delivery_address);
    }
  }, [profile?.delivery_address]);

  useEffect(() => {
    setLargeOrderConfirmed(false);
  }, [preview?.confirmation_id]);

  useEffect(() => {
    if (!preview?.expires_at) {
      setSecondsLeft(null);
      return;
    }
    const tick = () => {
      const diff = Math.max(
        0,
        Math.floor((new Date(preview.expires_at).getTime() - Date.now()) / 1000)
      );
      setSecondsLeft(diff);
    };
    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [preview?.expires_at]);

  const items = cart?.items || [];
  const total = Number(cart?.total || 0);
  const itemCount = items.reduce((s, i) => s + i.quantity, 0);
  const needsLargeConfirm = Boolean(preview?.requires_large_order_confirmation);
  const previewExpired = secondsLeft === 0;

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="drawer-backdrop"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
        >
          <motion.aside
            className="cart-drawer"
            initial={{ x: 420 }}
            animate={{ x: 0 }}
            exit={{ x: 420 }}
            transition={{ type: "spring", damping: 28, stiffness: 280 }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="drawer-heading">
              <div>
                <span className="eyebrow">AUTHENTICATED CART</span>
                <h2>Your Cart ({itemCount})</h2>
              </div>
              <button className="close-button" onClick={onClose} aria-label="Close cart">
                <X size={18} />
              </button>
            </div>

            {items.length === 0 ? (
              <div className="empty-cart">
                <span>🛍️</span>
                <h3>Your cart is empty</h3>
                <p>Add dishes from Discover, Restaurants, or ask Genie AI.</p>
              </div>
            ) : (
              <>
                <div className="cart-items">
                  {items.map((item) => (
                    <div className="cart-item" key={item.dish_id}>
                      <span className="cart-food-emoji">{foodEmoji(item.dish_name)}</span>
                      <div className="cart-item-info">
                        <b>{item.dish_name}</b>
                        <small>{item.restaurant_name}</small>
                        <strong>₹{Number(item.subtotal).toFixed(2)}</strong>
                      </div>
                      <div className="quantity-controls">
                        <button
                          onClick={() => onUpdateQty(item.dish_id, item.quantity - 1)}
                          disabled={busy}
                          aria-label="Decrease quantity"
                        >
                          <Minus size={13} />
                        </button>
                        <span>{item.quantity}</span>
                        <button
                          onClick={() => onUpdateQty(item.dish_id, item.quantity + 1)}
                          disabled={busy || item.quantity >= 20}
                          aria-label="Increase quantity"
                        >
                          <Plus size={13} />
                        </button>
                        <button
                          className="remove-item-btn"
                          onClick={() => onRemove(item.dish_id)}
                          disabled={busy}
                          aria-label="Remove item"
                        >
                          <Trash2 size={13} />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>

                <div className="cart-checkout-area">
                  <div className="address-field">
                    <label htmlFor="delivery-address-input">Delivery Address</label>
                    <input
                      id="delivery-address-input"
                      value={address}
                      onChange={(e) => {
                        setAddress(e.target.value);
                        if (preview) onClearPreview?.();
                      }}
                      placeholder="Enter delivery address (min 5 chars)"
                    />
                  </div>

                  <div className="cart-summary">
                    <div><span>Items total</span><b>₹{total.toFixed(2)}</b></div>
                    {preview?.eta && (
                      <div>
                        <span><Clock size={12} /> Estimated delivery</span>
                        <span>{preview.eta.estimated_delivery_minutes} mins</span>
                      </div>
                    )}
                    <div className="cart-total"><span>Total</span><strong>₹{total.toFixed(2)}</strong></div>
                  </div>

                  {!preview ? (
                    <button
                      className="primary-btn full-width"
                      onClick={() => onPreviewOrder(address)}
                      disabled={busy || address.trim().length < 5}
                    >
                      <ShieldCheck size={16} />{" "}
                      {busy ? "Validating order..." : "Preview Order & Get Confirmation ID"}
                    </button>
                  ) : (
                    <div className="confirmation-box">
                      <div className="conf-header">
                        <CheckCircle2 size={16} />
                        <span>Order Preview Ready</span>
                        {secondsLeft !== null && (
                          <em className={previewExpired ? "conf-expired" : ""}>
                            {previewExpired
                              ? "Expired"
                              : `${Math.floor(secondsLeft / 60)}:${String(secondsLeft % 60).padStart(2, "0")}`}
                          </em>
                        )}
                      </div>
                      <div className="conf-id">
                        <small>Confirmation ID</small>
                        <code>{preview.confirmation_id}</code>
                      </div>
                      {preview.eta?.eta_basis && (
                        <p className="eta-note">ETA basis: {preview.eta.eta_basis}</p>
                      )}
                      {preview.warnings?.map((w, idx) => (
                        <div className="conf-warning" key={idx}>
                          <AlertTriangle size={14} /> <span>{w}</span>
                        </div>
                      ))}

                      {needsLargeConfirm && (
                        <label className="large-confirm-check">
                          <input
                            type="checkbox"
                            checked={largeOrderConfirmed}
                            onChange={(e) => setLargeOrderConfirmed(e.target.checked)}
                          />
                          <span>
                            I explicitly confirm placing this high-value order of{" "}
                            <strong>₹{Number(preview.total).toFixed(2)}</strong> (exceeds ₹2,000).
                          </span>
                        </label>
                      )}

                      <div className="conf-actions">
                        <button className="secondary-btn" onClick={() => onPreviewOrder(address)} disabled={busy}>
                          Refresh
                        </button>
                        <button
                          className="primary-btn"
                          disabled={
                            busy ||
                            previewExpired ||
                            (needsLargeConfirm && !largeOrderConfirmed)
                          }
                          onClick={() =>
                            onPlaceOrder({
                              confirmation_id: preview.confirmation_id,
                              delivery_address: preview.delivery_address,
                              confirm_large_order: needsLargeConfirm ? largeOrderConfirmed : false,
                              approved_total: needsLargeConfirm ? Number(preview.total) : null,
                            })
                          }
                        >
                          {busy ? "Placing..." : `Place Order • ₹${Number(preview.total).toFixed(2)}`}
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </>
            )}
          </motion.aside>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
