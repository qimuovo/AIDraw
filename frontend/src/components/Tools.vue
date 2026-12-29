<script setup lang="ts">
import { computed, ref } from "vue";
import { ArrowUp, ArrowDown } from "lucide-vue-next";
import Modal from "./Modal.vue";
import { useStudio, copy, notify } from "../store";
const { title } = defineProps<{ title: string }>();
const close = defineEmits(["close"]);
const s = useStudio(),
  d = s.draft;
const layers = copy(d.loras);
for (const l of s.book.loras)
  if (!layers.some((x) => x.filename === l.filename))
    layers.push({ ...l, enabled: false });
const list = ref(layers),
  deck = ref(copy(d.deck)),
  adv = ref(copy(d.advanced));
const template = ref(""),
  values = ref<Record<string, string>>({});
const fields = computed(() =>
  Array.from(
    new Set(Array.from(template.value.matchAll(/\{([^{}]+)\}/g), (m) => m[1])),
  ),
);
function sample() {
  const chosen = Object.values(deck.value).map(
    (v) => v[Math.floor(Math.random() * v.length)],
  );
  notify(chosen.join(" · ") || "请先开启一项");
}
function apply(append = false) {
  if (title === "提示词模板") {
    if (!template.value || fields.value.some((k) => !values.value[k]?.trim()))
      return notify("请选择模板并填写变量");
    d.keywords =
      (append ? d.keywords + "\n" : "") +
      template.value.replace(/\{([^{}]+)\}/g, (_, k) => values.value[k]);
  } else if (title === "高级参数") d.advanced = adv.value;
  else if (title === "LoRA") d.loras = list.value;
  else d.deck = deck.value;
  close("close");
}
</script>
<template>
  <Modal :title="title" @close="close('close')"
    ><div class="stack">
      <template v-if="title === '提示词模板'"
        ><select v-model="template">
          <option value="">选择模板</option>
          <option v-for="t in s.book.templates" :value="t.body">
            {{ t.name }}
          </option>
        </select>
        <p>{{ template }}</p>
        <input v-for="f in fields" v-model="values[f]" :placeholder="f"
      /></template>
      <template v-else-if="title === 'LoRA'">
        <div v-for="(l, i) in list" class="card stack">
          <div class="line">
            <label
              ><input type="checkbox" v-model="l.enabled" /> {{ l.name }}</label
            ><span
              ><button
                :disabled="!i"
                @click="list.splice(i - 1, 0, list.splice(i, 1)[0])"
              >
                <ArrowUp /></button
              ><button
                :disabled="i === list.length - 1"
                @click="list.splice(i + 1, 0, list.splice(i, 1)[0])"
              >
                <ArrowDown /></button
            ></span>
          </div>
          <small>{{ l.filename }}</small>
          <div class="line">
            <input
              type="range"
              min="0"
              max="2"
              step=".05"
              v-model.number="l.weight"
            /><input
              class="short"
              type="number"
              step=".05"
              v-model.number="l.weight"
            />
          </div>
          <input v-model="l.triggers" placeholder="匹配词，以逗号分隔" />
        </div>
        <button @click="list.forEach((l) => (l.enabled = false))">
          全部关闭</button
        ><button @click="list = copy(s.book.loras)">
          使用模型库默认配置
        </button></template
      >
      <template v-else-if="title === '随机抽卡'"
        ><div v-for="c in s.book.categories" class="line">
          <span>{{ c.name }}</span
          ><select
            :value="
              !deck[c.name]
                ? ''
                : deck[c.name].length === 1
                  ? deck[c.name][0]
                  : '*'
            "
            @change="
              (e) => {
                const v = (e.target as HTMLSelectElement).value;
                if (v) deck[c.name] = v === '*' ? [...c.words] : [v];
                else delete deck[c.name];
              }
            "
          >
            <option value="">关闭</option>
            <option value="*">每张随机</option>
            <option v-for="w in c.words">{{ w }}</option>
          </select>
        </div>
        <div class="pair">
          <button @click="sample">试抽一次</button
          ><button @click="deck = {}">全部关闭</button>
        </div></template
      >
      <template v-else
        ><label>步数<input type="number" v-model.number="adv.steps" /></label
        ><label
          >CFG<input type="number" step=".1" v-model.number="adv.cfg" /></label
        ><label
          >采样器<select v-model="adv.sampler_name">
            <option
              v-for="v in [
                'euler',
                'euler_ancestral',
                'heun',
                'dpmpp_2m',
                'dpmpp_sde',
                'uni_pc',
              ]"
            >
              {{ v }}
            </option>
          </select></label
        ><label
          >调度器<select v-model="adv.scheduler">
            <option
              v-for="v in [
                'simple',
                'normal',
                'karras',
                'exponential',
                'sgm_uniform',
                'beta',
              ]"
            >
              {{ v }}
            </option>
          </select></label
        ><label
          >降噪强度<input
            type="number"
            min=".01"
            max="1"
            step=".05"
            v-model.number="adv.denoise" /></label
      ></template>
      <div class="pair">
        <button v-if="title === '提示词模板'" @click="apply(true)">追加</button
        ><button class="primary" @click="apply()">
          {{ title === "提示词模板" ? "替换输入" : "应用" }}
        </button>
      </div>
    </div></Modal
  >
</template>
