import { Fragment, useEffect, useState } from 'react'
import type { FitBoundsOptions, LatLngTuple } from 'leaflet'
import { AttributionControl, CircleMarker, MapContainer, Polyline, ScaleControl, TileLayer, Tooltip, useMap } from 'react-leaflet'
import { LocateFixed } from 'lucide-react'
import 'leaflet/dist/leaflet.css'
import type { Coordinate } from '../api'
import { number, riskColors, riskLabels, type AnalyzedRoute, type Departure } from '../routeRiskApi'

const point = ({ lat, lng }: Coordinate): LatLngTuple => [lat, lng]

const fitOptions: FitBoundsOptions = { padding: [28, 28], maxZoom: 14, animate: false }

function FitRoute({ route }: { route: AnalyzedRoute }) {
  const map = useMap()
  useEffect(() => {
    map.fitBounds(route.geometry.map(point), fitOptions)
    const observer = new ResizeObserver(() => map.invalidateSize())
    observer.observe(map.getContainer())
    return () => observer.disconnect()
  }, [map, route])
  return <button type="button" className="icon-button route-fit" aria-label="Fit selected route on map" title="Fit selected route"
    onClick={() => map.fitBounds(route.geometry.map(point), fitOptions)}>
    <LocateFixed size={17} />
  </button>
}

export default function RouteRiskMap({ routes, route, departure, selected, onSelect }: {
  routes: AnalyzedRoute[]; route: AnalyzedRoute; departure: Departure; selected: number | null
  onSelect: (segment: number) => void
}) {
  const [tileError, setTileError] = useState(false)
  const assessments = new Map(departure.segments.map(row => [row.segment_id, row]))
  return <div className="route-map-wrap map-wrap" role="region" aria-label="Interactive route segments and weather markers">
    <MapContainer className="leaflet-map" center={point(route.geometry[0])} zoom={8} zoomControl={true} zoomAnimation={false} fadeAnimation={false} scrollWheelZoom={false} attributionControl={false}>
      <TileLayer url={import.meta.env.VITE_MAP_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'}
        attribution={import.meta.env.VITE_MAP_ATTRIBUTION || '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}
        eventHandlers={{ tileerror: () => setTileError(true), tileload: () => setTileError(false) }} />
      <AttributionControl prefix={false} />
      <ScaleControl imperial={false} />
      {routes.filter(item => item.id !== route.id).map(item =>
        <Polyline key={item.id} positions={item.geometry.map(point)} interactive={false}
          pathOptions={{ color: '#a1b1c4', opacity: 0.55, weight: 3, dashArray: '5 7' }} />
      )}
      <Polyline positions={route.geometry.map(point)} interactive={false} pathOptions={{ color: '#081521', opacity: .85, weight: 8 }} />
      {route.segments.map(segment => {
        const assessment = assessments.get(segment.id)
        const category = assessment?.risk.category ?? 'unrated'
        const color = riskColors[category]
        const visibility = assessment?.forecast?.visibility_m
        return <Fragment key={segment.id}>
          <Polyline positions={segment.geometry.map(point)}
            pathOptions={{ color, opacity: 0.95, weight: selected === segment.id ? 7 : 4, dashArray: category === 'unrated' ? '6 5' : undefined }}
            eventHandlers={{ click: () => onSelect(segment.id) }} />
          <CircleMarker center={point(segment.representative)} radius={selected === segment.id ? 8 : 5}
            pathOptions={{ color, fillColor: '#0a1421', fillOpacity: 1, weight: 2.5 }}
            eventHandlers={{ click: () => onSelect(segment.id) }}>
            <Tooltip>Segment {segment.id} · {riskLabels[category]}{visibility != null && ' · ' + number(visibility / 1000) + ' km visibility'}</Tooltip>
          </CircleMarker>
        </Fragment>
      })}
      {[route.geometry[0], route.geometry[route.geometry.length - 1]].map((coordinate, index) =>
        <CircleMarker key={index} center={point(coordinate)} radius={5}
          pathOptions={{ color: '#eff9ff', fillColor: '#263750', fillOpacity: 1, weight: 2 }}>
          <Tooltip>{index === 0 ? 'Route start' : 'Route end'}</Tooltip>
        </CircleMarker>
      )}
      <FitRoute route={route} />
    </MapContainer>
    {tileError && <div className="map-legend"><span />Base map unavailable · route lines still shown</div>}
  </div>
}
