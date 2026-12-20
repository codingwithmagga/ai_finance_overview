import Box from '@mui/material/Box'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import { useTheme } from '@mui/material/styles'
import Typography from '@mui/material/Typography'
import { useId, useState } from 'react'

/**
 * Charts drawn as inline SVG from bundled code only. Positions are computed
 * from the figures for drawing; every figure is also in a table next to the
 * chart, which is the text alternative; hovering a bar group only repeats
 * figures of that table. Color is never the only difference:
 * series differ by pattern, marker, or position, and the legend names them.
 */

const WIDTH = 640
const HEIGHT = 260
const MARGIN = { top: 12, right: 12, bottom: 28, left: 12 }
const PLOT_WIDTH = WIDTH - MARGIN.left - MARGIN.right
const PLOT_HEIGHT = HEIGHT - MARGIN.top - MARGIN.bottom

export interface BarSeries {
  name: string
  /** Sizes, never negative. */
  values: number[]
  color: string
  /** Drawn with stripes, so that the series differs by more than color. */
  striped?: boolean
}

interface BarProps {
  label: string
  categories: string[]
  series: BarSeries[]
  /** Text for the largest value, so that the scale is readable. */
  maximumLabel: string
  /** Lines shown while the pointer rests on a category, such as its figures. */
  details?: (index: number) => string[]
}

function Legend({
  items,
}: {
  items: { name: string; color: string; striped?: boolean }[]
}) {
  return (
    <Stack direction="row" spacing={2} sx={{ flexWrap: 'wrap' }}>
      {items.map((item) => (
        <Stack
          key={item.name}
          direction="row"
          spacing={1}
          sx={{ alignItems: 'center' }}
        >
          <svg width="16" height="16" aria-hidden="true">
            <rect
              width="16"
              height="16"
              fill={item.color}
              opacity={item.striped ? 0.55 : 1}
            />
            {item.striped && (
              <path
                d="M0 16 L16 0 M-4 4 L4 -4 M12 20 L20 12"
                stroke="currentColor"
                strokeWidth="2"
              />
            )}
          </svg>
          <Typography variant="body2">{item.name}</Typography>
        </Stack>
      ))}
    </Stack>
  )
}

export function BarChart({
  label,
  categories,
  series,
  maximumLabel,
  details,
}: BarProps) {
  const theme = useTheme()
  const id = useId()
  const [hovered, setHovered] = useState<number | null>(null)
  const maximum = Math.max(1, ...series.flatMap((s) => s.values))
  const slot = PLOT_WIDTH / Math.max(1, categories.length)
  const bar = Math.min(28, (slot * 0.8) / series.length)
  const baseline = MARGIN.top + PLOT_HEIGHT
  const shown = hovered === null ? [] : (details?.(hovered) ?? [])
  return (
    <Stack spacing={1}>
      <Box sx={{ position: 'relative' }}>
        <Box
          component="svg"
          viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
          role="img"
          aria-label={label}
          sx={{
            width: '100%',
            height: 'auto',
            color: 'text.primary',
            display: 'block',
          }}
          onMouseLeave={() => setHovered(null)}
        >
          <text
            x={MARGIN.left}
            y={MARGIN.top}
            fontSize="11"
            fill={theme.palette.text.secondary}
            dominantBaseline="hanging"
          >
            {maximumLabel}
          </text>
          <line
            x1={MARGIN.left}
            x2={WIDTH - MARGIN.right}
            y1={baseline}
            y2={baseline}
            stroke={theme.palette.divider}
          />
          {categories.map((name, index) => {
            const left =
              MARGIN.left + index * slot + (slot - bar * series.length) / 2
            return (
              <g key={name}>
                {hovered === index && (
                  <rect
                    x={MARGIN.left + index * slot}
                    y={MARGIN.top}
                    width={slot}
                    height={PLOT_HEIGHT}
                    fill={theme.palette.action.hover}
                  />
                )}
                {series.map((one, order) => {
                  const height =
                    ((one.values[index] ?? 0) / maximum) * (PLOT_HEIGHT - 16)
                  return (
                    <rect
                      key={one.name}
                      x={left + order * bar}
                      y={baseline - height}
                      width={bar - 2}
                      height={height}
                      fill={one.striped ? `url(#${id}-${order})` : one.color}
                    />
                  )
                })}
                <text
                  x={MARGIN.left + index * slot + slot / 2}
                  y={baseline + 16}
                  fontSize="11"
                  textAnchor="middle"
                  fill={theme.palette.text.secondary}
                >
                  {name}
                </text>
                {details && (
                  <rect
                    data-testid="bar-hover-area"
                    x={MARGIN.left + index * slot}
                    y={MARGIN.top}
                    width={slot}
                    height={PLOT_HEIGHT + MARGIN.bottom}
                    fill="transparent"
                    onMouseEnter={() => setHovered(index)}
                  />
                )}
              </g>
            )
          })}
          <defs>
            {series.map((one, order) => (
              <pattern
                key={one.name}
                id={`${id}-${order}`}
                width="6"
                height="6"
                patternUnits="userSpaceOnUse"
                patternTransform="rotate(45)"
              >
                <rect width="6" height="6" fill={one.color} opacity="0.55" />
                <line
                  x1="0"
                  y1="0"
                  x2="0"
                  y2="6"
                  stroke={one.color}
                  strokeWidth="3"
                />
              </pattern>
            ))}
          </defs>
        </Box>
        {hovered !== null && shown.length > 0 && (
          <Paper
            role="tooltip"
            elevation={3}
            sx={{
              position: 'absolute',
              top: 0,
              left: `${((MARGIN.left + (hovered + 0.5) * slot) / WIDTH) * 100}%`,
              // Near an edge, the box opens towards the middle of the chart.
              transform:
                hovered < categories.length / 2
                  ? 'translateX(8px)'
                  : 'translateX(calc(-100% - 8px))',
              px: 1.5,
              py: 1,
              pointerEvents: 'none',
              whiteSpace: 'nowrap',
            }}
          >
            {shown.map((line, order) => (
              <Typography
                key={line}
                variant="body2"
                sx={{
                  fontWeight: order === 0 ? 'bold' : undefined,
                  fontVariantNumeric: 'tabular-nums',
                }}
              >
                {line}
              </Typography>
            ))}
          </Paper>
        )}
      </Box>
      <Legend items={series} />
    </Stack>
  )
}

export interface LineSeries {
  name: string
  color: string
  points: { x: number; y: number }[]
}

interface LineProps {
  label: string
  series: LineSeries[]
  formatX: (x: number) => string
  formatY: (y: number) => string
}

const MARKERS = ['circle', 'square', 'diamond'] as const

function Marker({
  kind,
  x,
  y,
  color,
}: {
  kind: (typeof MARKERS)[number]
  x: number
  y: number
  color: string
}) {
  if (kind === 'circle') return <circle cx={x} cy={y} r="4" fill={color} />
  if (kind === 'square')
    return <rect x={x - 4} y={y - 4} width="8" height="8" fill={color} />
  return (
    <path
      d={`M${x} ${y - 5} L${x + 5} ${y} L${x} ${y + 5} L${x - 5} ${y} Z`}
      fill={color}
    />
  )
}

export function LineChart({ label, series, formatX, formatY }: LineProps) {
  const theme = useTheme()
  const all = series.flatMap((s) => s.points)
  if (all.length === 0) return null
  const xs = all.map((p) => p.x)
  const ys = all.map((p) => p.y)
  const minX = Math.min(...xs)
  const maxX = Math.max(...xs)
  const minY = Math.min(0, ...ys)
  const maxY = Math.max(0, ...ys)
  const spanY = maxY - minY || 1
  const spanX = maxX - minX
  const at = (p: { x: number; y: number }) => ({
    x:
      MARGIN.left +
      (spanX === 0 ? PLOT_WIDTH / 2 : ((p.x - minX) / spanX) * PLOT_WIDTH),
    y: MARGIN.top + 14 + (1 - (p.y - minY) / spanY) * (PLOT_HEIGHT - 14),
  })
  const zero = at({ x: minX, y: 0 }).y
  return (
    <Stack spacing={1}>
      <Box
        component="svg"
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={label}
        sx={{ width: '100%', height: 'auto' }}
      >
        <text
          x={MARGIN.left}
          y={MARGIN.top}
          fontSize="11"
          fill={theme.palette.text.secondary}
          dominantBaseline="hanging"
        >
          {`${formatY(maxY)} / ${formatY(minY)}`}
        </text>
        <line
          x1={MARGIN.left}
          x2={WIDTH - MARGIN.right}
          y1={zero}
          y2={zero}
          stroke={theme.palette.divider}
          strokeDasharray="4 3"
        />
        {series.map((one, order) => {
          const marker = MARKERS[order % MARKERS.length] ?? 'circle'
          const drawn = one.points.map(at)
          return (
            <g key={one.name}>
              {drawn.length > 1 && (
                <polyline
                  points={drawn.map((p) => `${p.x},${p.y}`).join(' ')}
                  fill="none"
                  stroke={one.color}
                  strokeWidth="2"
                />
              )}
              {drawn.map((p, index) => (
                <Marker
                  key={one.points[index]?.x}
                  kind={marker}
                  x={p.x}
                  y={p.y}
                  color={one.color}
                />
              ))}
            </g>
          )
        })}
        <text
          x={MARGIN.left}
          y={HEIGHT - 8}
          fontSize="11"
          fill={theme.palette.text.secondary}
        >
          {formatX(minX)}
        </text>
        {spanX > 0 && (
          <text
            x={WIDTH - MARGIN.right}
            y={HEIGHT - 8}
            fontSize="11"
            textAnchor="end"
            fill={theme.palette.text.secondary}
          >
            {formatX(maxX)}
          </text>
        )}
      </Box>
      <Legend items={series} />
    </Stack>
  )
}
