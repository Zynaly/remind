const RULES: [RegExp, string][] = [
  [/karahi/i, "🍛"], [/pulao|biryani|rice/i, "🍚"], [/daal|dal\b/i, "🍲"], [/lobia|chana|bean|phali/i, "🫘"],
  [/chicken/i, "🍗"], [/bhindi|okra/i, "🫛"], [/gobi|cauli|vegetable|sabzi/i, "🥦"], [/aloo|potato/i, "🥔"],
];
export const dishIcon = (text: string) => RULES.find(([pattern]) => pattern.test(text))?.[1] ?? "🍽️";

const ITEMS: Record<string, string> = {
  onion: "🧅", tomato: "🍅", potato: "🥔", cauliflower: "🥦", okra: "🫛", peas: "🫛", carrot: "🥕",
  "green beans": "🫛", "green chilli": "🌶️", ginger: "🫚", garlic: "🧄", "coriander leaves": "🌿",
  yogurt: "🥛", "cooking oil": "🫗", salt: "🧂", "red chilli powder": "🌶️", "chana daal": "🫘",
  "moong daal": "🫘", lobia: "🫘", "kala chana": "🫘", chicken: "🍗", "basmati rice": "🍚", "wheat flour": "🌾",
};
export const itemIcon = (name: string) => ITEMS[name.toLowerCase()] ?? "🥄";
