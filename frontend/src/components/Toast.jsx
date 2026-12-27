import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, CheckCircle2, Info, X } from "lucide-react";

export default function Toast({ toast, onClose }) {
  return (
    <AnimatePresence>
      {toast && (
        <motion.div
          className={`toast toast-${toast.type || "info"}`}
          initial={{ opacity: 0, y: 24, scale: 0.96 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 24, scale: 0.96 }}
          role="status"
        >
          {toast.type === "error" ? (
            <AlertTriangle size={17} />
          ) : toast.type === "success" ? (
            <CheckCircle2 size={17} />
          ) : (
            <Info size={17} />
          )}
          <span>{toast.message}</span>
          <button onClick={onClose} aria-label="Dismiss notification">
            <X size={15} />
          </button>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
