<script setup>
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import * as echarts from 'echarts'
import { getTimeline, reportUrl } from '../api'

const loading = ref(false)
const events = ref([])
const stats = ref(null)
const chartRef = ref(null)
let chart = null

// 类别 → 颜色，和表格里的标签保持一致的观感
const CATEGORY_COLOR = {
  政策: '#409eff',
  事故: '#f56c6c',
  会议: '#e6a23c',
  经济: '#67c23a',
  科技: '#909399',
  社会: '#b37feb',
  军事: '#8e44ad',
  其它: '#c0c4cc',
}

const IMPORTANCE_LABEL = { 1: '常规', 2: '局部', 3: '区域', 4: '全国重要', 5: '重大' }

async function load() {
  loading.value = true
  try {
    const data = await getTimeline()
    events.value = data.events
    stats.value = data.stats
    await nextTick()
    renderChart()
  } finally {
    loading.value = false
  }
}

function renderChart() {
  if (!chartRef.value) return
  if (!chart) {
    chart = echarts.init(chartRef.value)
    window.addEventListener('resize', handleResize)
  }

  const points = events.value
    .filter((e) => e.event_time)
    .map((e) => ({
      name: e.title,
      value: [e.event_time, e.importance],
      category: e.category,
      confidence: e.confidence,
      evidence: e.evidence,
      filename: e.filename,
      itemStyle: { color: CATEGORY_COLOR[e.category] || CATEGORY_COLOR['其它'] },
      symbolSize: 10 + (e.confidence || 0) * 16,
    }))

  chart.setOption(
    {
      tooltip: {
        trigger: 'item',
        formatter: (p) => {
          const d = p.data
          return [
            `<b>${d.name}</b>`,
            `时间：${d.value[0]}`,
            `类别：${d.category}　重要度：${d.value[1]}（${IMPORTANCE_LABEL[d.value[1]] || ''}）`,
            `置信度：${d.confidence}`,
            `来源：${d.filename}`,
            `<span style="color:#909399">证据：${(d.evidence || '').slice(0, 80)}…</span>`,
          ].join('<br/>')
        },
      },
      grid: { left: 60, right: 30, top: 30, bottom: 60 },
      xAxis: { type: 'time', name: '事件时间', axisLabel: { formatter: '{MM}-{dd}' } },
      yAxis: {
        type: 'value',
        name: '重要度',
        min: 0.5,
        max: 5.5,
        interval: 1,
        axisLabel: { formatter: (v) => IMPORTANCE_LABEL[v] || v },
      },
      series: [
        {
          type: 'scatter',
          data: points,
          emphasis: { focus: 'self', scale: 1.4 },
        },
      ],
    },
    true,
  )
}

function handleResize() {
  chart?.resize()
}

function exportReport() {
  window.open(reportUrl, '_blank')
}

onMounted(load)
onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  chart?.dispose()
  chart = null
})
</script>

<template>
  <div class="card">
    <div class="toolbar">
      <h2>事件时间线</h2>
      <div>
        <el-button size="small" @click="load">刷新</el-button>
        <el-button size="small" type="primary" @click="exportReport">导出 Markdown 报告</el-button>
      </div>
    </div>

    <el-descriptions v-if="stats" :column="3" border size="small">
      <el-descriptions-item label="事件总数">{{ stats.total }}</el-descriptions-item>
      <el-descriptions-item label="时间跨度">
        {{ stats.earliest || '—' }} ~ {{ stats.latest || '—' }}
      </el-descriptions-item>
      <el-descriptions-item label="类别分布">
        <el-tag
          v-for="(count, name) in stats.by_category"
          :key="name"
          size="small"
          style="margin-right: 6px"
          :color="CATEGORY_COLOR[name] || CATEGORY_COLOR['其它']"
          effect="dark"
        >
          {{ name }} {{ count }}
        </el-tag>
      </el-descriptions-item>
    </el-descriptions>

    <div v-loading="loading" style="margin-top: 16px">
      <el-empty v-if="!events.length" description="还没有事件，先上传文档并完成抽取" />
      <div v-show="events.length" ref="chartRef" style="width: 100%; height: 420px"></div>
    </div>

    <p class="muted">
      横轴是事件发生时间，纵轴是重要度（1 常规 → 5 重大），圆点大小表示置信度，颜色表示类别。
    </p>
  </div>
</template>
