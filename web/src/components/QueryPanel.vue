<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { createQuery, getTask, listDocuments, listTasks } from '../api'

const query = ref('')
const submitting = ref(false)
const tasks = ref([])
const docs = ref([])
const selectedDocs = ref([])

const detailVisible = ref(false)
const detailTitle = ref('')
const detailTask = ref(null)
const detailEvents = ref([])
const detailLoading = ref(false)
let timer = null
let reqSeq = 0

// 分级：默认只展示 level=2，level=1 折叠为"相关背景"
const directEvents = computed(() => detailEvents.value.filter((e) => (e.level ?? 2) === 2))
const backgroundEvents = computed(() => detailEvents.value.filter((e) => (e.level ?? 2) === 1))

const STATUS = {
  queued: { text: '排队中', type: 'info' },
  running: { text: '查询中', type: 'warning' },
  succeeded: { text: '已完成', type: 'success' },
  failed: { text: '失败', type: 'danger' },
}

function statusOf(task) {
  return STATUS[task.status] || { text: task.status, type: 'info' }
}

async function refresh() {
  try {
    tasks.value = await listTasks()
  } catch {
    // 轮询期间抖动不打扰用户
  }
}

async function loadDocs() {
  try {
    docs.value = await listDocuments()
  } catch {
    // 文档列表失败不影响查询
  }
}

async function submit() {
  const text = query.value.trim()
  if (!text) {
    ElMessage.warning('先输入要查询的内容')
    return
  }
  submitting.value = true
  try {
    await createQuery(text, selectedDocs.value)
    ElMessage.success('已提交查询')
    query.value = ''
    await refresh()
  } catch (err) {
    ElMessage.error(err?.response?.data?.error?.message || '提交失败')
  } finally {
    submitting.value = false
  }
}

async function openDetail(task) {
  // 请求令牌：快速切换任务时，让先发的请求作废，避免旧响应覆盖新任务
  const my = ++reqSeq
  detailTitle.value = task.query_text
  detailTask.value = task
  detailEvents.value = []
  detailVisible.value = true
  detailLoading.value = true
  try {
    const data = await getTask(task.id)
    if (my !== reqSeq) return
    detailTask.value = data.task
    detailEvents.value = data.events
  } catch (err) {
    if (my !== reqSeq) return
    ElMessage.error(err?.response?.data?.error?.message || '获取任务详情失败')
    detailEvents.value = []
  } finally {
    if (my === reqSeq) detailLoading.value = false
  }
}

onMounted(() => {
  loadDocs()
  refresh()
  // 任务在 worker 里执行，轮询拿状态
  timer = setInterval(refresh, 3000)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
  timer = null
})
</script>

<template>
  <div class="card">
    <div class="toolbar">
      <h2>查询事件</h2>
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
        >
          <el-option
            v-for="doc in docs"
            :key="doc.id"
            :label="`${doc.id}. ${doc.filename}`"
            :value="doc.id"
          />
        </el-select>
      </div>
    </div>

    <div class="query-row">
      <el-input
        v-model="query"
        size="small"
        maxlength="500"
        show-word-limit
        placeholder="例如：欧盟对中国电动汽车加征了多少关税？"
        @keyup.enter="submit"
      />
      <el-button size="small" type="primary" :loading="submitting" @click="submit">提交查询</el-button>
    </div>

    <h3 class="sub-title">分析任务</h3>
    <el-table :data="tasks" size="small" empty-text="还没有查询任务">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="query_text" label="查询内容" min-width="200" show-overflow-tooltip />
      <el-table-column prop="event_count" label="事件数" width="80" />
      <el-table-column label="事件名称" min-width="240" show-overflow-tooltip>
        <template #default="{ row }">{{ row.event_titles || '—' }}</template>
      </el-table-column>
      <el-table-column label="背景" width="70">
        <template #default="{ row }">{{ row.background_count || 0 }}</template>
      </el-table-column>
      <el-table-column prop="created_at" label="查询时间" width="170" />
      <el-table-column label="状态" width="150">
        <template #default="{ row }">
          <el-tag size="small" :type="statusOf(row).type">{{ statusOf(row).text }}</el-tag>
          <el-tag
            v-if="row.status === 'succeeded' && row.answerable === false"
            size="small"
            type="warning"
            style="margin-left: 4px"
          >
            信息不足
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="90">
        <template #default="{ row }">
          <el-button size="small" plain @click="openDetail(row)">查看</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-alert
      v-for="task in tasks.filter((t) => t.status === 'failed')"
      :key="task.id"
      :title="`任务 ${task.id} 查询失败`"
      :description="task.error_message || '未知错误'"
      type="error"
      show-icon
      :closable="false"
      style="margin-top: 12px"
    />
  </div>

  <el-drawer v-model="detailVisible" size="60%" :title="detailTitle">
    <div v-loading="detailLoading">
      <el-alert
        v-if="detailTask && detailTask.answerable === false"
        type="warning"
        show-icon
        :closable="false"
        style="margin-bottom: 12px"
        :title="`已命中相关事件，但未包含回答问题所需的信息：${detailTask.missing || '具体内容未说明'}`"
      />

      <p v-if="detailTask && detailTask.llm_reason" class="reason">
        筛选依据：{{ detailTask.llm_reason }}
      </p>

      <h4 class="group-title">直接回答（{{ directEvents.length }} 条）</h4>
      <el-table :data="directEvents" size="small" empty-text="没有能直接回答的事件">
        <el-table-column prop="title" label="标题" min-width="180" show-overflow-tooltip />
        <el-table-column prop="event_time" label="时间" width="110" />
        <el-table-column prop="score" label="相关度" width="80" />
        <el-table-column prop="category" label="类别" width="80" />
        <el-table-column prop="importance" label="重要度" width="80" />
        <el-table-column prop="summary" label="摘要" min-width="220" show-overflow-tooltip />
      </el-table>

      <el-collapse v-if="backgroundEvents.length" style="margin-top: 12px">
        <el-collapse-item :title="`相关背景（${backgroundEvents.length} 条，默认折叠）`" name="bg">
          <el-table :data="backgroundEvents" size="small">
            <el-table-column prop="title" label="标题" min-width="180" show-overflow-tooltip />
            <el-table-column prop="event_time" label="时间" width="110" />
            <el-table-column prop="summary" label="摘要" min-width="240" show-overflow-tooltip />
          </el-table>
        </el-collapse-item>
      </el-collapse>
    </div>
  </el-drawer>
</template>

<style scoped>
.card {
  background: #fff;
  border-radius: 8px;
  padding: 16px 20px 20px;
}
.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.toolbar h2 {
  font-size: 16px;
  margin: 0;
}
.query-row {
  display: flex;
  gap: 8px;
  margin-bottom: 8px;
}
.sub-title {
  font-size: 14px;
  margin: 16px 0 8px;
  color: #303133;
}
.reason {
  font-size: 13px;
  color: #606266;
  background: #f5f7fa;
  border-radius: 4px;
  padding: 8px 10px;
  margin: 0 0 12px;
}
.group-title {
  font-size: 13px;
  color: #303133;
  margin: 8px 0;
}
</style>
