/**
 * 按需注册 ECharts 模块，避免全量包进入产物。
 *
 * 全量 `import * as echarts from 'echarts'` 会把所有图表与组件打进包里
 * (压缩前约 1 MB)。这里只注册项目实际用到的图表/组件，新增图表类型时
 * 必须同步在此 `use()`，否则运行时会报 "series type not exists"。
 */
import * as echarts from 'echarts/core'
import {
  BarChart,
  CandlestickChart,
  CustomChart,
  HeatmapChart,
  LineChart,
  PieChart,
} from 'echarts/charts'
import {
  AxisPointerComponent,
  DataZoomComponent,
  GraphicComponent,
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  MarkPointComponent,
  TitleComponent,
  TooltipComponent,
  VisualMapComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([
  BarChart,
  CandlestickChart,
  CustomChart,
  HeatmapChart,
  LineChart,
  PieChart,
  AxisPointerComponent,
  DataZoomComponent,
  GraphicComponent,
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  MarkPointComponent,
  TitleComponent,
  TooltipComponent,
  VisualMapComponent,
  CanvasRenderer,
])

export { echarts }
/** 与按需注册的 core 实例同源，避免与全量包 `ECharts` 类型的私有字段冲突。 */
export type ECharts = ReturnType<typeof echarts.init>
