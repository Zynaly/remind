export type Unit = "g" | "ml" | "pcs";
export interface Item {
  id: number; name: string; base_unit: Unit; quantity: number; low_stock_threshold: number;
  purchased_on: string | null; price_pkr: number | null; price_quantity: number | null; low: boolean;
}
export interface Category { id: number; name: string }
export interface Ingredient { item_id: number; name?: string; quantity: number; unit: string; scaled?: string }
export interface Recipe {
  id: number; name: string; category_id: number; category: string; servings: number;
  instructions: string; active: boolean; household_size: number; ingredients: Ingredient[];
}
export interface Day {
  id: number; weekday: number; category_id: number; category: string; recipe_id: number | null;
  recipe: string | null; meal_time: string; auto_generate: boolean;
}
export interface Menu {
  id: number; date: string; weekday: string; recipe_id: number | null; dish: string;
  category: string; source: string; reason: string; cooked: boolean;
}
export interface Line {
  item_id: number; name: string; unit: Unit; required: number; available: number; extra: number;
  to_buy: number; removed: boolean; pack: boolean; purchased: number; estimated_cost: number | null;
}
export interface Shopping {
  menu_id: number; menu_date: string; dish: string; cooked: boolean; lines: Line[];
  estimated_total: number; unpriced: string[];
}

export const fmt = (q: number, unit: string) => {
  const big = q >= 1000 && (unit === "g" || unit === "ml");
  const value = Math.round((big ? q / 1000 : q) * 100) / 100;
  return `${value} ${big ? (unit === "g" ? "kg" : "l") : unit}`;
};
