<script setup lang="ts">
import { ref, computed, defineAsyncComponent } from "vue";
import {
  WandSparkles,
  Scan,
  ChevronRight,
  SlidersHorizontal,
  Layers,
  Shuffle,
  NotebookText,
  Square,
  RotateCcw,
} from "lucide-vue-next";
import { api, useStudio, defaults, copy, blank, notify } from "../store";
import Preview from "../components/Preview.vue";
import References from "../components/References.vue";
import Tools from "../components/Tools.vue";
const PoseEditor = defineAsyncComponent(
  () => import("../components/PoseEditor.vue"),
);

const s = useStudio(),
  d = computed(() => s.draft),
  tool = ref("");
const dims = [
  [1536, 864],
  [1920, 1080],
  [2560, 1440],
  [1216, 832],
  [1024, 1024],
  [832, 1216],
  [864, 1536],
  [1080, 1920],
  [1440, 2560],
];
const sizes = computed(() =>
  d.value.size && !dims.some((a) => String(a) === String(d.value.size))
    ? [d.value.size, ...dims]
    : dims,
);
function mode(edit: boolean) {
  if (edit === (d.value.kind === "edit")) return;
  d.value.kind = edit ? "edit" : "text";
  d.value.size = edit ? null : [2560, 1440];
  d.value.advanced = defaults(edit);
}
function reset() {
  s.draft = { ...blank(), loras: copy(s.book.loras) };
  notify("已恢复默认参数");
}
</script>
<template>
  <div class="studio">
    <section class="panel composer stack">
      <div class="line">
        <div class="tabs">
          <button :class="{ on: d.kind === 'text' }" @click="mode(false)">
            文生图</button
          ><button :class="{ on: d.kind === 'edit' }" @click="mode(true)">
            图生图
          </button>
        </div>
        <button title="重置参数" class="ghost" @click="reset">
          <RotateCcw />
        </button>
      </div>
      <References v-if="d.kind === 'edit'" @pose="tool = '姿势'" />
      <div>
        <div class="line">
          <h3>{{ d.kind === "edit" ? "编辑指令" : "提示词" }}</h3>
          <button class="ghost accent" @click="tool = '提示词模板'">
            <NotebookText />模板
          </button>
        </div>
        <textarea
          v-model="d.keywords"
          rows="5"
          :placeholder="
            d.kind === 'text'
              ? '描述你想创作的画面…'
              : '例如：保留图 1 的主体，使用图 2 的配色'
          "
        />
      </div>
      <div class="line">
        <span>提示词处理</span
        ><select v-model="d.mode">
          <option value="raw">原样使用</option>
          <option value="light">轻微改写</option>
          <option value="expand">适度扩充</option>
          <option value="rewrite">按要求改写</option>
        </select>
      </div>
      <textarea
        v-if="d.mode === 'rewrite'"
        v-model="d.rewrite_request"
        placeholder="输入改写要求"
        rows="2"
      />
      <div class="pair">
        <button @click="tool = '随机抽卡'">
          <Shuffle />抽卡 · {{ Object.keys(d.deck).length
          }}<ChevronRight /></button
        ><button v-if="d.kind === 'text'" @click="tool = 'LoRA'">
          <Layers />LoRA ·
          {{ d.loras.filter((l) => l.enabled && l.weight).length
          }}<ChevronRight />
        </button>
      </div>
      <hr />
      <label class="line"
        ><span><Scan />输出尺寸</span
        ><select v-model="d.size">
          <option v-if="d.kind === 'edit'" :value="null">
            跟随图 1 · 1 MP
          </option>
          <option v-for="a in sizes" :value="a">
            {{ a.join(" × ") }}
            {{ a[0] === 2560 ? " · 2K" : a[0] === 1920 ? " · FHD" : "" }}
          </option>
        </select></label
      >
      <div class="pair">
        <label
          >张数 · 0 连续<input
            type="number"
            min="0"
            v-model.number="d.limit" /></label
        ><label
          >首张种子<input
            inputmode="numeric"
            placeholder="随机"
            v-model="d.seed"
        /></label>
      </div>
      <button class="line ghost" @click="tool = '高级参数'">
        <span><SlidersHorizontal />高级参数</span
        ><small
          >{{ d.advanced.steps }} 步 · {{ d.advanced.sampler_name }}
          <ChevronRight
        /></small>
      </button>
      <div class="submit">
        <button class="primary" :disabled="s.busy" @click="s.submit()">
          <WandSparkles />{{
            s.active.length ? "加入队列" : "开始生成"
          }}</button
        ><button
          v-if="s.active.length"
          title="停止当前任务"
          @click="api.post('/tasks/' + s.active[0].id + '/cancel')"
        >
          <Square />
        </button>
      </div>
    </section>
    <Preview />
  </div>
  <PoseEditor v-if="tool === '姿势'" @close="tool = ''" /><Tools
    v-else-if="tool"
    :title="tool"
    @close="tool = ''"
  />
</template>
