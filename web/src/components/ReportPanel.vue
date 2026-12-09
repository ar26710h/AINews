<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  createReport,
  getReport,
  listDocuments,
  listReports,
  reportMdUrl,
  updateReport,
} from '../api'

const docs = ref([])
const selectedDocs = ref([])
const reports = ref([])
const generating = ref(false)
const saving = ref(false)

const report = ref(null)
const title = ref('')
const content = ref('')
const mode = ref('preview') // preview | edit

// 标题是正文首行 H1 的唯一来源：输入时实时改写正文，预览立刻跟着变。
// 反过来，若用户在“编辑”里改了 H1，保存时以正文为准回写标题（见 save()）。
let syncingTitle = false
watch(title, (value) => {
  if (syncingTitle || !content.value) return
  const clean = (value || '').trim()
  if (!clean) return
  const lines = content.value.split('\n')
  if (lines[0]?.startsWith('# ')) {
    if (lines[0] === `# ${clean}`) return
    lines[0] = `# ${clean}`
  } else {
    lines.unshift(`# ${clean}`, '')
  }
  syncingTitle = true
  content.value = lines.join('\n')
  syncingTitle = false
})

function docParams() {
  return selectedDocs.value.length ? { document_ids: selectedDocs.value } : {}
}

async function loadDocs() {
  try {
    docs.value = await listDocuments()
  } catch {
    // 列表失败不影响已有报告
  }
}

async function loadReports() {
  try {
    reports.value = await listReports()
  } catch {
    reports.value = []
  }
}

async function generate() {
  // 与摘要一致：没选范围先提醒，否则会把几套语料写进同一份报告
  if (!selectedDocs.value.length) {
    try {
      await ElMessageBox.confirm(
        `当前没有选择文档范围，将使用全部 ${docs.value.length} 篇文档生成报告。` +
          '若库里有多套语料，不同主题的事件会被写进同一份报告。',
        '确认文档范围',
        { confirmButtonText: '全选并生成', cancelButtonText: '去选择', type: 'warning' },
      )
    } catch {
      return
    }
    selectedDocs.value = docs.value.map((doc) => doc.id)
  }

  generating.value = true
  try {
    const data = await createReport(docParams())
    report.value = data
    title.value = data.title
    content.value = data.content
    mode.value = 'preview'
    await loadReports()
    ElMessage.success('报告已生成')
  } catch (err) {
    ElMessage.error(err?.response?.data?.error?.message || '生成失败')
  } finally {
    generating.value = false
  }
}

async function openReport(item) {
  try {
    const data = await getReport(item.id)
    report.value = data
    title.value = data.title
    content.value = data.content
    mode.value = 'preview'
  } catch (err) {
    ElMessage.error(err?.response?.data?.error?.message || '打开失败')
  }
}

async function save() {
  if (!report.value) return
  // 用户在正文里改过 H1 时，以正文为准回写标题，避免两处不一致
  const firstLine = (content.value || '').split('\n')[0] || ''
  if (firstLine.startsWith('# ')) {
    const heading = firstLine.slice(2).trim()
    if (heading && heading !== title.value.trim()) {
      syncingTitle = true
      title.value = heading
      syncingTitle = false
    }
  }
  saving.value = true
  try {
    const data = await updateReport(report.value.id, { title: title.value, content: content.value })
    report.value = data
    ElMessage.success('已保存')
  } catch (err) {
    ElMessage.error(err?.response?.data?.error?.message || '保存失败')
  } finally {
    saving.value = false
  }
}

// 极简 Markdown → 结构：标题、段落、表格、引用、列表
function blocks() {
  const lines = (content.value || '').split('\n')
  const out = []
  let i = 0
  while (i < lines.length) {
    const line = lines[i]
    if (/^\|/.test(line)) {
      const rows = []
      while (i < lines.length && /^\|/.test(lines[i])) {
        const cells = lines[i].split('|').slice(1, -1).map((c) => c.trim())
        if (!cells.every((c) => /^-{3,}$|^:?-+:?$/.test(c))) rows.push(cells)
        i += 1
      }
      if (rows.length) out.push({ type: 'table', rows })
      continue
    }
    if (line.startsWith('### ')) out.push({ type: 'h3', text: line.slice(4) })
    else if (line.startsWith('## ')) out.push({ type: 'h2', text: line.slice(3) })
    else if (line.startsWith('# ')) out.push({ type: 'h1', text: line.slice(2) })
    else if (line.startsWith('> ')) out.push({ type: 'quote', text: line.slice(2) })
    else if (line.startsWith('- ')) out.push({ type: 'li', text: line.slice(2) })
    else if (line.trim()) out.push({ type: 'p', text: line })
    i += 1
  }
  return out
}

const blocksData = computed(() => blocks())

onMounted(() => {
  loadDocs()
  loadReports()
})
</script>

<template>
  <div class="card">
    <div class="toolbar">
      <h2>分析报告</h2>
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
          style="width: 220px; margin-right: 8px"
        >
          <el-option
            v-for="doc in docs"
            :key="doc.id"
            :label="`${doc.id}. ${doc.filename}`"
            :value="doc.id"
          />
        </el-select>
        <el-button size="small" :disabled="!docs.length" @click="selectedDocs = docs.map((d) => d.id)">
          全选
        </el-button>
        <el-button size="small" type="primary" :loading="generating" @click="generate">
          生成报告
        </el-button>
      </div>
    </div>

    <el-empty v-if="!report" description="选择文档范围后点「生成报告」" />

    <div v-else>
      <div class="editor-bar">
        <el-input v-model="title" size="small" style="max-width: 420px" placeholder="报告名称（会同步到正文标题）" />
        <div>
          <el-radio-group v-model="mode" size="small">
            <el-radio-button value="preview">预览</el-radio-button>
            <el-radio-button value="edit">编辑</el-radio-button>
          </el-radio-group>
          <el-button size="small" :loading="saving" style="margin-left: 8px" @click="save">保存</el-button>
          <el-button size="small" tag="a" :href="reportMdUrl(report.id)" target="_blank">下载 Markdown</el-button>
        </div>
      </div>

      <el-input
        v-if="mode === 'edit'"
        v-model="content"
        type="textarea"
        :rows="24"
        class="editor"
      />

      <div v-else class="preview">
        <template v-for="(block, index) in blocksData" :key="index">
          <h1 v-if="block.type === 'h1'">{{ block.text }}</h1>
          <h2 v-else-if="block.type === 'h2'">{{ block.text }}</h2>
          <h3 v-else-if="block.type === 'h3'">{{ block.text }}</h3>
          <blockquote v-else-if="block.type === 'quote'">{{ block.text }}</blockquote>
          <li v-else-if="block.type === 'li'">{{ block.text }}</li>
          <table v-else-if="block.type === 'table'">
            <thead>
              <tr><th v-for="(c, i) in block.rows[0]" :key="i">{{ c }}</th></tr>
            </thead>
            <tbody>
              <tr v-for="(row, ri) in block.rows.slice(1)" :key="ri">
                <td v-for="(c, ci) in row" :key="ci">{{ c }}</td>
              </tr>
            </tbody>
          </table>
          <p v-else>{{ block.text }}</p>
        </template>
      </div>
    </div>

    <h3 class="sub-title">历史报告</h3>
    <el-table :data="reports" size="small" empty-text="还没有生成过报告">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="title" label="标题" min-width="240" show-overflow-tooltip />
      <el-table-column prop="event_count" label="事件数" width="80" />
      <el-table-column prop="created_at" label="生成时间" width="180" />
      <el-table-column label="操作" width="90">
        <template #default="{ row }">
          <el-button size="small" plain @click="openReport(row)">打开</el-button>
        </template>
      </el-table-column>
    </el-table>
  </div>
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
.editor-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}
.editor {
  font-family: Consolas, monospace;
}
.preview {
  border: 1px solid #ebeef5;
  border-radius: 6px;
  padding: 16px 22px;
  max-height: 620px;
  overflow: auto;
}
.preview h1 {
  font-size: 20px;
  margin: 8px 0 12px;
}
.preview h2 {
  font-size: 16px;
  margin: 18px 0 8px;
  border-left: 3px solid #409eff;
  padding-left: 8px;
}
.preview h3 {
  font-size: 14px;
  margin: 12px 0 6px;
}
.preview p {
  margin: 8px 0;
  line-height: 1.8;
  text-indent: 2em;
}
.preview blockquote {
  margin: 8px 0;
  color: #909399;
  font-size: 13px;
  border-left: 3px solid #dcdfe6;
  padding-left: 8px;
}
.preview li {
  margin-left: 18px;
  line-height: 1.8;
  list-style: disc;
}
.preview table {
  width: 100%;
  border-collapse: collapse;
  margin: 8px 0;
  font-size: 13px;
}
.preview th,
.preview td {
  border: 1px solid #ebeef5;
  padding: 4px 8px;
  text-align: left;
}
.preview th {
  background: #f5f7fa;
}
.sub-title {
  font-size: 14px;
  margin: 22px 0 8px;
}
</style>
