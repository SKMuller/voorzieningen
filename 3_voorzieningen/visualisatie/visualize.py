"""
Genereert een interactieve HTML-kaart om de resultaten van de supermarkt-, huisarts- en apotheekvalidatie te bekijken.
Leest de processed CSV-bestanden en schrijft een losstaande HTML-visualisatie in deze map.

Gebruik:
    python 3_voorzieningen/visualisatie/visualize.py
"""

from pathlib import Path
import json
import pandas as pd

# Paden bepalen
BASE_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = BASE_DIR / "3_voorzieningen" / "processed"
OUTPUT_HTML = BASE_DIR / "3_voorzieningen" / "visualisatie" / "visualisatie_kaart.html"

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="nl">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>DUS Voorzieningen - Kaart Visualisatie</title>
  
  <!-- Leaflet CSS & JS -->
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="" />
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin=""></script>
  
  <!-- CDNs voor Icons en Fonts -->
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" />
  <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap" rel="stylesheet">
  
  <!-- Chart.js voor statistieken -->
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>

  <style>
    :root {
      --bg-main: #0b0f19;
      --bg-panel: rgba(22, 30, 49, 0.85);
      --bg-card: rgba(30, 41, 67, 0.5);
      --border-color: rgba(255, 255, 255, 0.08);
      --text-main: #f3f4f6;
      --text-secondary: #9ca3af;
      
      --color-within: #00e676;
      --color-nearest: #2979ff;
      --color-nomatch: #ff1744;
      
      --glow-cyan: #00f2fe;
      --glow-violet: #9b51e0;
      
      --font-family: 'Outfit', sans-serif;
    }

    * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }

    body {
      font-family: var(--font-family);
      background-color: var(--bg-main);
      color: var(--text-main);
      height: 100vh;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }

    /* Header */
    header {
      background: linear-gradient(135deg, #111827 0%, #030712 100%);
      border-bottom: 1px solid var(--border-color);
      padding: 15px 25px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      z-index: 1000;
      box-shadow: 0 4px 20px rgba(0, 0, 0, 0.5);
    }

    .header-title h1 {
      font-size: 1.4rem;
      font-weight: 700;
      background: linear-gradient(90deg, var(--glow-cyan), var(--glow-violet));
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      margin-bottom: 2px;
    }

    .header-title p {
      font-size: 0.85rem;
      color: var(--text-secondary);
    }

    .header-controls {
      display: flex;
      align-items: center;
      gap: 15px;
    }

    .btn-toggle {
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid var(--border-color);
      padding: 8px 16px;
      border-radius: 8px;
      color: var(--text-main);
      font-family: var(--font-family);
      font-size: 0.85rem;
      font-weight: 600;
      cursor: pointer;
      display: flex;
      align-items: center;
      gap: 8px;
      transition: all 0.2s ease;
    }

    .btn-toggle:hover {
      background: rgba(255, 255, 255, 0.1);
      border-color: var(--glow-cyan);
      box-shadow: 0 0 10px rgba(0, 242, 254, 0.2);
    }

    .btn-toggle.active {
      background: linear-gradient(135deg, rgba(0, 242, 254, 0.2), rgba(155, 81, 224, 0.2));
      border-color: var(--glow-cyan);
      color: #fff;
    }

    /* Main layout */
    .dashboard-container {
      flex: 1;
      display: flex;
      position: relative;
      height: calc(100vh - 72px);
    }

    /* Sidebar controls & stats */
    .sidebar {
      width: 400px;
      background: var(--bg-panel);
      backdrop-filter: blur(16px);
      border-right: 1px solid var(--border-color);
      display: flex;
      flex-direction: column;
      padding: 20px;
      gap: 20px;
      overflow-y: auto;
      z-index: 999;
      box-shadow: 10px 0 30px rgba(0, 0, 0, 0.3);
    }

    .sidebar-section {
      background: var(--bg-card);
      border: 1px solid var(--border-color);
      border-radius: 12px;
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }

    .sidebar-section h2 {
      font-size: 1rem;
      font-weight: 600;
      border-bottom: 1px solid var(--border-color);
      padding-bottom: 8px;
      color: #fff;
      display: flex;
      align-items: center;
      gap: 8px;
    }

    /* Stats Grid */
    .stats-grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 10px;
    }

    .stat-card {
      background: rgba(255, 255, 255, 0.02);
      border: 1px solid rgba(255, 255, 255, 0.04);
      padding: 12px;
      border-radius: 8px;
      text-align: center;
    }

    .stat-card.full-width {
      grid-column: span 2;
    }

    .stat-val {
      font-size: 1.6rem;
      font-weight: 700;
      margin-bottom: 2px;
    }

    .stat-label {
      font-size: 0.75rem;
      color: var(--text-secondary);
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }

    /* Colors and states */
    .txt-within { color: var(--color-within); }
    .txt-nearest { color: var(--color-nearest); }
    .txt-nomatch { color: var(--color-nomatch); }
    .txt-cyan { color: var(--glow-cyan); }

    /* Filters form */
    .filter-group {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }

    .filter-group label {
      font-size: 0.8rem;
      color: var(--text-secondary);
      font-weight: 500;
    }

    .filter-input {
      background: rgba(0, 0, 0, 0.2);
      border: 1px solid var(--border-color);
      padding: 8px 12px;
      border-radius: 6px;
      color: var(--text-main);
      font-family: var(--font-family);
      font-size: 0.85rem;
      width: 100%;
      outline: none;
      transition: border-color 0.2s;
    }

    .filter-input:focus {
      border-color: var(--glow-cyan);
    }

    select.filter-input option {
      background: var(--bg-main);
      color: var(--text-main);
    }

    /* Map area */
    .map-container {
      flex: 1;
      height: 100%;
      position: relative;
    }

    #map {
      width: 100%;
      height: 100%;
      background-color: #111;
    }

    /* Leaflet customization */
    .leaflet-popup-content-wrapper {
      background: var(--bg-panel) !important;
      backdrop-filter: blur(12px) !important;
      border: 1px solid var(--border-color) !important;
      color: var(--text-main) !important;
      border-radius: 12px !important;
      box-shadow: 0 10px 30px rgba(0, 0, 0, 0.5) !important;
      font-family: var(--font-family) !important;
    }

    .leaflet-popup-tip {
      background: var(--bg-panel) !important;
      border-left: 1px solid var(--border-color) !important;
      border-bottom: 1px solid var(--border-color) !important;
    }

    .leaflet-container a.leaflet-popup-close-button {
      color: var(--text-secondary) !important;
      padding: 8px 10px 0 0 !important;
    }

    .popup-title {
      font-size: 1rem;
      font-weight: 700;
      color: #fff;
      margin-bottom: 6px;
      border-bottom: 1px solid var(--border-color);
      padding-bottom: 4px;
    }

    .popup-row {
      display: flex;
      justify-content: space-between;
      font-size: 0.8rem;
      margin-bottom: 4px;
      gap: 15px;
    }

    .popup-label {
      color: var(--text-secondary);
      font-weight: 500;
    }

    .popup-value {
      font-weight: 600;
      text-align: right;
    }

    .popup-tag {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 12px;
      font-size: 0.7rem;
      font-weight: 700;
      text-transform: uppercase;
      margin-top: 5px;
    }

    .tag-within { background: rgba(0, 230, 118, 0.15); color: var(--color-within); border: 1px solid rgba(0, 230, 118, 0.3); }
    .tag-nearest { background: rgba(41, 121, 255, 0.15); color: var(--color-nearest); border: 1px solid rgba(41, 121, 255, 0.3); }
    .tag-nomatch { background: rgba(255, 23, 68, 0.15); color: var(--color-nomatch); border: 1px solid rgba(255, 23, 68, 0.3); }

    /* Chart container */
    .chart-box {
      height: 180px;
      position: relative;
    }

    /* Scrollbar styling */
    ::-webkit-scrollbar {
      width: 6px;
    }
    ::-webkit-scrollbar-track {
      background: rgba(0,0,0,0.1);
    }
    ::-webkit-scrollbar-thumb {
      background: rgba(255,255,255,0.1);
      border-radius: 3px;
    }
    ::-webkit-scrollbar-thumb:hover {
      background: rgba(255,255,255,0.2);
    }
  </style>
</head>
<body>

  <header>
    <div class="header-title">
      <h1>DUS Voorzieningen Kaart</h1>
      <p>Interactieve validatie en analyse van Friese voorzieningen met BAG-panden</p>
    </div>
    
    <div class="header-controls">
      <!-- Selecteer Voorziening -->
      <div style="display: flex; align-items: center; gap: 8px; margin-right: 10px;">
        <label for="amenity-select" style="font-size: 0.85rem; font-weight: 600; color: var(--text-secondary);">Type:</label>
        <select id="amenity-select" class="filter-input" style="width: 160px; padding: 6px 10px; background: rgba(255,255,255,0.08); border-color: rgba(255,255,255,0.15);" onchange="setAmenity(this.value)">
          <option value="supermarkt">Supermarkten</option>
          <option value="huisarts">Huisartsen</option>
          <option value="apotheek">Apotheken</option>
        </select>
      </div>

      <button class="btn-toggle active" id="btn-all" onclick="setFilterMode('all')">
        <i class="fa-solid fa-store"></i> Alle Locaties
      </button>
      <button class="btn-toggle" id="btn-groot" onclick="setFilterMode('groot')">
        <i class="fa-solid fa-filter"></i> Selectie / Ketens
      </button>
    </div>
  </header>

  <div class="dashboard-container">
    
    <!-- Sidebar -->
    <div class="sidebar">
      
      <!-- Stats -->
      <div class="sidebar-section">
        <h2><i class="fa-solid fa-chart-simple text-cyan"></i> Statistieken</h2>
        <div class="stats-grid">
          <div class="stat-card full-width">
            <div class="stat-val txt-cyan" id="stat-total">0</div>
            <div class="stat-label">Locaties geselecteerd</div>
          </div>
          <div class="stat-card">
            <div class="stat-val txt-within" id="stat-within">0</div>
            <div class="stat-label">Binnen pand (within)</div>
          </div>
          <div class="stat-card">
            <div class="stat-val txt-nearest" id="stat-nearest">0</div>
            <div class="stat-label">Dichtstbij (nearest)</div>
          </div>
          <div class="stat-card full-width" style="margin-top: 5px;">
            <div class="stat-val txt-nomatch" id="stat-nomatch">0</div>
            <div class="stat-label">Geen BAG-match (gevalideerd: Nee)</div>
          </div>
        </div>
      </div>

      <!-- Filters -->
      <div class="sidebar-section">
        <h2><i class="fa-solid fa-sliders text-cyan"></i> Filters</h2>
        
        <!-- Zoeken -->
        <div class="filter-group">
          <label for="search-input">Zoek op naam, adres of plaats</label>
          <input type="text" id="search-input" class="filter-input" placeholder="Type om te zoeken..." oninput="applyFilters()">
        </div>

        <!-- Merk (Brand) -->
        <div class="filter-group" id="brand-filter-group">
          <label for="brand-filter" id="brand-filter-label">Merk / Keten</label>
          <select id="brand-filter" class="filter-input" onchange="applyFilters()">
            <option value="all">Alle merken</option>
          </select>
        </div>

        <!-- BAG status -->
        <div class="filter-group">
          <label for="bag-filter">BAG Validatie Status</label>
          <select id="bag-filter" class="filter-input" onchange="applyFilters()">
            <option value="all">Alle statussen</option>
            <option value="within">Binnen pand (within)</option>
            <option value="nearest">Dichtstbijzijnde binnen 50m (nearest)</option>
            <option value="geen_match">Geen match (geen_match)</option>
          </select>
        </div>
      </div>

      <!-- Merk verdeling grafiek -->
      <div class="sidebar-section">
        <h2 id="chart-section-title"><i class="fa-solid fa-pie-chart text-cyan"></i> Top Ketens</h2>
        <div class="chart-box">
          <canvas id="brandChart"></canvas>
        </div>
      </div>
      
    </div>

    <!-- Map Area -->
    <div class="map-container">
      <div id="map"></div>
    </div>

  </div>

  <script>
    // Data placeholders
    const dataSupermarktAll = /* DATA_SUPERMARKT_ALL */;
    const dataSupermarktGroot = /* DATA_SUPERMARKT_GROOT */;
    const dataHuisartsAll = /* DATA_HUISARTS_ALL */;
    const dataHuisartsGroot = /* DATA_HUISARTS_GROOT */;
    const dataApotheekAll = /* DATA_APOTHEEK_ALL */;
    const dataApotheekGroot = /* DATA_APOTHEEK_GROOT */;

    let currentAmenity = 'supermarkt'; // 'supermarkt', 'huisarts', 'apotheek'
    let currentMode = 'all'; // 'all' of 'groot'
    let map;
    let markersLayer;
    let brandChartObj = null;

    // Initialiseer de kaart
    function initMap() {
      map = L.map('map', {
        zoomControl: false
      }).setView([53.15, 5.85], 9);

      L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>',
        subdomains: 'abcd',
        maxZoom: 20
      }).addTo(map);

      L.control.zoom({ position: 'bottomright' }).addTo(map);

      markersLayer = L.layerGroup().addTo(map);
    }

    // Verkrijg de actieve dataset op basis van voorziening en modus
    function getActiveDataset() {
      if (currentAmenity === 'supermarkt') {
        return currentMode === 'all' ? dataSupermarktAll : dataSupermarktGroot;
      } else if (currentAmenity === 'huisarts') {
        return currentMode === 'all' ? dataHuisartsAll : dataHuisartsGroot;
      } else {
        return currentMode === 'all' ? dataApotheekAll : dataApotheekGroot;
      }
    }

    // Wissel voorzieningtype
    function setAmenity(amenity) {
      currentAmenity = amenity;
      
      // Label en titels updaten in de sidebar
      const brandFilterLabel = document.getElementById('brand-filter-label');
      const chartSectionTitle = document.getElementById('chart-section-title');
      
      if (amenity === 'supermarkt') {
        brandFilterLabel.textContent = 'Merk / Keten';
        chartSectionTitle.innerHTML = '<i class="fa-solid fa-pie-chart text-cyan"></i> Top Ketens';
      } else if (amenity === 'huisarts') {
        brandFilterLabel.textContent = 'Naam / Type';
        chartSectionTitle.innerHTML = '<i class="fa-solid fa-pie-chart text-cyan"></i> Huisartsen Verdeling';
      } else {
        brandFilterLabel.textContent = 'Merk / Apotheek';
        chartSectionTitle.innerHTML = '<i class="fa-solid fa-pie-chart text-cyan"></i> Top Apotheken';
      }

      populateBrandFilter();
      applyFilters();
      
      // Zoom uit en centreer op Friesland bij wissel
      map.setView([53.15, 5.85], 9);
    }

    // Update filter dropdowns op basis van de dataset
    function populateBrandFilter() {
      const select = document.getElementById('brand-filter');
      
      // Bewaar huidige selectie
      const huidigeSelectie = select.value;
      
      select.innerHTML = '<option value="all">Alles</option>';
      
      const dataset = getActiveDataset();
      const merken = new Set();
      
      dataset.forEach(item => {
        const merk = item.brand || item.name;
        if (merk && merk.trim()) {
          merken.add(merk.trim());
        }
      });

      const gesorteerdeMerken = Array.from(merken).sort();
      gesorteerdeMerken.forEach(merk => {
        const option = document.createElement('option');
        option.value = merk;
        option.textContent = merk;
        select.appendChild(option);
      });

      if (merken.has(huidigeSelectie)) {
        select.value = huidigeSelectie;
      } else {
        select.value = 'all';
      }
    }

    // Toggle tussen alle en grote/geselecteerde voorzieningen
    function setFilterMode(mode) {
      currentMode = mode;
      
      document.getElementById('btn-all').classList.toggle('active', mode === 'all');
      document.getElementById('btn-groot').classList.toggle('active', mode === 'groot');
      
      populateBrandFilter();
      applyFilters();
    }

    // Bepaal de marker kleur op basis van bag_match_type
    function getMarkerColor(matchType) {
      if (matchType === 'within') return 'var(--color-within)';
      if (matchType === 'nearest') return 'var(--color-nearest)';
      return 'var(--color-nomatch)';
    }

    // Pas alle filters toe en update de kaart + stats + grafiek
    function applyFilters() {
      const activeData = getActiveDataset();
      const searchQuery = document.getElementById('search-input').value.toLowerCase().trim();
      const brandQuery = document.getElementById('brand-filter').value;
      const bagQuery = document.getElementById('bag-filter').value;

      const gefilterd = activeData.filter(item => {
        // 1. Text Search
        const name = (item.name || '').toLowerCase();
        const city = (item.city || '').toLowerCase();
        const street = (item.street || '').toLowerCase();
        const brand = (item.brand || '').toLowerCase();
        const matchesSearch = !searchQuery || 
                              name.includes(searchQuery) || 
                              city.includes(searchQuery) || 
                              street.includes(searchQuery) ||
                              brand.includes(searchQuery);

        // 2. Brand Filter
        const matchesBrand = brandQuery === 'all' || 
                             item.brand === brandQuery || 
                             item.name === brandQuery;

        // 3. BAG Validation Filter
        const matchesBag = bagQuery === 'all' || 
                           item.bag_match_type === bagQuery;

        return matchesSearch && matchesBrand && matchesBag;
      });

      updateMapMarkers(gefilterd);
      updateStatistics(gefilterd);
      updateBrandChart(gefilterd);
    }

    // Zet markers op de kaart
    function updateMapMarkers(data) {
      markersLayer.clearLayers();
      
      data.forEach(item => {
        if (!item.lat || !item.lon) return;

        const color = getMarkerColor(item.bag_match_type);
        
        const marker = L.circleMarker([item.lat, item.lon], {
          radius: 8,
          fillColor: color,
          color: '#ffffff',
          weight: 1.5,
          opacity: 0.8,
          fillOpacity: 0.7
        });

        let matchClass = 'tag-nomatch';
        let matchTekst = 'Geen match';
        if (item.bag_match_type === 'within') {
          matchClass = 'tag-within';
          matchTekst = 'Binnen pand';
        } else if (item.bag_match_type === 'nearest') {
          matchClass = 'tag-nearest';
          matchTekst = `Nearest (${item.bag_afstand_meter}m)`;
        }

        let typeLabel = 'Type:';
        let typeVal = item.shop || item.amenity || 'doctor';

        const popupContent = `
          <div class="popup-title">${item.name || 'Voorziening'}</div>
          <div class="popup-row">
            <span class="popup-label">Merk/Naam:</span>
            <span class="popup-value">${item.brand || item.name || '-'}</span>
          </div>
          <div class="popup-row">
            <span class="popup-label">Locatie:</span>
            <span class="popup-value">${item.street || ''} ${item.housenumber || ''}, ${item.city || ''}</span>
          </div>
          <div class="popup-row">
            <span class="popup-label">${typeLabel}</span>
            <span class="popup-value">${typeVal}</span>
          </div>
          <div class="popup-row" style="margin-top: 8px; border-top: 1px solid rgba(255,255,255,0.05); padding-top: 4px;">
            <span class="popup-label">BAG ID:</span>
            <span class="popup-value" style="font-family: monospace; font-size: 0.75rem;">${item.pand_id || 'Geen match'}</span>
          </div>
          <div class="popup-row">
            <span class="popup-label">Bouwjaar:</span>
            <span class="popup-value">${item.bouwjaar || '-'}</span>
          </div>
          <div class="popup-row">
            <span class="popup-label">Pand status:</span>
            <span class="popup-value">${item.pand_status || '-'}</span>
          </div>
          <div style="text-align: center;">
            <span class="popup-tag ${matchClass}">${matchTekst}</span>
          </div>
        `;

        marker.bindPopup(popupContent);
        markersLayer.addLayer(marker);
      });
      
      if (data.length > 0 && data.length < 15) {
        const group = new L.featureGroup(markersLayer.getLayers());
        map.fitBounds(group.getBounds().pad(0.1));
      }
    }

    // Update stats panel
    function updateStatistics(data) {
      const total = data.length;
      const within = data.filter(item => item.bag_match_type === 'within').length;
      const nearest = data.filter(item => item.bag_match_type === 'nearest').length;
      const nomatch = data.filter(item => !item.bag_match_type || item.bag_match_type === 'geen_match' || item.bag_match_type === 'null').length;

      document.getElementById('stat-total').textContent = total;
      document.getElementById('stat-within').textContent = within;
      document.getElementById('stat-nearest').textContent = nearest;
      document.getElementById('stat-nomatch').textContent = nomatch;
    }

    // Update verdeling chart
    function updateBrandChart(data) {
      const counts = {};
      data.forEach(item => {
        const b = item.brand || item.name || 'Overig / Onbekend';
        counts[b] = (counts[b] || 0) + 1;
      });

      const gesorteerd = Object.entries(counts)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 7); // Top 7

      const labels = gesorteerd.map(x => x[0]);
      const waarden = gesorteerd.map(x => x[1]);

      const ctx = document.getElementById('brandChart').getContext('2d');
      
      if (brandChartObj) {
        brandChartObj.destroy();
      }

      brandChartObj = new Chart(ctx, {
        type: 'bar',
        data: {
          labels: labels,
          datasets: [{
            label: 'Aantal vestigingen',
            data: waarden,
            backgroundColor: 'rgba(0, 242, 254, 0.4)',
            borderColor: 'rgba(0, 242, 254, 0.9)',
            borderWidth: 1.5,
            borderRadius: 4
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              backgroundColor: 'rgba(17, 24, 39, 0.9)',
              titleFont: { family: 'Outfit', size: 12 },
              bodyFont: { family: 'Outfit', size: 12 },
              borderColor: 'rgba(255,255,255,0.08)',
              borderWidth: 1
            }
          },
          scales: {
            x: {
              grid: { display: false },
              ticks: {
                color: '#9ca3af',
                font: { family: 'Outfit', size: 9 },
                callback: function(val, index) {
                  // Kort lange namen in
                  const label = labels[index] || '';
                  return label.length > 12 ? label.substring(0, 10) + '..' : label;
                }
              }
            },
            y: {
              grid: { color: 'rgba(255, 255, 255, 0.05)' },
              ticks: {
                color: '#9ca3af',
                font: { family: 'Outfit', size: 10 },
                precision: 0
              }
            }
          }
        }
      });
    }

    // Startup
    window.onload = function() {
      initMap();
      setAmenity('supermarkt');
    };
  </script>
</body>
</html>
"""


def load_csv_data(filepath):
    if not filepath.exists():
        print(f"Waarschuwing: Bestand {filepath} bestaat niet.")
        return []

    print(f"Laden van: {filepath}")
    df = pd.read_csv(filepath)

    # Bepaal ID kolom op basis van beschikbare kolommen
    id_kolom = "supermarkt_id"
    lon_kolom = "supermarkt_lon"
    lat_kolom = "supermarkt_lat"
    
    if "huisarts_id" in df.columns:
        id_kolom = "huisarts_id"
        lon_kolom = "huisarts_lon"
        lat_kolom = "huisarts_lat"
    elif "apotheek_id" in df.columns:
        id_kolom = "apotheek_id"
        lon_kolom = "apotheek_lon"
        lat_kolom = "apotheek_lat"

    relevante_kolommen = {
        "name": "name",
        "brand": "brand",
        "shop": "shop",
        "amenity": "amenity",
        lon_kolom: "lon",
        lat_kolom: "lat",
        "bag_match_type": "bag_match_type",
        "bag_afstand_meter": "bag_afstand_meter",
        "pand_id": "pand_id",
        "bouwjaar": "bouwjaar",
        "pand_status": "pand_status",
        "addr:street": "street",
        "addr:housenumber": "housenumber",
        "addr:city": "city",
    }

    # Bestaande kolommen selecteren
    beschikbare_kolommen = {
        col: rename for col, rename in relevante_kolommen.items() if col in df.columns
    }
    df_filtered = df[list(beschikbare_kolommen.keys())].rename(
        columns=beschikbare_kolommen
    )

    # Ontbrekende kolommen opvullen met default
    for col in relevante_kolommen.values():
        if col not in df_filtered.columns:
            df_filtered[col] = None

    # Vang NaN op
    df_filtered = df_filtered.fillna("")

    # Omzetten naar lijst van dicts
    records = df_filtered.to_dict(orient="records")

    # Opschonen van strings en types
    for r in records:
        if r["lon"]:
            r["lon"] = float(r["lon"])
        if r["lat"]:
            r["lat"] = float(r["lat"])
        if r["bag_afstand_meter"] != "":
            r["bag_afstand_meter"] = float(r["bag_afstand_meter"])
        if r["bouwjaar"] != "":
            try:
                r["bouwjaar"] = int(float(r["bouwjaar"]))
            except ValueError:
                pass

    return records


def main():
    # Data laden
    data_supermarkt_all = load_csv_data(PROCESSED_DIR / "supermarkten.csv")
    data_supermarkt_groot = load_csv_data(PROCESSED_DIR / "supermarkten_groot.csv")
    
    data_huisarts_all = load_csv_data(PROCESSED_DIR / "huisarts.csv")
    data_huisarts_groot = load_csv_data(PROCESSED_DIR / "huisarts_groot.csv")
    
    data_apotheek_all = load_csv_data(PROCESSED_DIR / "apotheek.csv")
    data_apotheek_groot = load_csv_data(PROCESSED_DIR / "apotheek_groot.csv")

    # In de HTML template injecteren
    html_content = HTML_TEMPLATE
    html_content = html_content.replace("/* DATA_SUPERMARKT_ALL */", json.dumps(data_supermarkt_all, ensure_ascii=False))
    html_content = html_content.replace("/* DATA_SUPERMARKT_GROOT */", json.dumps(data_supermarkt_groot, ensure_ascii=False))
    
    html_content = html_content.replace("/* DATA_HUISARTS_ALL */", json.dumps(data_huisarts_all, ensure_ascii=False))
    html_content = html_content.replace("/* DATA_HUISARTS_GROOT */", json.dumps(data_huisarts_groot, ensure_ascii=False))
    
    html_content = html_content.replace("/* DATA_APOTHEEK_ALL */", json.dumps(data_apotheek_all, ensure_ascii=False))
    html_content = html_content.replace("/* DATA_APOTHEEK_GROOT */", json.dumps(data_apotheek_groot, ensure_ascii=False))

    # HTML wegschrijven
    with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"\nSucces! De visualisatiekaart met alle voorzieningen is gegenereerd.")
    print(f"Open het bestand om de resultaten te bekijken:")
    print(f"  {OUTPUT_HTML}")


if __name__ == "__main__":
    main()
