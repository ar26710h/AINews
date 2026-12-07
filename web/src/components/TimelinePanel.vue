<script setup>
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import * as echarts from 'echarts'
import { getTimeline, listDocuments, reportUrl } from '../api'

const loading = ref(false)
const events = ref([])
const stats = ref(null)
// 默认只显示“已发生”；计划/背景事件不删除，勾选后可见
const showPlanned = ref(false)
// 文档范围：空数组 = 全部文档
const docOptions = ref([])
const selectedDocs = ref([])
const chartRef = ref(null)
let chart = null
let observer = null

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

// 只把选中范围传给后端；不选 = 全部
function docParams() {
  return selectedDocs.value.length ? { document_ids: selectedDocs.value.join(',') } : {}
}

async function load() {
  loading.value = true
  try {
    const data = await getTimeline({
      include_planned: showPlanned.value,
      ...docParams(),
    })
    events.value = data.events
    stats.value = data.stats
    await nextTick()
    renderChart()
  } finally {
    loading.value = false
  }
}

async function loadDocs() {
  try {
    docOptions.value = await listDocuments()
  } catch {
    // 文档列表拉取失败不影响时间线本身
  }
}

function togglePlanned() {
  load()
}

function onDocsChange() {
  load()
}

/**
 * 图表容器所在的页签默认是 display:none，宽度为 0。
 * 在这里用 ResizeObserver 监听尺寸，等页签可见时自动 resize，
 * 否则 echarts 会按 0 宽度初始化，图被压成一条缝。
 */
function ensureChart() {
  if (!chartRef.value) return null
  if (!chart) {
    chart = echarts.init(chartRef.value)
    observer = new ResizeObserver(() => chart && chart.resize())
    observer.observe(chartRef.value)
  }
  return chart
}

function renderChart() {
  const instance = ensureChart()
  if (!instance) return

  const points = events.value
    .filter((e) => e.event_time)
    .map((e) => ({
      name: e.title,
      // y 轴是 category，所以 value[1] 放标签；数值另外放进 importance 供提示框使用
      value: [e.event_time, IMPORTANCE_LABEL[e.importance] || '其它'],
      importance: e.importance,
      precision: e.time_precision,
      status: e.event_status || '已发生',
      category: e.category,
      confidence: e.confidence,
      evidence: e.evidence,
      filename: e.filename,
      sources: e.sources || [],
      itemStyle: { color: CATEGORY_COLOR[e.category] || CATEGORY_COLOR['其它'] },
      symbolSize: 12 + (e.confidence || 0) * 16,
    }))

  // 只精确到月的事件，时间显示成“2024-10（月）”，避免被误读成当月 1 日
  const timeText = (d) => (d.precision === 'month' ? `${String(d.value[0]).slice(0, 7)}（月）` : d.value[0])
  const sourceText = (d) => {
    const names = (d.sources || []).map((s) => s.filename)
    return names.length ? names.join('、') : d.filename
  }

  instance.setOption(
    {
      tooltip: {
        trigger: 'item',
        confine: true, // 贴着左边缘时不把提示框挤出容器
        formatter: (p) => {
          const d = p.data
          return [
            `<b>${d.name}</b>`,
            `时间：${timeText(d)}`,
            `类别：${d.category}　重要度：${d.value[1]}（${d.importance}）`,
            d.status && d.status !== '已发生' ? `<span style="color:#e6a23c">状态：${d.status}</span>` : '',
            `置信度：${d.confidence}`,
            `来源：${sourceText(d)}`,
            `<span style="color:#909399">证据：${(d.evidence || '').slice(0, 80)}…</span>`,
          ]
            .filter(Boolean)
            .join('<br/>')
        },
      },
      grid: { left: 90, right: 40, top: 40, bottom: 70 },
      xAxis: {
        type: 'time',
        name: '事件时间',
        nameLocation: 'middle',
        nameGap: 40,
        // 只跨一两天时，默认会细分到小时但标签只显示月-日，导致一排相同的日期
        minInterval: 24 * 3600 * 1000,
        axisLabel: { formatter: '{yyyy}-{MM}-{dd}', hideOverlap: true },
      },
      yAxis: {
        type: 'category',
        name: '重要度',
        data: ['常规', '局部', '区域', '全国重要', '重大'],
        splitLine: { show: true, lineStyle: { type: 'dashed' } },
      },
      series: [
        {
          type: 'scatter',
          data: points,
          emphasis: { focus: 'self', scale: 1.4 },
          label: {
            show: points.length <= 8,
            position: 'top',
            formatter: (p) => p.data.name,
            fontSize: 11,
            color: '#606266',
          },
        },
      ],
    },
    true,
  )

  instance.resize()
}

function exportReport() {
  window.open(reportUrl({ include_planned: showPlanned.value, ...docParams() }), '_blank')
}

onMounted(() => {
  loadDocs()
  load()
})
onUnmounted(() => {
  observer?.disconnect()
  observer = null
  chart?.dispose()
  chart = null
})
</script>

<template>
  <div class="card">
    <div class="toolbar">
      <h2>事件时间线</h2>
      <div>
        <el-select
          v-model="selectedDocs"
          multiple
          collapse-tags
          collapse-tags-tooltip
          clearable
          filterable
          size="small"
          placeholder="全部文档"
          style="width: 220px; margin-right: 12px"
          @change="onDocsChange"
        >
          <el-option
            v-for="doc in docOptions"
            :key="doc.id"
            :label="`${doc.id}. ${doc.filename}`"
            :value="doc.id"
          />
        </el-select>
        <el-checkbox v-model="showPlanned" size="small" style="margin-right: 12px" @change="togglePlanned">
          显示计划/背景
        </el-checkbox>
        <el-button size="small" @click="load">刷新</el-button>
        <el-button size="small" type="primary" @click="exportReport">导出 Markdown 报告</el-button>
      </div>
    </div>

    <div v-if="stats" class="stat-row">
      <div class="stat"><span class="stat-label">事件总数</span><b>{{ stats.total }}</b></div>
      <div class="stat">
        <span class="stat-label">时间跨度</span>
        <b>{{ stats.earliest || '—' }}</b><span class="muted"> ~ {{ stats.latest || '—' }}</span>
      </div>
      <div class="stat">
        <span class="stat-label">类别分布</span>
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
      </div>
    </div>

    <p v-if="stats && stats.planned_hidden" class="muted" style="margin: 4px 0 0">
      已隐藏 {{ stats.planned_hidden }} 条“计划/背景”事件（勾选上方复选框可查看）
    </p>

    <div v-loading="loading" style="margin-top: 8px">
      <el-empty v-if="!events.length" description="还没有事件，先上传文档并完成抽取" />
      <div v-show="events.length" ref="chartRef" class="chart-box"></div>
    </div>

    <p class="muted">
      横轴是事件发生时间，纵轴是重要度（1 常规 → 5 重大），圆点大小表示置信度，颜色表示类别。
    </p>
  </div>
</template>

<style scoped>
.stat-row {
  display: flex;
  gap: 32px;
  align-items: center;
  padding: 10px 14px;
  background: #f5f7fa;
  border-radius: 6px;
  font-size: 13px;
}

.stat {
  display: flex;
  align-items: center;
  gap: 8px;
}

.stat-label {
  color: var(--muted);
}

.chart-box {
  width: 100%;
  height: 420px;
}
</style>
