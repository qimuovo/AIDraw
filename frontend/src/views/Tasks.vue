<script setup lang="ts">
import { api, useStudio } from "../store";
const s = useStudio();
const labels: Record<string, string> = {
  running: "生成中",
  queued: "等待中",
  done: "已完成",
  failed: "失败",
  interrupted: "中断",
  stopping: "停止中",
  cancelled: "已取消",
};
</script>
<template>
  <div class="stack">
    <h1>
      任务中心 <small>{{ s.active.length }} 个活动任务</small>
    </h1>
    <p v-if="!s.tasks.length">暂无生成任务</p>
    <section class="panel stack" v-for="t in s.tasks" :key="t.id">
      <div class="line">
        <h3>
          #{{ t.id }} · {{ labels[t.status] }}
          <small>{{ t.completed }} / {{ t.limit || "∞" }}</small>
        </h3>
        <small>{{ t.created_at.slice(0, 19).replace("T", " ") }}</small>
      </div>
      <div class="line">
        <p>{{ t.keywords }}</p>
        <button
          v-if="['running', 'queued'].includes(t.status)"
          @click="api.post('/tasks/' + t.id + '/cancel')"
        >
          停止</button
        ><button
          v-if="['cancelled', 'failed', 'interrupted'].includes(t.status)"
          @click="api.post('/tasks/' + t.id + '/resume')"
        >
          继续
        </button>
      </div>
      <button v-if="t.result_id" @click="s.open(t.result_id)">查看高清图</button>
      <progress v-if="t.limit" :max="t.limit" :value="t.completed" /><small
        v-if="t.message"
        >{{ t.message }}</small
      >
      <p v-if="t.prompt">{{ t.prompt }}</p>
    </section>
  </div>
</template>
