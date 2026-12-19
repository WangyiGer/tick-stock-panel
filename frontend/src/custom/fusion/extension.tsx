import { lazy } from 'react'
import { LayoutDashboard } from 'lucide-react'
import type { FrontendExtension } from '@/extensions/types'

export const FusionPage = lazy(() => import('./Page').then(m => ({ default: m.FusionPage })))

const extension: FrontendExtension = {
  id: 'stock-monitor.fusion',
  apiVersion: 1,
  routes: [{ id: 'fusion', path: '/fusion', component: FusionPage }],
  navigation: [
    { id: 'fusion', routeId: 'fusion', label: '工作台总览', icon: LayoutDashboard, order: 5 },
  ],
}

export default extension
