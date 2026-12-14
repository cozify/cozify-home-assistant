// The Cozify HAN integration (cozify_han) and this one both define the dashboard type custom:cozify-han while a
// HAN moves here, in whichever order Home Assistant loads them. Checks that this one answers for a HAN of its
// own, and the earlier one for a HAN that has not moved. Run: node tests/js/run-han-coexist.mjs
const file = new URL("../../custom_components/cozify/frontend/cozify-han-strategy.js", import.meta.url);
const registry = new Map();
globalThis.HTMLElement = class {};
globalThis.window = globalThis;
globalThis.location = { pathname: "/cozify-han/overview" };
globalThis.document = { createElement: (tag) => ({ tag }), querySelector: () => null };
globalThis.customElements = {
  define: (tag, cls) => {
    if (registry.has(tag)) throw new Error(`${tag} defined twice`);
    registry.set(tag, cls);
  },
  get: (tag) => registry.get(tag),
  whenDefined: async () => true,
};
const failures = [];
const check = (ok, what) => { if (!ok) failures.push(what); };
const hass = (meters) => ({ language: "en", locale: { language: "en" }, states: {},
  callWS: async ({ type }) => (type === "cozify/han_dashboard" ? { meters } : {}) });

// 1. The old integration first: its classes are defined, this file hands over to itself when it has a HAN.
class Old extends HTMLElement {
  static async generate() { return { title: "old" }; }
  static async getConfigElement() { return document.createElement("cozify-han-strategy-editor"); }
}
registry.set("ll-strategy-dashboard-cozify-han", Old);
registry.set("cozify-han-strategy-editor", class {});
await import(`${file}?old-first`);
const strategy = registry.get("ll-strategy-dashboard-cozify-han");
check(strategy === Old, "the old class stays defined");
check((await strategy.generate({}, hass([]))).title === "old", "no HAN here: the old integration answers");
check((await strategy.getConfigElement()).tag === "cozify-han-strategy-editor", "no HAN here: the old editor");
const meter = { entry_id: "e1", title: "Home", entities: {} };
check((await strategy.generate({ luxury: false }, hass([meter]))).title === "Cozify HAN", "a HAN here: this one answers");
check((await strategy.getConfigElement()).tag === "cozify-han-strategy-editor-cozify", "a HAN here: this editor");
check(registry.has("cozify-han-strategy-editor-cozify"), "this editor defined beside the old one");
// two HANs, one moved here: a dashboard that names the other stays with the old integration, and one that
// names the moved one's old entry shows it here
const moved = { ...meter, entry_id: "new1", moved_from: "old1", title: "Moved" };
check((await strategy.generate({ entry_id: "old2" }, hass([moved]))).title === "old", "an entry not moved: old one");
check((await strategy.generate({ entry_id: "old1", luxury: false }, hass([moved]))).title === "Cozify HAN",
  "a moved entry named by its old id: this one");

// 2. This one first: defined as usual; the old integration's guard leaves it alone.
registry.clear();
await import(`${file}?new-first`);
const own = registry.get("ll-strategy-dashboard-cozify-han");
check(own && own !== Old && registry.has("cozify-han-strategy-editor"), "defined as usual when first");

if (failures.length) {
  console.error(failures.join("\n"));
  process.exit(1);
}
console.log("both load orders checked");
