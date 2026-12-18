import { useEffect, useState } from 'react'
import 'leaflet/dist/leaflet.css'
import { AttributionControl, CircleMarker, MapContainer, Polyline, Popup, TileLayer, useMap } from 'react-leaflet'
import { Layers3, LocateFixed, Minus, Plus } from 'lucide-react'
import type { LatLngTuple } from 'leaflet'
import type { ConditionAlert, Coordinate, PlannedRoute } from '../api'

const center: LatLngTuple = [39.70, -105.72]
const colors = { high: '#fb8294', moderate: '#f8bc6f', low: '#68b9ff' }
const point = ({ lat, lng }: Coordinate): LatLngTuple => [lat, lng]

function ViewControls({ route, focus, showAlerts, onToggle }: {
  route: PlannedRoute; focus?: ConditionAlert; showAlerts: boolean; onToggle: () => void
}) {
  const map = useMap()
  const fit = () => map.fitBounds(route.waypoints.map(point), { padding: [40, 40], maxZoom: 12 })
  useEffect(() => {
    map.fitBounds(route.waypoints.map(point), { padding: [40, 40], maxZoom: 12 })
    const observer = new ResizeObserver(() => map.invalidateSize())
    observer.observe(map.getContainer())
    return () => observer.disconnect()
  }, [map, route])
  useEffect(() => {
    if (focus) map.setView(point(focus.position), Math.max(map.getZoom(), 10))
  }, [focus, map])
  return <div className="map-tools">
    <button aria-label="Toggle alert markers" aria-pressed={showAlerts} title="Toggle alert markers" onClick={onToggle}><Layers3 size={16} /></button>
    <div className="zoom-tools">
      <button aria-label="Zoom in" title="Zoom in" onClick={() => map.zoomIn()}><Plus size={17} /></button>
      <button aria-label="Zoom out" title="Zoom out" onClick={() => map.zoomOut()}><Minus size={17} /></button>
    </div>
    <button aria-label="Fit route on map" title="Fit route on map" onClick={fit}><LocateFixed size={16} /></button>
  </div>
}

export default function RouteMap({ route, focus }: { route: PlannedRoute; focus?: ConditionAlert }) {
  const [hiddenFor, setHiddenFor] = useState<{ focus?: ConditionAlert }>()
  const showAlerts = !hiddenFor || hiddenFor.focus !== focus
  const [tileError, setTileError] = useState(false)
  const waypoints = route.waypoints.map(point)
  const endpoints = [
    { name: route.origin, position: waypoints[0] },
    { name: route.destination, position: waypoints[waypoints.length - 1] },
  ]
  return <div className="map-wrap" aria-label="Interactive map of the sample corridor">
    <MapContainer attributionControl={false} className="leaflet-map" center={center} zoom={8} zoomControl={false} scrollWheelZoom={false}>
      <AttributionControl prefix={false} />
      <TileLayer
        attribution={import.meta.env.VITE_MAP_ATTRIBUTION || '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}
        url={import.meta.env.VITE_MAP_TILE_URL || "https://tile.openstreetmap.org/{z}/{x}/{y}.png"}
        eventHandlers={{ tileerror: () => setTileError(true), tileload: () => setTileError(false) }}
      />
      <Polyline positions={waypoints} pathOptions={{ color: '#052724', weight: 9 }} />
      <Polyline positions={waypoints} pathOptions={{ color: '#65e5cf', weight: 3.5 }} />
      {endpoints.map(({ name, position }) =>
        <CircleMarker key={name} center={position} radius={6} pathOptions={{ fillColor: '#0c1925', fillOpacity: 1, color: '#a4f6e8', weight: 2 }}>
          <Popup>{name}</Popup>
        </CircleMarker>
      )}
      {showAlerts && route.alerts.map(alert =>
        <CircleMarker key={alert.id} center={point(alert.position)} radius={focus?.id === alert.id ? 10 : 7}
          pathOptions={{ color: colors[alert.severity], fillColor: colors[alert.severity], fillOpacity: 0.75, weight: 2 }}>
          <Popup><strong>{alert.title}</strong><br />{alert.detail}</Popup>
        </CircleMarker>
      )}
      <ViewControls route={route} focus={focus} showAlerts={showAlerts} onToggle={() => setHiddenFor(showAlerts ? { focus } : undefined)} />
    </MapContainer>
    <div className="map-legend"><span /><span>{tileError ? 'Base map unavailable · sample route' : 'Sample I-70 route'}</span></div>
  </div>
}
