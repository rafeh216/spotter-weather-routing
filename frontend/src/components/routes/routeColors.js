const ROUTE_COLORS = ['#0f4c81', '#0d9488', '#b45309', '#475569']

export function getRouteColor(index) {
  return ROUTE_COLORS[index % ROUTE_COLORS.length]
}
