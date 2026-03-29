import csv
import json
import sys
from pathlib import Path

import folium
from branca.element import MacroElement, Template

ETOSHA_OSM_RELATION_ID = 2982497
ETOSHA_GEOJSON_CACHE = Path(__file__).parent / "etosha_boundary.geojson"


def load_etosha_boundary():
    """Load Etosha National Park boundary, fetching from OSM if not cached."""
    if ETOSHA_GEOJSON_CACHE.exists():
        with ETOSHA_GEOJSON_CACHE.open(encoding="utf-8") as f:
            return json.load(f)

    try:
        import urllib.request
        url = f"https://polygons.openstreetmap.fr/get_geojson.py?id={ETOSHA_OSM_RELATION_ID}"
        with urllib.request.urlopen(url, timeout=30) as response:
            geometry = json.loads(response.read().decode("utf-8"))

        geojson = {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "properties": {"name": "Etosha National Park"},
                "geometry": geometry,
            }],
        }

        with ETOSHA_GEOJSON_CACHE.open("w", encoding="utf-8") as f:
            json.dump(geojson, f)

        print("Etosha 경계 다운로드 완료: etosha_boundary.geojson")
        return geojson

    except Exception as exc:
        print(f"경고: Etosha 경계를 가져올 수 없습니다 ({exc})", file=sys.stderr)
        return None

LATITUDE_COLUMNS = ("lat", "latitude", "y", "location-lat", "locationlat")
LONGITUDE_COLUMNS = ("lon", "lng", "longitude", "x", "location-long", "location-lon", "locationlong")
INTENSITY_COLUMNS = ("intensity", "weight", "count", "value")


class PointCaptureControl(MacroElement):
    def __init__(self, initial_points):
        super().__init__()
        self._name = "PointCaptureControl"
        self.initial_points_json = json.dumps(
            [[point[0], point[1]] for point in initial_points]
        )
        self._template = Template(
            """
            {% macro html(this, kwargs) %}
            <div id="{{ this.get_name() }}_panel" style="
                position: fixed;
                top: 12px;
                left: 12px;
                z-index: 9999;
                background: rgba(255, 255, 255, 0.96);
                padding: 10px 12px;
                border: 1px solid #666;
                border-radius: 6px;
                box-shadow: 0 1px 4px rgba(0, 0, 0, 0.25);
                font-size: 13px;
                min-width: 190px;
            ">
                <div style="font-weight: 600; margin-bottom: 8px;">Point Tools</div>
                <div style="margin-bottom: 8px;">Click anywhere on the map to add a point.</div>
                <div id="{{ this.get_name() }}_count" style="margin-bottom: 8px;">0 points selected</div>
                <div style="display: flex; gap: 6px; flex-wrap: wrap;">
                    <button type="button" onclick="window.{{ this.get_name() }}_undoLastPoint()">Undo Last</button>
                    <button type="button" onclick="window.{{ this.get_name() }}_clearPoints()">Clear All</button>
                    <button type="button" onclick="window.{{ this.get_name() }}_exportCsv()">Export CSV</button>
                </div>
            </div>
            {% endmacro %}
            {% macro script(this, kwargs) %}
            (function() {
                const map = {{ this._parent.get_name() }};
                const panel = document.getElementById("{{ this.get_name() }}_panel");
                const countLabel = document.getElementById("{{ this.get_name() }}_count");
                const pointLayer = L.layerGroup().addTo(map);
                const initialPoints = {{ this.initial_points_json | safe }};
                const points = [];
                let nextId = 1;

                function updateCount() {
                    const suffix = points.length === 1 ? "" : "s";
                    countLabel.textContent = `${points.length} point${suffix} selected`;
                }

                function popupHtml(point) {
                    return `
                        <div style="min-width: 140px;">
                            <div><strong>Lat</strong>: ${point.lat.toFixed(6)}</div>
                            <div><strong>Lon</strong>: ${point.lon.toFixed(6)}</div>
                            <button
                                type="button"
                                style="margin-top: 6px;"
                                onclick="window.{{ this.get_name() }}_removePoint(${point.id})"
                            >
                                Remove
                            </button>
                        </div>
                    `;
                }

                function addPoint(lat, lon) {
                    const point = {
                        id: nextId++,
                        lat,
                        lon,
                    };
                    point.marker = L.marker([lat, lon]).addTo(pointLayer);
                    point.marker.bindPopup(popupHtml(point));
                    points.push(point);
                    updateCount();
                }

                function removePointByIndex(index) {
                    if (index < 0 || index >= points.length) {
                        return;
                    }
                    pointLayer.removeLayer(points[index].marker);
                    points.splice(index, 1);
                    updateCount();
                }

                window.{{ this.get_name() }}_removePoint = function(pointId) {
                    const index = points.findIndex((point) => point.id === pointId);
                    removePointByIndex(index);
                };

                window.{{ this.get_name() }}_undoLastPoint = function() {
                    removePointByIndex(points.length - 1);
                };

                window.{{ this.get_name() }}_clearPoints = function() {
                    while (points.length > 0) {
                        removePointByIndex(points.length - 1);
                    }
                };

                window.{{ this.get_name() }}_exportCsv = function() {
                    if (points.length === 0) {
                        alert("No points to export.");
                        return;
                    }

                    const rows = ["lat,lon"];
                    points.forEach((point) => {
                        rows.push(`${point.lat},${point.lon}`);
                    });

                    const blob = new Blob([rows.join("\\n")], {
                        type: "text/csv;charset=utf-8;",
                    });
                    const link = document.createElement("a");
                    link.href = URL.createObjectURL(blob);
                    link.download = "selected_points.csv";
                    document.body.appendChild(link);
                    link.click();
                    document.body.removeChild(link);
                    URL.revokeObjectURL(link.href);
                };

                if (panel) {
                    L.DomEvent.disableClickPropagation(panel);
                    L.DomEvent.disableScrollPropagation(panel);
                }

                map.on("click", function(event) {
                    addPoint(
                        Number(event.latlng.lat.toFixed(6)),
                        Number(event.latlng.lng.toFixed(6))
                    );
                });

                initialPoints.forEach(function(point) {
                    addPoint(point[0], point[1]);
                });
            })();
            {% endmacro %}
            """
        )


def normalize_column_name(name):
    return "".join(character.lower() for character in name if character.isalnum())


def find_column(fieldnames, candidates):
    normalized_to_original = {
        normalize_column_name(fieldname): fieldname for fieldname in fieldnames
    }
    for candidate in candidates:
        match = normalized_to_original.get(normalize_column_name(candidate))
        if match:
            return match
    return None


def discover_csv_file():
    csv_files = sorted(Path.cwd().glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(
            "CSV 파일이 없습니다. 같은 폴더에 CSV를 두거나 "
            "`python3 Heatmap.py your_data.csv` 형태로 실행하세요."
        )
    return csv_files[0]


def load_heatmap_data(csv_path):
    with csv_path.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames:
            raise ValueError("CSV 헤더를 찾지 못했습니다.")

        latitude_column = find_column(reader.fieldnames, LATITUDE_COLUMNS)
        longitude_column = find_column(reader.fieldnames, LONGITUDE_COLUMNS)
        intensity_column = find_column(reader.fieldnames, INTENSITY_COLUMNS)

        if not latitude_column or not longitude_column:
            raise ValueError(
                "위도/경도 컬럼을 찾지 못했습니다. "
                "예: lat/lon 또는 latitude/longitude"
            )

        points = []
        for row in reader:
            try:
                latitude = float(row[latitude_column])
                longitude = float(row[longitude_column])
            except (TypeError, ValueError):
                continue

            point = [latitude, longitude]
            if intensity_column:
                intensity_value = row.get(intensity_column)
                if intensity_value not in (None, ""):
                    try:
                        point.append(float(intensity_value))
                    except ValueError:
                        pass

            points.append(point)

    if not points:
        raise ValueError("유효한 좌표 데이터가 없습니다.")

    return points


def build_heatmap(points):
    latitudes = [point[0] for point in points]
    longitudes = [point[1] for point in points]
    center = [sum(latitudes) / len(latitudes), sum(longitudes) / len(longitudes)]

    heatmap = folium.Map(
        location=center,
        zoom_start=10,
    )

    PointCaptureControl(points).add_to(heatmap)

    boundary = load_etosha_boundary()
    if boundary:
        folium.GeoJson(
            boundary,
            name="Etosha National Park",
            style_function=lambda _: {
                "color": "#2d6a2d",
                "weight": 2.5,
                "fillOpacity": 0.5,
                "fillColor": "#90ee90",
            },
            tooltip=folium.GeoJsonTooltip(fields=["name"]),
        ).add_to(heatmap)

    return heatmap


def main():
    csv_path = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else discover_csv_file()
    if not csv_path.exists():
        raise FileNotFoundError(f"파일을 찾을 수 없습니다: {csv_path}")

    points = load_heatmap_data(csv_path)
    heatmap = build_heatmap(points)

    output_path = csv_path.with_name(f"{csv_path.stem}_heatmap.html")
    heatmap.save(output_path)
    print(f"히트맵 저장 완료: {output_path}")


if __name__ == "__main__":
    main()
