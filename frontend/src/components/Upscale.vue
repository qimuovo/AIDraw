<script setup lang="ts">
import { ref, computed } from "vue";
import { Scan, ChevronDown } from "lucide-vue-next";
import { api, useStudio, notify, type Picture } from "../store";

const { p } = defineProps<{ p: Picture }>();
const s = useStudio();
const longest = Math.max(p.width, p.height);
const max = Math.min(8192, longest * 4);
const presets = [
  { name: "2K", value: 2560 },
  { name: "4K", value: 3840 },
].filter(({ value }) => value > longest && value <= max);
const mode = ref(presets.at(-1)?.value ?? 0);
const custom = ref(Math.min(longest * 2, max));
const edge = computed(() => mode.value || Number(custom.value));
const valid = computed(
  () =>
    Number.isInteger(edge.value) && edge.value > longest && edge.value <= max,
);
const size = computed(() =>
  [p.width, p.height]
    .map((n) => Math.max(1, Math.round((n * edge.value) / longest)))
    .join(" × "),
);
const expanded = ref(false),
  busy = ref(false);
const task = computed(() => s.tasks.find((t) => t.upscale_source === p.id));
const running = computed(() => s.active.find((t) => t.upscale_source === p.id));
async function start() {
  if (busy.value || !valid.value || running.value) return;
  busy.value = true;
  try {
    const { data } = await api.post("/images/" + p.id + "/upscale", {
      long_edge: edge.value,
    });
    notify("高清放大 #" + data.id + " 已加入任务队列");
    await s.sync();
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <section class="hd">
    <button
      class="toggle"
      :aria-expanded="expanded"
      @click="expanded = !expanded"
    >
      <Scan />高清放大
      <small>{{
        running?.message || (running ? "等待中" : "Real-ESRGAN")
      }}</small>
      <ChevronDown :class="{ flip: expanded }" />
    </button>
    <div v-if="expanded" class="options">
      <template v-if="max <= longest || p.width * p.height > 16777216"
        ><small>原图已达到放大处理上限</small></template
      >
      <template v-else-if="running"
        ><small
          >任务 #{{ running.id }} · 可关闭详情，在任务中心查看进度</small
        ></template
      >
      <template v-else>
        <div class="choices">
          <button
            v-for="item in presets"
            :key="item.value"
            :class="{ on: mode === item.value }"
            @click="mode = item.value"
          >
            {{ item.name }}
          </button>
          <button :class="{ on: !mode }" @click="mode = 0">自定义长边</button>
        </div>
        <label v-if="!mode" class="line"
          >长边 (px)<input
            type="number"
            v-model.number="custom"
            :min="longest + 1"
            :max="max"
        /></label>
        <small>{{
          valid
            ? size + " px · 等比另存为 PNG"
            : "请输入 " + (longest + 1) + " 至 " + max + " 之间的整数"
        }}</small>
        <button class="primary" :disabled="busy || !valid" @click="start">
          开始放大
        </button>
      </template>
      <small v-if="task?.status === 'failed'" class="error">{{
        task.message
      }}</small>
      <button v-if="task?.result_id" @click="s.open(task.result_id)">
        查看高清图
      </button>
    </div>
  </section>
</template>
<style scoped>
.hd {
  border: 1px solid #90c6f02b;
  background: #6aa5d00d;
  border-radius: 14px;
}
.toggle {
  width: 100%;
  border: 0;
  background: transparent;
  color: #acd7f7;
  justify-content: flex-start;
}
.toggle small {
  margin-left: auto;
  font-size: 12px;
}
.flip {
  transform: rotate(180deg);
}
.options {
  display: grid;
  gap: 10px;
  padding: 4px 12px 12px;
}
.choices {
  display: flex;
  gap: 6px;
}
.choices button {
  flex: 1;
  padding-inline: 6px;
}
input {
  width: 60%;
}
.error {
  overflow-wrap: anywhere;
  color: #ffadad;
}
</style>
