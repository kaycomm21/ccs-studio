import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { readJson, writeJson } from "../lib/storage";
import type { CartCuePayload } from "../lib/issues";

type CartCtxValue = {
  items: CartCuePayload[];
  open: boolean;
  setOpen: (v: boolean) => void;
  add: (item: CartCuePayload) => void;
  remove: (id: string) => void;
  setGroup: (id: string, group: string) => void;
  clear: () => void;
  has: (id: string) => boolean;
};

const CartCtx = createContext<CartCtxValue | null>(null);

const isCartList = (v: unknown): v is CartCuePayload[] =>
  Array.isArray(v) && v.every((x) => typeof x === "object" && x !== null && typeof (x as CartCuePayload).id === "string");

export function CartProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<CartCuePayload[]>(() => readJson<CartCuePayload[]>("ccs.cart", [], isCartList));
  const [open, setOpen] = useState(false);

  useEffect(() => {
    writeJson("ccs.cart", items);
  }, [items]);

  const add = (item: CartCuePayload) =>
    setItems((prev) => (prev.some((x) => x.id === item.id) ? prev : [...prev, item]));
  const remove = (id: string) => setItems((prev) => prev.filter((x) => x.id !== id));
  const setGroup = (id: string, group: string) =>
    setItems((prev) => prev.map((x) => (x.id === id ? { ...x, group } : x)));
  const clear = () => setItems([]);
  const has = (id: string) => items.some((x) => x.id === id);

  return (
    <CartCtx.Provider value={{ items, open, setOpen, add, remove, setGroup, clear, has }}>
      {children}
    </CartCtx.Provider>
  );
}

export function useCart(): CartCtxValue {
  const ctx = useContext(CartCtx);
  if (!ctx) throw new Error("CartProvider가 필요합니다");
  return ctx;
}
