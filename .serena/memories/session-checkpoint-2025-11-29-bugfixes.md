# Session Checkpoint - 2025-11-29 (Bugfixes & UI Improvements)

## Session Summary
Fixed Docker ARM64 compatibility, map marker visibility, home page autocomplete, map zoom issues, and corrected GWR status code labels across the application.

## Completed Fixes

### 1. Docker ARM64 Compatibility ✅

**Problem:** `postgis/postgis:18-3.6` doesn't support ARM64/Apple Silicon architecture.

**Solution:** Changed to `kartoza/postgis:17-3.5` which has native ARM64 support.

**File Modified:** `docker-compose.yml`
```yaml
db:
  image: kartoza/postgis:17-3.5
```

**Verification:** All 221 tests pass with `uv run pytest`.

---

### 2. Map Marker Visibility ("View on full map") ✅

**Problem:** Clicking "View on full map" from building detail page navigated to map but showed no marker at the building location.

**Solution:** Added URL parameter handling and highlighted marker with pulsing animation.

**Files Modified:**
- `templates/map.html` - Added `handleUrlParams()` function and CSS for highlighted marker
- `templates/building_detail.html` - Added EGID to map link URL

**Implementation:**
```javascript
// Handle URL parameters (e.g., from "View on full map" link)
function handleUrlParams() {
    const params = new URLSearchParams(window.location.search);
    const lat = parseFloat(params.get('lat'));
    const lng = parseFloat(params.get('lng'));
    const zoom = parseInt(params.get('zoom')) || 17;
    const egid = params.get('egid');

    if (!isNaN(lat) && !isNaN(lng)) {
        map.setView([lat, lng], zoom);
        const highlightIcon = L.divIcon({
            className: 'highlighted-marker',
            html: `<div class="marker-pin"></div><div class="marker-pulse"></div>`,
            iconSize: [30, 30],
            iconAnchor: [15, 30],
            popupAnchor: [0, -30]
        });
        const highlightedMarker = L.marker([lat, lng], { icon: highlightIcon }).addTo(map);
        if (egid) {
            showBuildingPopup(egid, highlightedMarker);
        }
    }
}
```

**CSS for highlighted marker:**
```css
.highlighted-marker .marker-pin {
    width: 24px;
    height: 24px;
    background-color: #EF4444;
    border: 3px solid #fff;
    border-radius: 50% 50% 50% 0;
    transform: rotate(-45deg);
    box-shadow: 0 2px 8px rgba(0,0,0,0.4);
}
.highlighted-marker .marker-pulse {
    animation: pulse 2s ease-out infinite;
}
```

---

### 3. Home Page Autocomplete ✅

**Problem:** Home page search didn't have autocomplete like the search page, causing inconsistent UX.

**Solution:** Added HTMX autocomplete to home page search input.

**File Modified:** `templates/home.html`
```html
<input type="text"
       id="home-search-input"
       name="q"
       hx-get="{% url 'htmx_autocomplete' %}"
       hx-trigger="input changed delay:300ms"
       hx-target="#home-autocomplete-results"
       hx-indicator="#home-search-spinner">
<div id="home-autocomplete-results" class="autocomplete-dropdown hidden"></div>
```

Also added JavaScript for handling autocomplete selection and visibility.

---

### 4. Map Tiles Disappearing at High Zoom ✅

**Problem:** Map background disappeared when zooming to level 19.

**Cause:** OpenStreetMap tiles only go to zoom 18.

**Solution:** Added `maxNativeZoom: 18` to allow over-zooming while using the highest available tile resolution.

**File Modified:** `templates/map.html`
```javascript
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    maxZoom: 19,
    maxNativeZoom: 18  // OSM tiles only go to zoom 18, but allow over-zooming to 19
}).addTo(map);
```

---

### 5. GWR Status Code Labels ✅

**Problem:** Status code labels were incorrect across the application. Code showed 1004="Not usable" but GWR specification says 1004="Existing".

**GWR Official Specification:**
| Code | Status |
|------|--------|
| 1001 | Projected |
| 1002 | Approved |
| 1003 | Under construction |
| 1004 | Existing |
| 1005 | Not usable |
| 1007 | Demolished |
| 1008 | Not realized |

**Files Modified:**
1. `apps/buildings/templatetags/gwr_filters.py` - Corrected BUILDING_STATUS dictionary
2. `templates/building_detail.html` - Fixed status badge labels and colors
3. `templates/search.html` - Fixed status filter dropdown options
4. `templates/partials/search_results.html` - Fixed status badge labels
5. `templates/partials/building_popup.html` - Fixed status labels

**Badge Color Scheme:**
- Green (1004): Existing
- Yellow (1003): Under construction
- Blue (1001, 1002): Projected, Approved
- Orange (1005): Not usable
- Red (1007): Demolished
- Gray (other): Unknown

---

## Files Modified This Session

1. `docker-compose.yml` - PostGIS image for ARM64 compatibility
2. `templates/map.html` - URL params handling, tile layer fix, marker CSS
3. `templates/home.html` - HTMX autocomplete
4. `templates/building_detail.html` - EGID in URL, status codes
5. `templates/search.html` - Status code filter options
6. `templates/partials/search_results.html` - Status codes
7. `templates/partials/building_popup.html` - Status codes
8. `apps/buildings/templatetags/gwr_filters.py` - Status code mappings

## Testing

All 221 tests pass:
```bash
uv run pytest
# Result: 221 passed, 1 skipped
```

## Technical Decisions

1. **kartoza/postgis:17-3.5** chosen for ARM64 support (Docker official images lack ARM support for v18+)
2. **maxNativeZoom** approach allows user to zoom in further while still showing readable map tiles
3. **Pulsing marker animation** provides clear visual feedback for navigated buildings
4. **HTMX reuse** for home page autocomplete maintains consistency with existing search page

## Related Memories

- `session-checkpoint-2025-11-29-implementation` - Previous session with P1/P2/P3 implementations
- `project-structure` - Overall project architecture
- `gwr-data-schema` - GWR data field definitions
