import { lazy } from 'react'
import { GitMerge } from 'lucide-react'
import type { FrontendExtension } from '@/extensions/types'

export const FusionPage = lazy(() => import('./Page').then(m => ({ default: m.FusionPage })))

const extension: FrontendExtension = {
  id: 'stock-monitor.fusion',
  apiVersion: 1,
  routes: [{ id: 'fusion', path: '/fusion', component: FusionPage }],
  navigation: [
    { id: 'fusion', routeId: 'fusion', label: '监控联动', icon: GitMerge, order: 5 },
  ],
}

export default extension
