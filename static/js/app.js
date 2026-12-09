const API = "/api";
const $ = (selector) => document.querySelector(selector);
let token = localStorage.getItem("park_token");
let currentRole = localStorage.getItem("park_role") || "";
let currentUsername = localStorage.getItem("park_username") || "";

const titles = {
  inicio: "Resumen general", vehiculos: "Gestión de vehículos",
  espacios: "Gestión de espacios", tarifas: "Gestión de tarifas",
  ingreso: "Registrar ingreso", activos: "Vehículos dentro", reportes: "Reportes"
};

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, c => ({
    "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#039;"
  }[c]));
}
function showNotice(message, type = "success") {
  const el = $("#notice");
  el.textContent = message;
  el.className = `notice ${type}`;
  el.classList.remove("hidden");
  window.scrollTo({top: 0, behavior: "smooth"});
  setTimeout(() => el.classList.add("hidden"), 5000);
}
async function api(path, options = {}) {
  const headers = {...(options.headers || {})};
  if (options.body) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`${API}${path}`, {...options, headers});
  const raw = await response.text();
  let data = {};
  try { data = raw ? JSON.parse(raw) : {}; } catch { data = {error: raw}; }
  if (response.status === 401) {
    logout();
    throw new Error(data.error || "Tu sesión expiró. Inicia sesión nuevamente.");
  }
  if (!response.ok) throw new Error(data.error || data.mensaje || `Error ${response.status}`);
  return data;
}
function setLoggedIn(user, role) {
  currentUsername = user;
  currentRole = role;
  localStorage.setItem("park_username", user);
  localStorage.setItem("park_role", role);
  $("#loginView").classList.add("hidden");
  $("#appView").classList.remove("hidden");
  $("#currentUser").textContent = user;
  $("#currentRole").textContent = role;
  $("#userAvatar").textContent = (user[0] || "U").toUpperCase();
  document.querySelectorAll(".admin-only").forEach(el => {
    el.classList.toggle("hidden", role !== "ADMIN");
  });
  navigate("inicio");
}
function logout() {
  token = null;
  localStorage.removeItem("park_token");
  localStorage.removeItem("park_role");
  localStorage.removeItem("park_username");
  $("#appView").classList.add("hidden");
  $("#loginView").classList.remove("hidden");
  $("#password").value = "";
}
function navigate(section) {
  if (section === "reportes" && currentRole !== "ADMIN") {
    showNotice("No tienes permiso para acceder a los reportes.", "error");
    return;
  }
  document.querySelectorAll(".page-section").forEach(el => el.classList.add("hidden"));
  $(`#section-${section}`).classList.remove("hidden");
  document.querySelectorAll(".nav-link").forEach(el => el.classList.toggle("active", el.dataset.section === section));
  $("#pageTitle").textContent = titles[section] || "Panel";
  const loaders = {
    inicio: loadDashboard, vehiculos: loadVehicles, espacios: loadSpaces,
    tarifas: loadTariffs, activos: loadActive
  };
  if (loaders[section]) loaders[section]().catch(e => showNotice(e.message, "error"));
}

function renderTable(container, columns, rows, emptyText = "No hay registros para mostrar.") {
  const el = $(container);
  if (!rows || rows.length === 0) {
    el.innerHTML = `<div class="empty">${escapeHtml(emptyText)}</div>`;
    return;
  }
  el.innerHTML = `<table><thead><tr>${columns.map(c => `<th>${c.label}</th>`).join("")}</tr></thead><tbody>${
    rows.map(row => `<tr>${columns.map(c => `<td>${c.render ? c.render(row) : escapeHtml(row[c.key])}</td>`).join("")}</tr>`).join("")
  }</tbody></table>`;
}
const statusPill = value => `<span class="pill ${String(value || "").toLowerCase()}">${escapeHtml(value || "—")}</span>`;
const money = value => `Bs ${Number(value || 0).toFixed(2)}`;

async function loadDashboard() {
  const [vehicles, spaces, active] = await Promise.all([
    api("/vehiculos"), api("/espacios"), api("/registros/activos")
  ]);
  $("#statVehicles").textContent = vehicles.length;
  $("#statSpaces").textContent = spaces.length;
  $("#statAvailable").textContent = spaces.filter(s => s.estado === "DISPONIBLE").length;
  $("#statActive").textContent = active.length;
  renderTable("#dashboardActive", [
    {label:"Placa", key:"placa"}, {label:"Tipo", key:"tipo"},
    {label:"Espacio", key:"espacio"}, {label:"Ingreso", key:"fecha_ingreso"}
  ], active.slice(0, 5));
}
async function loadVehicles() {
  const rows = await api("/vehiculos");
  renderTable("#vehiclesTable", [
    {label:"ID", key:"id_vehiculo"}, {label:"Placa", key:"placa"},
    {label:"Tipo", key:"tipo"}, {label:"Marca", key:"marca"},
    {label:"Modelo", key:"modelo"}, {label:"CI propietario", key:"ci_propietario"}
  ], rows);
}
async function loadSpaces() {
  const rows = await api("/espacios");
  renderTable("#spacesTable", [
    {label:"ID", key:"id_espacio"}, {label:"Código", key:"codigo"},
    {label:"Zona", key:"zona"}, {label:"Tipo", key:"tipo"},
    {label:"Estado", render:r => statusPill(r.estado)}
  ], rows);
}
async function loadTariffs() {
  const rows = await api("/tarifas");
  renderTable("#tariffsTable", [
    {label:"ID", key:"id_tarifa"}, {label:"Tipo", key:"tipo"},
    {label:"Precio/hora", render:r => money(r.precio_hora)},
    {label:"Máximo/día", render:r => r.precio_dia_max == null ? "Sin tope" : money(r.precio_dia_max)},
    {label:"Estado", render:r => statusPill(r.estado)}
  ], rows);
}
async function loadActive() {
  const rows = await api("/registros/activos");
  renderTable("#activeTable", [
    {label:"Registro", key:"id_registro"}, {label:"Placa", key:"placa"},
    {label:"Tipo", key:"tipo"}, {label:"Espacio", key:"espacio"},
    {label:"Fecha de ingreso", key:"fecha_ingreso"},
    {label:"Acción", render:r => `<button class="action-btn" data-exit="${Number(r.id_registro)}">Registrar salida</button>`}
  ], rows, "No hay vehículos dentro del estacionamiento.");
}
function formObject(form) {
  return Object.fromEntries(new FormData(form).entries());
}
async function submitForm(formSelector, endpoint, successMessage, transform = x => x) {
  const form = $(formSelector);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    try {
      await api(endpoint, {method:"POST", body:JSON.stringify(transform(formObject(form)))});
      form.reset();
      showNotice(successMessage);
      const activeSection = document.querySelector(".page-section:not(.hidden)")?.id?.replace("section-", "");
      navigate(activeSection || "inicio");
      if (activeSection === "inicio") await loadDashboard();
    } catch (e) { showNotice(e.message, "error"); }
    finally { button.disabled = false; }
  });
}
$("#loginForm").addEventListener("submit", async event => {
  event.preventDefault();
  $("#loginError").textContent = "";
  const data = formObject(event.currentTarget);
  try {
    const result = await fetch(`${API}/login`, {
      method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data)
    });
    const body = await result.json();
    if (!result.ok) throw new Error(body.error || "No se pudo iniciar sesión.");
    token = body.access_token;
    localStorage.setItem("park_token", token);
    setLoggedIn(body.username, body.rol);
  } catch (e) { $("#loginError").textContent = e.message; }
});
$("#logoutBtn").addEventListener("click", logout);
$("#mainNav").addEventListener("click", event => {
  const button = event.target.closest("[data-section]");
  if (button) navigate(button.dataset.section);
});
document.addEventListener("click", event => {
  const go = event.target.closest("[data-go]");
  if (go) navigate(go.dataset.go);
  const exit = event.target.closest("[data-exit]");
  if (exit) registerExit(exit.dataset.exit, exit);
});
async function registerExit(id, button) {
  if (!confirm("¿Confirmas registrar la salida de este vehículo?")) return;
  button.disabled = true;
  try {
    const result = await api(`/registros/${id}/salida`, {method:"PATCH"});
    showNotice(`Salida registrada. ${result.horas} hora(s) cobradas. Total: ${money(result.importe)}.`);
    await loadActive();
  } catch (e) { showNotice(e.message, "error"); button.disabled = false; }
}
submitForm("#vehicleForm", "/vehiculos", "Vehículo registrado correctamente.");
submitForm("#spaceForm", "/espacios", "Espacio registrado correctamente.");
submitForm("#tariffForm", "/tarifas", "Tarifa registrada correctamente.", data => ({
  ...data, precio_dia_max: data.precio_dia_max === "" ? null : Number(data.precio_dia_max),
  precio_hora: Number(data.precio_hora)
}));
$("#entryForm").addEventListener("submit", async event => {
  event.preventDefault();
  const data = formObject(event.currentTarget);
  try {
    const result = await api("/registros/ingreso", {method:"POST", body:JSON.stringify({id_vehiculo:Number(data.id_vehiculo)})});
    event.currentTarget.reset();
    showNotice(result.mensaje);
    navigate("activos");
  } catch (e) { showNotice(e.message, "error"); }
});
$("#reportForm").addEventListener("submit", async event => {
  event.preventDefault();
  const data = formObject(event.currentTarget);
  if (data.desde > data.hasta) return showNotice("La fecha inicial no puede ser posterior a la fecha final.", "error");
  try {
    const rows = await api(`/reportes?desde=${encodeURIComponent(data.desde)}&hasta=${encodeURIComponent(data.hasta)}`);
    const total = rows.reduce((sum, r) => sum + Number(r.total || 0), 0);
    const count = rows.reduce((sum, r) => sum + Number(r.vehiculos || 0), 0);
    $("#reportSummary").textContent = `Total recaudado: ${money(total)} · Vehículos: ${count}`;
    $("#reportSummary").classList.remove("hidden");
    renderTable("#reportTable", [
      {label:"Fecha", key:"fecha"}, {label:"Vehículos", key:"vehiculos"},
      {label:"Ingresos", render:r => money(r.total)}
    ], rows, "No existen salidas registradas en ese periodo.");
  } catch (e) { showNotice(e.message, "error"); }
});
$("#refreshDashboard").addEventListener("click", () => loadDashboard().then(() => showNotice("Resumen actualizado.")).catch(e => showNotice(e.message, "error")));
$("#reloadVehicles").addEventListener("click", () => loadVehicles().catch(e => showNotice(e.message, "error")));
$("#reloadSpaces").addEventListener("click", () => loadSpaces().catch(e => showNotice(e.message, "error")));
$("#reloadTariffs").addEventListener("click", () => loadTariffs().catch(e => showNotice(e.message, "error")));
$("#reloadActive").addEventListener("click", () => loadActive().catch(e => showNotice(e.message, "error")));

if (token && currentUsername && currentRole) {
  setLoggedIn(currentUsername, currentRole);
} else {
  $("#loginView").classList.remove("hidden");
  $("#appView").classList.add("hidden");
}
