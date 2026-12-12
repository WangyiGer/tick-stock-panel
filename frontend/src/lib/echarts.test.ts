// @vitest-environment jsdom
import { afterEach, beforeAll, expect, it } from 'vitest'
import { SVGRenderer } from 'echarts/renderers'
import { echarts, type ECharts } from './echarts'

// jsdom 没有 canvas；SVG 渲染器仍会用 canvas 量文字宽度，给个最小桩避免报错刷屏。
beforeAll(() => {
  Object.defineProperty(HTMLCanvasElement.prototype, 'getContext', {
    configurable: true,
    value: () => ({ measureText: (text: string) => ({ width: text.length * 6 }) }),
  })
})

// 测试环境没有 canvas，用 SVG 渲染器走通真实绘制流程。
echarts.use([SVGRenderer])

let chart: ECharts | null = null

afterEach(() => {
  try {
    chart?.dispose()
  } catch {
    // jsdom 没有 canvas 实现，销毁画布层会抛错；不影响注册表断言。
  }
  chart = null
})

/**
 * 按需注册的回归护栏: 全量 `echarts` 换成 core 后, 漏注册图表或组件不会在
 * 类型检查阶段暴露, 只会在运行时静默丢系列。这里真实构建一份覆盖项目全部
 * 图表类型的 option, 确保注册表完整。
 */
it('registers every chart and component used by the app', () => {
  const host = document.createElement('div')
  chart = echarts.init(host, undefined, { renderer: 'svg', width: 640, height: 360 })
  chart.setOption({
    tooltip: { trigger: 'axis' },
    legend: {},
    grid: { left: 40, right: 20, top: 30, bottom: 40 },
    xAxis: [
      { type: 'category', data: ['a', 'b'] },
      { type: 'category', data: ['c', 'd'], show: false },
    ],
    yAxis: [
      { type: 'value' },
      { type: 'category', data: ['e', 'f'], show: false },
    ],
    dataZoom: [{ type: 'inside' }],
    visualMap: { min: 0, max: 10, seriesIndex: 3, calculable: false },
    graphic: [{ type: 'text', left: 8, top: 8, style: { text: 'ok' } }],
    series: [
      { type: 'line', data: [1, 2], markLine: { data: [{ yAxis: 1.5 }] }, markPoint: { data: [{ type: 'max' }] }, markArea: { data: [[{ xAxis: 'a' }, { xAxis: 'b' }]] } },
      { type: 'bar', data: [2, 1] },
      { type: 'candlestick', data: [[1, 2, 0.5, 1.5], [1.5, 2.5, 1, 2]] },
      { type: 'heatmap', xAxisIndex: 1, yAxisIndex: 1, data: [[0, 0, 1], [1, 1, 2]] },
      { type: 'pie', radius: ['40%', '60%'], data: [{ value: 1, name: 'x' }] },
      { type: 'custom', renderItem: () => ({ type: 'rect' }), data: [0, 1] },
    ],
  } as never)

  const types = (chart.getOption() as { series: { type: string }[] }).series.map((s) => s.type)
  expect(types.sort()).toEqual(['bar', 'candlestick', 'custom', 'heatmap', 'line', 'pie'])
})
