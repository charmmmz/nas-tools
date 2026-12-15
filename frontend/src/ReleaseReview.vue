<script setup lang="ts">
import { ref } from 'vue'
import { ChevronLeft, ArrowUpRight } from '@lucide/vue'
import { classic } from './api'
import ResourceModal from './ResourceModal.vue'
const checks = [
  '核心流程与真实环境验收',
  '普通账号与管理员权限',
  '明暗主题及窄屏横竖布局',
  '长标题、键盘和减少动态效果',
  '原版链接、脚本与样式兼容',
  '镜像构建及升级验证',
  '备份恢复与回退演练',
]
const paths = [
  ['从电影列表查看作品资料', 'tmdb_movie'],
  ['站点资源', 'sitelist'],
  ['自定义下载器', 'userdownloader'],
  ['字幕服务', 'subtitle'],
  ['RSS 解析器', 'rss_parser'],
  ['豆瓣', 'douban'],
  ['MDBList', 'mdblist'],
  ['手动识别', 'unidentification'],
]
const checked = ref<string[]>([]),
  trial = ref(false),
  confirm = ref(false)
</script>
<template>
  <section class="r9-main">
    <RouterLink class="link" to="/operations"><ChevronLeft />运行与维护</RouterLink>
    <div class="r9-line">
      <h1>默认入口评审</h1>
      <small>演练 · 本次页面有效</small>
    </div>
    <div class="r9-pair">
      <section>
        <div class="r9-box">
          <h2>{{ trial ? '演练中 · 新版' : '默认入口 · 原版' }}</h2>
          <p>新版与原版并行保留。原版自定义脚本和样式不会注入新版。</p>
          <a :href="trial ? '/ui/' : '/'" class="link" target="_blank" rel="noopener"
            >查看{{ trial ? '新版' : '原版' }}入口 <ArrowUpRight
          /></a>
        </div>
        <h2>原版入口</h2>
        <a
          class="r9-entry"
          v-for="[label, path] of paths"
          :href="classic(path)"
          :key="path"
          target="_blank"
          rel="noopener"
          >{{ label }}<ArrowUpRight
        /></a>
      </section>
      <section>
        <div class="r9-line">
          <h2>切换条件</h2>
          <small>{{ checked.length }} / {{ checks.length }}</small>
        </div>
        <label class="r9-entry" v-for="item of checks" :key="item"
          >{{ item }}<input v-model="checked" type="checkbox" :value="item"
        /></label>
        <p>请按实际验收结果勾选。仅预览切换过程，不修改服务器设置。</p>
        <button
          class="primary"
          :disabled="!trial && checked.length !== checks.length"
          @click="confirm = true"
        >
          {{ trial ? '回退演练' : '切换演练' }}
        </button>
      </section>
    </div>
    <ResourceModal
      v-if="confirm"
      :title="trial ? '预览回退至原版？' : '预览切换至新版？'"
      @close="confirm = false"
    >
      <p>仅此页预览，原版入口和所有用户的数据均保留。</p>
      <div class="r9-line">
        <button class="link" @click="confirm = false">取消</button
        ><button
          class="primary"
          @click="
            () => {
              trial = !trial
              confirm = false
            }
          "
        >
          确认演练
        </button>
      </div>
    </ResourceModal>
  </section>
</template>
