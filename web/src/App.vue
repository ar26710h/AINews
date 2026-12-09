<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  listDocuments,
  uploadDocument,
  startParse,
  startExtract,
  listEvents,
  deleteDocument,
} from './api'
import TimelinePanel from './components/TimelinePanel.vue'
import QueryPanel from './components/QueryPanel.vue'
import ReportPanel from './components/ReportPanel.vue'

const activeTab = ref('docs')
const docs = ref([])
const uploading = ref(false)
const events = ref([])
const currentDoc = ref(null)
const drawerVisible = ref(false)
const eventsLoading = ref(false)
let timer = null

// 状态 → 中文标签与颜色
const STATUS = {
  uploaded: { text: '已上传', type: 'info' },
  parsing: { text: '解析中', type: 'warning' },
  parsed: { text: '已解析', type: 'success' },
  extracting: { text: '抽取中', type: 'warning' },
  extracted: { text: '已抽取', type: 'success' },
  failed: { text: '失败', type: 'danger' },
}

const anyBusy = computed(() =>
  docs.value.some((d) => d.status === 'parsing' || d.status === 'extracting'),
)

function statusOf(doc) {
  return STATUS[doc.status] || { text: doc.status, type: 'info' }
}

async function refresh() {
  try {
    docs.value = await listDocuments()
  } catch (err) {
    // 轮询期间的网络抖动不打扰用户
  }
}

// 自定义上传：交给 axios，方便统一处理错误
async function handleUpload({ file }) {
  uploading.value = true
  try {
    await uploadDocument(file)
    ElMessage.success('上传成功')
    await refresh()
  } catch (err) {
    ElMessage.error(err?.response?.data?.error?.message || '上传失败')
  } finally {
    uploading.value = false
  }
}

async function handleParse(doc) {
  try {
    await startParse(doc.id)
    ElMessage.success('已加入解析队列')
    await refresh()
  } catch (err) {
    ElMessage.error(err?.response?.data?.error?.message || '触发失败')
  }
}

async function handleExtract(doc) {
  try {
    await startExtract(doc.id)
    ElMessage.success('已加入抽取队列')
    await refresh()
  } catch (err) {
    ElMessage.error(err?.response?.data?.error?.message || '触发失败')
  }
}

async function showEvents(doc) {
  currentDoc.value = doc
  drawerVisible.value = true
  eventsLoading.value = true
  try {
    events.value = await listEvents(doc.id)
  } catch (err) {
    ElMessage.error('获取事件失败')
  } finally {
    eventsLoading.value = false
  }
}

// 删除不可恢复，必须二次确认
async function handleDelete(doc) {
  try {
    await ElMessageBox.confirm(
      `删除《${doc.filename}》会同时删除它抽出的事件与解析产物，无法恢复。`,
      '确认删除',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  try {
    await deleteDocument(doc.id)
    ElMessage.success('已删除')
    await refresh()
  } catch (err) {
    ElMessage.error(err?.response?.data?.error?.message || '删除失败')
  }
}

function canParse(doc) {
  return ['uploaded', 'parsed', 'extracted', 'failed'].includes(doc.status)
}

function canExtract(doc) {
  return Boolean(doc.markdown_path) && ['parsed', 'extracted', 'failed'].includes(doc.status)
}

onMounted(() => {
  refresh()
  timer = setInterval(refresh, 3000)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<template>
  <div class="page-header">
    <h1>新闻事件智能解析</h1>
    <span class="sub">上传 PDF → 解析 → 抽取事件 → 时间线</span>
  </div>

  <el-tabs v-model="activeTab">
    <el-tab-pane label="文档" name="docs">
      <div class="card">
        <h2>上传文档</h2>
        <el-upload
          :show-file-list="false"
          :http-request="handleUpload"
          accept=".pdf"
          :disabled="uploading"
        >
          <el-button type="primary" :loading="uploading">选择 PDF 上传</el-button>
        </el-upload>
        <p class="muted">仅支持 PDF，单文件不超过 50 MB。上传后点「解析」再点「抽取」。</p>
      </div>

      <div class="card">
        <div class="toolbar">
          <h2>文档列表</h2>
          <span class="muted">每 3 秒自动刷新</span>
        </div>

        <el-table :data="docs" style="width: 100%" empty-text="还没有文档，先上传一个 PDF">
          <el-table-column prop="id" label="ID" width="70" />
          <el-table-column prop="filename" label="文件名" min-width="180" show-overflow-tooltip />
          <el-table-column label="状态" width="110">
            <template #default="{ row }">
              <el-tag :type="statusOf(row).type" size="small">{{ statusOf(row).text }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="产物" width="90">
            <template #default="{ row }">
              <span class="muted">{{ row.markdown_path ? '已生成' : '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="created_at" label="创建时间" width="170" />
          <el-table-column label="操作" width="330">
            <template #default="{ row }">
              <el-button size="small" :disabled="!canParse(row)" @click="handleParse(row)">
                解析
              </el-button>
              <el-button size="small" :disabled="!canExtract(row)" @click="handleExtract(row)">
                抽取
              </el-button>
              <el-button size="small" type="primary" plain @click="showEvents(row)">
                事件
              </el-button>
              <el-button size="small" type="danger" plain @click="handleDelete(row)">
                删除
              </el-button>
            </template>
          </el-table-column>
        </el-table>

        <el-alert
          v-for="doc in docs.filter((d) => d.status === 'failed')"
          :key="doc.id"
          :title="`文档 ${doc.id} 处理失败`"
          :description="doc.error_message || '未知错误'"
          type="error"
          show-icon
          :closable="false"
          style="margin-top: 12px"
        />
      </div>
    </el-tab-pane>

    <el-tab-pane label="查询" name="query">
      <QueryPanel />
    </el-tab-pane>

    <el-tab-pane label="时间线" name="timeline">
      <TimelinePanel />
    </el-tab-pane>

    <el-tab-pane label="报告" name="report">
      <ReportPanel />
    </el-tab-pane>
  </el-tabs>

  <el-drawer v-model="drawerVisible" size="60%" :title="`文档 ${currentDoc?.id ?? ''} 的事件`">
    <el-table
      v-loading="eventsLoading"
      :data="events"
      empty-text="这个文档还没有事件（先解析再抽取）"
    >
      <el-table-column prop="title" label="标题" min-width="160" show-overflow-tooltip />
      <el-table-column prop="event_time" label="时间" width="110" />
      <el-table-column prop="category" label="类别" width="80" />
      <el-table-column prop="importance" label="重要度" width="80" />
      <el-table-column label="置信度" width="90">
        <template #default="{ row }">{{ row.confidence.toFixed(2) }}</template>
      </el-table-column>
      <el-table-column label="证据" min-width="220">
        <template #default="{ row }">
          <div class="evidence">{{ row.evidence }}</div>
        </template>
      </el-table-column>
    </el-table>
  </el-drawer>
</template>
