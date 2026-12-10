import React from 'react'
import { ChartPoint } from '../types'

interface LiveChartProps {
  data: ChartPoint[]
  title: string
  subtitle: string
}

export const LiveChart: React.FC<LiveChartProps> = ({ data, title, subtitle }) => {
  const width = 640
  const height = 200
  const padX = 16
  const padY = 18

  const points = data.length >= 2 ? data : [
    { time: '00:00', sent: 0, failed: 0, speed: 0 },
    { time: '00:01', sent: 0, failed: 0, speed: 0 },
  ]

  const maxVal = Math.max(
    10,
    ...points.map((p) => Math.max(p.sent, p.failed))
  )

  const toCoords = (key: 'sent' | 'failed') =>
    points.map((p, idx) => {
      const x = padX + (idx / Math.max(1, points.length - 1)) * (width - padX * 2)
      const y = height - padY - (p[key] / maxVal) * (height - padY * 2)
      return { x, y }
    })

  const sentCoords = toCoords('sent')
  const failCoords = toCoords('failed')

  const buildPath = (coords: { x: number; y: number }[]) =>
    coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(' ')

  const buildArea = (coords: { x: number; y: number }[]) => {
    const line = buildPath(coords)
    const last = coords[coords.length - 1]
    const first = coords[0]
    return `${line} L ${last.x.toFixed(1)} ${height - padY} L ${first.x.toFixed(1)} ${height - padY} Z`
  }

  return (
    <div className="glass rounded-2xl p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div>
          <h3 className="text-base font-semibold text-slate-900 dark:text-white">{title}</h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">{subtitle}</p>
        </div>
        <div className="flex items-center gap-4 text-xs">
          <span className="flex items-center gap-1.5 text-cyan-500 font-medium">
            <span className="w-2.5 h-2.5 rounded-full bg-cyan-500" />
            OK
          </span>
          <span className="flex items-center gap-1.5 text-rose-500 font-medium">
            <span className="w-2.5 h-2.5 rounded-full bg-rose-500" />
            Fail
          </span>
        </div>
      </div>

      <div className="w-full overflow-hidden">
        <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-48 overflow-visible">
          <defs>
            <linearGradient id="sentGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#06b6d4" stopOpacity="0.35" />
              <stop offset="100%" stopColor="#06b6d4" stopOpacity="0.0" />
            </linearGradient>
            <linearGradient id="failGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#f43f5e" stopOpacity="0.22" />
              <stop offset="100%" stopColor="#f43f5e" stopOpacity="0.0" />
            </linearGradient>
          </defs>

          {[0.25, 0.5, 0.75].map((ratio) => {
            const y = padY + ratio * (height - padY * 2)
            return (
              <line
                key={ratio}
                x1={padX}
                y1={y}
                x2={width - padX}
                y2={y}
                stroke="currentColor"
                className="text-slate-200 dark:text-slate-800"
                strokeDasharray="4 4"
              />
            )
          })}

          <path d={buildArea(failCoords)} fill="url(#failGrad)" />
          <path d={buildPath(failCoords)} fill="none" stroke="#f43f5e" strokeWidth="2" strokeLinecap="round" />

          <path d={buildArea(sentCoords)} fill="url(#sentGrad)" />
          <path d={buildPath(sentCoords)} fill="none" stroke="#06b6d4" strokeWidth="2.5" strokeLinecap="round" />
        </svg>
      </div>
    </div>
  )
}
