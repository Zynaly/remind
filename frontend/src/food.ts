// Real photographs bundled in public/photos (credits in public/photos/CREDITS.txt).
const DISHES: [RegExp, string][] = [
  [/aloo gobi/i, "aloo-gobi"], [/bhindi/i, "bhindi-masala"], [/aloo matar/i, "aloo-matar"], [/phali/i, "aloo-phaliyan"],
  [/matar pulao/i, "matar-pulao"], [/pulao|biryani|rice/i, "vegetable-pulao"], [/masoor/i, "masoor-daal"],
  [/moong/i, "moong-daal"], [/da+l/i, "chana-daal"], [/kala chana|chickpea/i, "kala-chana-curry"],
  [/lobia|bean/i, "lobia-masala"], [/karahi/i, "chicken-karahi"], [/aloo chicken/i, "aloo-chicken"],
  [/chicken/i, "chicken-salan"], [/gobi|cauli/i, "aloo-gobi"], [/vegetable|sabzi/i, "aloo-gobi"],
];
const ITEMS: Record<string, string> = {
  onion: "onion", tomato: "tomato", potato: "potato", cauliflower: "cauliflower", okra: "okra", peas: "peas",
  carrot: "carrot", "green beans": "green-beans", "green chilli": "green-chilli", ginger: "ginger", garlic: "garlic",
  "coriander leaves": "coriander", yogurt: "yogurt", "cooking oil": "cooking-oil", salt: "salt",
  "red chilli powder": "red-chilli-powder", turmeric: "turmeric", cumin: "cumin", "garam masala": "garam-masala",
  "black pepper": "black-pepper", "chana daal": "chana-split", "moong daal": "moong-split", "masoor daal": "masoor-daal",
  lobia: "lobia", "kala chana": "kala-chana", chicken: "chicken", "basmati rice": "basmati-rice", "wheat flour": "wheat-flour",
};
// Shown wherever there is no photograph for a key.
const ICONS: [RegExp, string][] = [
  [/karahi|curry-bowl/, "🍛"], [/pulao|rice/, "🍚"], [/wheat/, "🌾"], [/chilli/, "🌶️"], [/green-beans|okra|peas|bhindi/, "🫛"],
  [/daal|lobia|chana|moong|phali/, "🫘"], [/chicken/, "🍗"], [/gobi|cauliflower/, "🥦"], [/matar/, "🫛"],
  [/onion/, "🧅"], [/tomato/, "🍅"], [/potato/, "🥔"], [/carrot/, "🥕"], [/ginger/, "🫚"], [/garlic/, "🧄"],
  [/coriander/, "🌿"], [/yogurt/, "🥛"], [/oil/, "🫗"], [/salt|cumin|turmeric|masala|pepper/, "🧂"],
];
export const iconFor = (photo: string) => ICONS.find(([pattern]) => pattern.test(photo.split("/").pop()!))?.[1] ?? "🍽️";

const src = (key: string) => `/photos/${key}.webp`;

export const dishPhoto = (name: string) => src(DISHES.find(([pattern]) => pattern.test(name))?.[1] ?? "thali");
/** Items without a picture of their own (added later) get the general meal photo. */
export const itemPhoto = (name: string) => src(ITEMS[name.toLowerCase()] ?? "thali");
