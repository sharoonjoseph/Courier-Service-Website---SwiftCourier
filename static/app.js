// Shipment price estimator
const serviceType = document.querySelector("#serviceType");
const weightInput = document.querySelector("#weight");
const priceEstimate = document.querySelector("#priceEstimate");

function updateEstimate() {
  if (!serviceType || !weightInput || !priceEstimate) return;
  const rates = { Standard: 120, Express: 250, International: 850 };
  const weight = Number(weightInput.value) || 0;
  const base = rates[serviceType.value] || 120;
  const price = base + Math.max(0, weight - 1) * 35;
  priceEstimate.textContent = "₹" + price.toFixed(2);
}
serviceType?.addEventListener("change", updateEstimate);
weightInput?.addEventListener("input", updateEstimate);
updateEstimate();

// Client-side table filtering can be added here as a progressive enhancement.
